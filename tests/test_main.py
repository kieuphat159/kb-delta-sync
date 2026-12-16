from kbsync.markdown import Document
from main import write_documents


def test_write_documents_replaces_stale_files_and_separates_duplicate_titles(tmp_path):
    (tmp_path / "removed-article.md").write_text("old")
    docs = [Document(str(i), "FAQ", "https://x", "faq", f"body {i}") for i in (1, 2)]

    write_documents(docs, tmp_path)

    assert {p.name: p.read_text() for p in tmp_path.iterdir()} == {
        "faq.md": "body 1",
        "faq-2.md": "body 2",
    }
