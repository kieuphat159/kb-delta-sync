#!/usr/bin/env bash
# Deploys the job to Cloud Run Jobs and runs it daily at 02:00 UTC. Safe to re-run.
# Usage: PROJECT=my-project LOG_BUCKET=globally-unique-name ./deploy/gcp.sh
# Before the first run, store the OpenAI key in Secret Manager:
#   printf %s "$KEY" | gcloud secrets create kb-api-key --data-file=- --project "$PROJECT"
set -euo pipefail

: "${PROJECT:?}" "${LOG_BUCKET:?}"
REGION=${REGION:-us-central1}
JOB=kb-delta-sync
IMAGE=$REGION-docker.pkg.dev/$PROJECT/jobs/$JOB
ACCOUNT=$JOB@$PROJECT.iam.gserviceaccount.com
export CLOUDSDK_CORE_PROJECT=$PROJECT

gcloud services enable run.googleapis.com cloudscheduler.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com

exists() { "$@" >/dev/null 2>&1; }

exists gcloud artifacts repositories describe jobs --location "$REGION" ||
  gcloud artifacts repositories create jobs --location "$REGION" --repository-format docker
exists gcloud iam service-accounts describe "$ACCOUNT" ||
  gcloud iam service-accounts create "$JOB"
exists gcloud storage buckets describe "gs://$LOG_BUCKET" ||
  gcloud storage buckets create "gs://$LOG_BUCKET" --location "$REGION" --uniform-bucket-level-access

# The job may read its key and write logs; anyone may read the logs.
gcloud secrets add-iam-policy-binding kb-api-key \
  --member "serviceAccount:$ACCOUNT" --role roles/secretmanager.secretAccessor
gcloud storage buckets add-iam-policy-binding "gs://$LOG_BUCKET" \
  --member "serviceAccount:$ACCOUNT" --role roles/storage.objectUser
gcloud storage buckets add-iam-policy-binding "gs://$LOG_BUCKET" \
  --member allUsers --role roles/storage.objectViewer

gcloud auth configure-docker "$REGION-docker.pkg.dev" --quiet
docker build --platform linux/amd64 -t "$IMAGE" .
docker push "$IMAGE"

gcloud run jobs deploy "$JOB" --image "$IMAGE" --region "$REGION" \
  --service-account "$ACCOUNT" --set-secrets API_KEY=kb-api-key:latest \
  --set-env-vars LOG_DIR=/logs \
  --add-volume "name=logs,type=cloud-storage,bucket=$LOG_BUCKET,mount-options=uid=1000;gid=1000" \
  --add-volume-mount volume=logs,mount-path=/logs \
  --task-timeout 30m --max-retries 1
gcloud run jobs add-iam-policy-binding "$JOB" --region "$REGION" \
  --member "serviceAccount:$ACCOUNT" --role roles/run.invoker

ACTION=create
exists gcloud scheduler jobs describe "$JOB" --location "$REGION" && ACTION=update
gcloud scheduler jobs "$ACTION" http "$JOB" --location "$REGION" \
  --schedule "0 2 * * *" --time-zone Etc/UTC --http-method POST \
  --uri "https://run.googleapis.com/v2/projects/$PROJECT/locations/$REGION/jobs/$JOB:run" \
  --oauth-service-account-email "$ACCOUNT"

echo "Run now:  gcloud run jobs execute $JOB --region $REGION --project $PROJECT --wait"
echo "Last log: https://storage.googleapis.com/$LOG_BUCKET/latest.log"
