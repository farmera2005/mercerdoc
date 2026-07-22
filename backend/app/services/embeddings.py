"""Generates text embeddings for semantic search via Voyage AI.

Voyage AI is Anthropic's recommended embeddings partner (Claude itself does not
expose an embeddings endpoint). Embeddings are stored in Postgres via pgvector
and queried with cosine similarity.
"""

import voyageai

from app.config import get_settings

MAX_INPUT_CHARS = 20_000


def embed_document_text(text: str, api_key: str) -> list[float]:
    settings = get_settings()
    client = voyageai.Client(api_key=api_key)
    result = client.embed([text[:MAX_INPUT_CHARS]], model=settings.voyage_model, input_type="document")
    return result.embeddings[0]


def embed_query(query: str, api_key: str) -> list[float]:
    settings = get_settings()
    client = voyageai.Client(api_key=api_key)
    result = client.embed([query], model=settings.voyage_model, input_type="query")
    return result.embeddings[0]
