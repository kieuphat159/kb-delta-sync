"""Daily job: scrape the help center and sync the changes to the vector store."""

import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from kbsync.markdown import Document, to_document
from kbsync.openai_store import OpenAIStore
from kbsync.sync import sync
from kbsync.zendesk import fetch_articles

ARTICLES_DIR = Path("data/articles")
STORE_NAME = "help-center-kb"

log = logging.getLogger("kbsync")


def write_documents(documents: list[Document], directory: Path) -> None:
    """Mirror the documents to disk, dropping files from articles that no longer exist."""
    directory.mkdir(parents=True, exist_ok=True)
    for stale in directory.glob("*.md"):
        stale.unlink()
    for doc in documents:
        path = directory / f"{doc.slug}.md"
        if path.exists():  # two articles share a title
            path = directory / f"{doc.slug}-{doc.article_id}.md"
        path.write_text(doc.content, encoding="utf-8", newline="\n")


def configure_logging() -> None:
    """Log to the console and, when LOG_DIR is set, to one file per run plus latest.log."""
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_dir := os.getenv("LOG_DIR"):
        name = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ.log")
        for path, mode in ((Path(log_dir) / name, "a"), (Path(log_dir) / "latest.log", "w")):
            handlers.append(logging.FileHandler(path, mode=mode, encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers
    )
    logging.getLogger("httpx2").setLevel(logging.WARNING)  # one line per request otherwise


def run() -> int:
    api_key = os.getenv("API_KEY")
    if not api_key:
        log.error("API_KEY is not set")
        return 2

    documents = [to_document(article) for article in fetch_articles()]
    write_documents(documents, ARTICLES_DIR)
    log.info("scraped=%d", len(documents))

    store = OpenAIStore(OpenAI(api_key=api_key, max_retries=6), STORE_NAME)
    result = sync(documents, store)
    log.info(
        "added=%d updated=%d skipped=%d removed=%d failed=%d",
        result.added, result.updated, result.skipped, result.removed, result.failed,
    )
    log.info(
        "files_embedded=%d chunks_embedded=%d (estimated) vector_store=%s",
        result.added + result.updated, result.chunks, store.id,
    )
    return 1 if result.failed else 0


def main() -> int:
    load_dotenv()
    configure_logging()
    try:
        return run()
    except Exception:  # record the reason in the run log, not only on stderr
        log.exception("run aborted")
        return 1


if __name__ == "__main__":
    sys.exit(main())
