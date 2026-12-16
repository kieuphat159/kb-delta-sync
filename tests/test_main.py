import logging

import main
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


def test_aborted_run_exits_non_zero_and_keeps_its_log(tmp_path, monkeypatch):
    def outage():
        raise RuntimeError("Zendesk is down")

    monkeypatch.setenv("API_KEY", "test")
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    monkeypatch.setattr(main, "fetch_articles", outage)
    monkeypatch.setattr(logging.root, "handlers", [])

    assert main.main() == 1

    for handler in logging.root.handlers:
        handler.close()
    logs = list(tmp_path.glob("*.log"))
    assert len(logs) == 2  # this run and latest.log
    assert all("Zendesk is down" in log.read_text() for log in logs)
