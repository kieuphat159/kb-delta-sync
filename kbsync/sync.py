"""Work out and apply the difference between the help center and the store."""

import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Protocol

from kbsync.chunking import embed_text, estimate_chunks, fingerprint
from kbsync.markdown import Document

WORKERS = 8  # stays well below the limit of 300 file additions per minute per store

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class RemoteFile:
    file_id: str
    article_id: str
    fingerprint: str
    usable: bool = True  # False when OpenAI failed to process the file


class Store(Protocol):
    def list_files(self) -> list[RemoteFile]: ...
    def upload(self, name: str, text: str, attributes: dict[str, str]) -> None: ...
    def delete(self, file_id: str) -> None: ...


@dataclass
class Plan:
    added: list[Document] = field(default_factory=list)
    updated: list[Document] = field(default_factory=list)
    skipped: list[Document] = field(default_factory=list)
    replaces: dict[str, list[str]] = field(default_factory=dict)  # article_id -> old file ids
    obsolete: list[str] = field(default_factory=list)  # removed articles and duplicates


@dataclass
class Result:
    added: int = 0
    updated: int = 0
    skipped: int = 0
    removed: int = 0
    failed: int = 0
    chunks: int = 0


def make_plan(documents: list[Document], remote: list[RemoteFile]) -> Plan:
    by_article: dict[str, list[RemoteFile]] = defaultdict(list)
    for file in remote:
        by_article[file.article_id].append(file)

    plan = Plan()
    for doc in documents:
        existing = by_article.pop(doc.article_id, [])
        wanted = fingerprint(doc)
        current = next((f for f in existing if f.usable and f.fingerprint == wanted), None)
        if current:
            plan.skipped.append(doc)
            plan.obsolete += [f.file_id for f in existing if f is not current]
        elif existing:
            plan.updated.append(doc)
            plan.replaces[doc.article_id] = [f.file_id for f in existing]
        else:
            plan.added.append(doc)

    plan.obsolete += [f.file_id for files in by_article.values() for f in files]
    return plan


def sync(documents: list[Document], store: Store) -> Result:
    plan = make_plan(documents, store.list_files())
    result = Result(skipped=len(plan.skipped))

    def upload(doc: Document) -> int:
        text = embed_text(doc)
        store.upload(
            name=f"{doc.slug}.md",
            text=text,
            attributes={
                "article_id": doc.article_id,
                "fingerprint": fingerprint(doc),
                "url": doc.url,
            },
        )
        # Old versions go only once the new one is searchable, so a failed upload
        # leaves the previous answer in place and the next run tries again.
        for file_id in plan.replaces.get(doc.article_id, []):
            store.delete(file_id)
        return estimate_chunks(text)

    with ThreadPoolExecutor(WORKERS) as pool:
        uploads = {pool.submit(upload, doc): (doc, "added") for doc in plan.added}
        uploads |= {pool.submit(upload, doc): (doc, "updated") for doc in plan.updated}
        for future in as_completed(uploads):
            doc, outcome = uploads[future]
            try:
                result.chunks += future.result()
            except Exception:  # one bad article must not stop the other uploads
                log.exception("failed %s", doc.slug)
                result.failed += 1
            else:
                log.info("%s %s", outcome, doc.slug)
                setattr(result, outcome, getattr(result, outcome) + 1)

    for file_id in plan.obsolete:
        store.delete(file_id)
        result.removed += 1
    return result
