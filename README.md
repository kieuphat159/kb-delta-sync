# kb-delta-sync

Scrapes a public help center, normalizes each article to Markdown, and syncs only the changes into an OpenAI vector store.

> **Time spent:** the build stayed within the 8-hour scope. The gap in the commit history is mostly waiting for a payment card to get OpenAI Playground access.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.sample .env                                # then set API_KEY to an OpenAI key
```

## Run locally

```bash
python main.py
```

Writes `data/articles/<slug>.md`, uploads the delta to the `help-center-kb` vector store (created on first run) and logs `added / updated / skipped`. Exits 0 on success, non-zero if any upload failed.

With Docker:

```bash
docker build -t main.py .
docker run -e API_KEY=... main.py
```

## Daily job

`deploy/gcp.sh` deploys the image to Google Cloud Run Jobs and schedules it every day at 02:00 UTC. The key lives in Secret Manager and each run's log goes to a public bucket.

- [Latest run log](https://storage.googleapis.com/kb-delta-sync-121623-logs/latest.log)
- [Initial load log](https://storage.googleapis.com/kb-delta-sync-121623-logs/initial-load.log) (run locally; 3 of the 399 articles were already there from a trial)

A manually triggered run (08:30) and the first scheduled run (09:00, UTC+7) in Cloud Logging:

![Cloud Logging shows both runs scraping 399 articles, skipping all unchanged ones and exiting 0](assets/job_logs.png)

## Sanity check

Asked in the OpenAI Playground (`gpt-6-luna`) with the system prompt from the brief and File search pointed at the `help-center-kb` store:

![The assistant explains how to add a YouTube video and cites the article URL](assets/sanity_check.png)

## How it works

- **Delta:** each file in the store carries a SHA-256 of its content and chunk settings. Matching hash: skipped. Different: the new version is uploaded first, then the old one is deleted. No database or local state is needed.
- **Safety:** an incomplete crawl aborts the run, so a Zendesk outage can never delete good articles.
- **Chunking:** 800 tokens with a 200-token overlap. About 90% of article sections are under 700 tokens, so a how-to section usually stays in one chunk. The article URL is repeated under every section, so nearly every retrieved chunk can be cited (only the tail of a very long section may lack it). The API does not report chunk counts; the logged number is computed from these settings.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```
