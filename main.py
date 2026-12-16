"""Daily job: scrape the help center and write each article as Markdown."""

import logging
from pathlib import Path

from kbsync.markdown import Document, to_document
from kbsync.zendesk import fetch_articles

ARTICLES_DIR = Path("data/articles")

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


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    documents = [to_document(article) for article in fetch_articles()]
    write_documents(documents, ARTICLES_DIR)
    log.info("scraped=%d directory=%s", len(documents), ARTICLES_DIR)


if __name__ == "__main__":
    main()
