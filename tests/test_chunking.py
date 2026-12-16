from dataclasses import replace

from kbsync import chunking
from kbsync.markdown import Document

DOC = Document("1", "T", "https://x/1", "t", "# T\n\n## A\n\ntext\n\n```\n## not a heading\n```\n")


def test_every_section_carries_the_url_but_code_is_untouched():
    text = chunking.embed_text(DOC)
    assert "## A\n\nArticle URL: https://x/1\n\ntext" in text
    assert "```\n## not a heading\n```" in text


def test_fingerprint_tracks_content_and_chunk_settings(monkeypatch):
    original = chunking.fingerprint(DOC)
    assert chunking.fingerprint(replace(DOC)) == original
    assert chunking.fingerprint(replace(DOC, content="new")) != original
    monkeypatch.setattr(chunking, "OVERLAP_TOKENS", 100)
    assert chunking.fingerprint(DOC) != original


def test_estimate_chunks():
    assert chunking.estimate_chunks("word " * 10) == 1
    assert chunking.estimate_chunks(" word" * 800) == 1
    assert chunking.estimate_chunks(" word" * 801) == 2
    assert chunking.estimate_chunks(" word" * 1401) == 3
