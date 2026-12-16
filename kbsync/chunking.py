"""How documents are prepared for, and split by, the vector store.

OpenAI splits files by token count only. Around 90% of the article sections are
under 700 tokens, so 800 keeps a whole how-to section in one chunk, and a
200-token overlap carries the last steps across a boundary without storing
everything twice (the default overlap is 400).
"""

import hashlib
import math
import re

import tiktoken

from kbsync.markdown import CODE_FENCE, Document

MAX_CHUNK_TOKENS = 800
OVERLAP_TOKENS = 200

STRATEGY = {
    "type": "static",
    "static": {
        "max_chunk_size_tokens": MAX_CHUNK_TOKENS,
        "chunk_overlap_tokens": OVERLAP_TOKENS,
    },
}


def embed_text(doc: Document) -> str:
    """Repeat the article URL under every section.

    The model only sees the retrieved chunks, so a chunk from the middle of an
    article must carry the URL itself for the bot to cite it.
    """
    parts = CODE_FENCE.split(doc.content)
    for i in range(0, len(parts), 2):  # odd parts are code blocks
        parts[i] = re.sub(
            r"^(## .+)$", rf"\1\n\nArticle URL: {doc.url}", parts[i], flags=re.MULTILINE
        )
    return "".join(parts)


def fingerprint(doc: Document) -> str:
    """Changes when the embedded text or the chunking changes, and only then."""
    payload = f"{MAX_CHUNK_TOKENS}/{OVERLAP_TOKENS}\n{embed_text(doc)}"
    return hashlib.sha256(payload.encode()).hexdigest()


def estimate_chunks(text: str) -> int:
    """The API does not report chunk counts, so derive it from the static strategy."""
    tokens = len(tiktoken.get_encoding("cl100k_base").encode(text, disallowed_special=()))
    extra = max(0, tokens - MAX_CHUNK_TOKENS)
    return 1 + math.ceil(extra / (MAX_CHUNK_TOKENS - OVERLAP_TOKENS))
