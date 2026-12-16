# kb-delta-sync

Scrapes a public help center, normalizes each article to Markdown, and (next step) syncs only the changes into an OpenAI vector store.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run locally

```bash
python main.py        # writes data/articles/<slug>.md
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```
