"""Sentence-transformer query embedding adapter."""
import os
from functools import lru_cache

from sentence_transformers import SentenceTransformer


@lru_cache(maxsize=1)
def _model() -> SentenceTransformer:
    return SentenceTransformer(os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-small-en-v1.5"))


def embed_query(query: str) -> list[float]:
    """Encode one query using normalized vectors for cosine search."""
    vector = _model().encode([query], normalize_embeddings=True, show_progress_bar=False)[0]
    return vector.tolist()
