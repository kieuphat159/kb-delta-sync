from types import SimpleNamespace as NS
from unittest.mock import MagicMock

import pytest

from kbsync.openai_store import OpenAIStore


def make_client(stores=(), files=(), status="completed"):
    client = MagicMock()
    client.vector_stores.list.return_value = list(stores)
    client.vector_stores.create.return_value = NS(id="vs_new")
    client.vector_stores.files.list.return_value = list(files)
    client.files.create.return_value = NS(id="file_1")
    client.vector_stores.files.create_and_poll.return_value = NS(status=status, last_error=None)
    return client


def test_reuses_store_by_name_or_creates_it():
    client = make_client([NS(id="vs_1", name="other"), NS(id="vs_2", name="kb")])
    assert OpenAIStore(client, "kb").id == "vs_2"
    assert OpenAIStore(make_client(), "kb").id == "vs_new"


def test_list_files_ignores_files_from_elsewhere():
    files = [
        NS(id="a", attributes={"article_id": "1", "fingerprint": "f"}, status="completed"),
        NS(id="b", attributes={"article_id": "2", "fingerprint": "f"}, status="failed"),
        NS(id="c", attributes=None, status="completed"),
    ]
    found = OpenAIStore(make_client(files=files), "kb").list_files()
    assert [(f.file_id, f.usable) for f in found] == [("a", True), ("b", False)]


def test_failed_processing_raises_and_cleans_up():
    client = make_client(status="failed")
    with pytest.raises(RuntimeError, match="failed"):
        OpenAIStore(client, "kb").upload("a.md", "text", {})
    client.files.delete.assert_called_once_with("file_1")
