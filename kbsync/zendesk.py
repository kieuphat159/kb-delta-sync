"""Read published articles from the public Zendesk Help Center API."""

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

ARTICLES_URL = "https://support.optisigns.com/api/v2/help_center/en-us/articles.json"


def _session() -> requests.Session:
    # Retries transient failures with backoff; urllib3 honours Retry-After on 429.
    retry = Retry(total=5, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def fetch_articles() -> list[dict]:
    """Return every published article, or raise.

    A partial list must never be returned: the sync treats a missing article as
    deleted upstream, so one failed page would wipe good data from the store.
    """
    session = _session()
    articles: dict[int, dict] = {}
    url = ARTICLES_URL
    # created_at is immutable, so edits made mid-crawl cannot shuffle the pages.
    params = {"per_page": 100, "sort_by": "created_at", "sort_order": "asc"}

    while url:
        response = session.get(url, params=params, timeout=30)
        response.raise_for_status()
        page = response.json()
        articles.update((article["id"], article) for article in page["articles"])
        url, params = page["next_page"], None  # next_page already carries the query

    if not articles or len(articles) < page["count"]:
        raise RuntimeError(f"Incomplete crawl: got {len(articles)} of {page['count']} articles")
    return [article for article in articles.values() if not article["draft"]]
