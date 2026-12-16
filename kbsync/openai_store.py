"""OpenAI vector store adapter."""

from openai import NotFoundError, OpenAI

from kbsync.chunking import STRATEGY
from kbsync.sync import RemoteFile

PROCESSING_TIMEOUT_SECONDS = 180


class OpenAIStore:
    def __init__(self, client: OpenAI, name: str):
        self.client = client
        self.id = self._find_or_create(name)

    def _find_or_create(self, name: str) -> str:
        # Looking the store up by name keeps the job stateless: no id to save between runs.
        for store in self.client.vector_stores.list(limit=100):
            if store.name == name:
                return store.id
        return self.client.vector_stores.create(name=name).id

    def list_files(self) -> list[RemoteFile]:
        files = []
        for file in self.client.vector_stores.files.list(self.id, limit=100):
            attributes = file.attributes or {}
            if "article_id" not in attributes:
                continue  # not uploaded by this job
            files.append(
                RemoteFile(
                    file_id=file.id,
                    article_id=str(attributes["article_id"]),
                    fingerprint=str(attributes.get("fingerprint", "")),
                    usable=file.status not in ("failed", "cancelled"),
                )
            )
        return files

    def upload(self, name: str, text: str, attributes: dict[str, str]) -> None:
        file = self.client.files.create(file=(name, text.encode()), purpose="assistants")
        try:
            attached = self.client.vector_stores.files.create_and_poll(
                file.id,
                vector_store_id=self.id,
                attributes=attributes,
                chunking_strategy=STRATEGY,
                max_wait_seconds=PROCESSING_TIMEOUT_SECONDS,
            )
            if attached.status != "completed":
                raise RuntimeError(f"{name}: {attached.status} {attached.last_error}")
        except Exception:
            self.delete(file.id)  # do not leave a half-indexed file behind
            raise

    def delete(self, file_id: str) -> None:
        """Detach the file from the store, then delete the underlying upload."""
        for remove in (
            lambda: self.client.vector_stores.files.delete(file_id, vector_store_id=self.id),
            lambda: self.client.files.delete(file_id),
        ):
            try:
                remove()
            except NotFoundError:
                pass  # already gone, which is the goal
