import pytest

from kbsync.chunking import fingerprint
from kbsync.markdown import Document
from kbsync.sync import RemoteFile, sync


def doc(article_id, body="text"):
    return Document(article_id, f"T{article_id}", f"https://x/{article_id}", f"t{article_id}", body)


class FakeStore:
    def __init__(self, files=(), fail=()):
        self.files = {f.file_id: f for f in files}
        self.fail = fail
        self.uploads = 0

    def list_files(self):
        return list(self.files.values())

    def upload(self, name, text, attributes):
        if attributes["article_id"] in self.fail:
            raise RuntimeError("boom")
        self.uploads += 1
        file_id = f"new-{attributes['article_id']}"
        self.files[file_id] = RemoteFile(
            file_id, attributes["article_id"], attributes["fingerprint"]
        )

    def delete(self, file_id):
        del self.files[file_id]


def stored(document, file_id, **kwargs):
    return RemoteFile(file_id, document.article_id, fingerprint(document), **kwargs)


def test_first_run_adds_everything_and_second_run_skips_everything():
    store, docs = FakeStore(), [doc("1"), doc("2")]
    first = sync(docs, store)
    assert (first.added, first.chunks) == (2, 2)
    second = sync(docs, store)
    assert (second.added, second.updated, second.skipped) == (0, 0, 2)
    assert store.uploads == 2


def test_uploads_only_the_delta():
    store = FakeStore([stored(doc("1"), "a"), stored(doc("2", "old"), "b"), stored(doc("9"), "z")])
    result = sync([doc("1"), doc("2", "new"), doc("3")], store)
    assert (result.added, result.updated, result.skipped, result.removed) == (1, 1, 1, 1)
    assert set(store.files) == {"a", "new-2", "new-3"}


def test_failed_update_keeps_the_old_version_and_other_uploads_continue():
    store = FakeStore([stored(doc("1", "old"), "a")], fail={"1"})
    result = sync([doc("1", "new"), doc("2")], store)
    assert (result.failed, result.updated, result.added) == (1, 0, 1)
    assert set(store.files) == {"a", "new-2"}


@pytest.mark.parametrize("usable, left", [(True, {"a"}), (False, {"new-1"})])
def test_duplicates_are_cleaned_and_unprocessed_files_are_replaced(usable, left):
    d = doc("1")
    store = FakeStore([stored(d, "a", usable=usable), stored(d, "b", usable=False)])
    sync([d], store)
    assert set(store.files) == left
