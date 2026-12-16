import pytest
import requests

from kbsync import zendesk


class FakeResponse:
    def __init__(self, ids, next_page=None, count=3, status=200):
        self.status = status
        self.payload = {
            "articles": [{"id": i, "draft": False} for i in ids],
            "next_page": next_page,
            "count": count,
        }

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(self.status)

    def json(self):
        return self.payload


@pytest.fixture
def serve(monkeypatch):
    def _serve(*responses):
        queue = iter(responses)
        session = type("S", (), {"get": lambda self, *a, **k: next(queue)})()
        monkeypatch.setattr(zendesk, "_session", lambda: session)

    return _serve


def test_follows_pagination(serve):
    serve(FakeResponse([1, 2], next_page="https://next"), FakeResponse([3]))
    assert [a["id"] for a in zendesk.fetch_articles()] == [1, 2, 3]


def test_failed_page_raises_instead_of_returning_partial_list(serve):
    serve(FakeResponse([1, 2], next_page="https://next"), FakeResponse([], status=500))
    with pytest.raises(requests.HTTPError):
        zendesk.fetch_articles()


@pytest.mark.parametrize("ids, count", [([1, 2], 3), ([], 0)])
def test_short_or_empty_crawl_raises(serve, ids, count):
    serve(FakeResponse(ids, count=count))
    with pytest.raises(RuntimeError, match="Incomplete"):
        zendesk.fetch_articles()
