"""
CareerOS – Embedding Service

Loads the ``all-MiniLM-L6-v2`` sentence-transformer model and provides
helpers for text embedding, batch embedding, and FAISS index management.
"""

from __future__ import annotations

import logging
import os
from typing import List, Optional

import numpy as np

import config

logger = logging.getLogger(__name__)

# Lazy globals – populated by EmbeddingService.initialize()
_model = None


def _get_model():
    """Lazy-load the sentence-transformer model."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        logger.info("Loading embedding model: %s", config.EMBEDDING_MODEL_NAME)
        _model = SentenceTransformer(config.EMBEDDING_MODEL_NAME)
        logger.info("Embedding model loaded successfully.")
    return _model


class EmbeddingService:
    """Manages text embeddings and a FAISS similarity index.

    Usage::

        svc = EmbeddingService()
        vec = svc.embed_text("Hello world")
        svc.build_index([vec1, vec2, vec3])
        distances, indices = svc.search(query_vec, k=5)
    """

    def __init__(self) -> None:
        self._index = None
        self._index_path = os.path.join(config.FAISS_INDEX_PATH, "career.index")

    # ------------------------------------------------------------------
    # Embedding helpers
    # ------------------------------------------------------------------

    def embed_text(self, text: str) -> np.ndarray:
        """Embed a single text string into a dense vector.

        Args:
            text: Input text.

        Returns:
            1-D numpy float32 array of length ``EMBEDDING_DIMENSION``.
        """
        model = _get_model()
        embedding = model.encode(text, convert_to_numpy=True, normalize_embeddings=True)
        return embedding.astype(np.float32)

    def embed_batch(self, texts: List[str], batch_size: int = 64) -> np.ndarray:
        """Embed a batch of texts.

        Args:
            texts: List of input strings.
            batch_size: Encoding batch size.

        Returns:
            2-D numpy array of shape ``(len(texts), EMBEDDING_DIMENSION)``.
        """
        if not texts:
            return np.empty((0, config.EMBEDDING_DIMENSION), dtype=np.float32)
        model = _get_model()
        embeddings = model.encode(
            texts, batch_size=batch_size,
            convert_to_numpy=True, normalize_embeddings=True,
        )
        return embeddings.astype(np.float32)

    # ------------------------------------------------------------------
    # FAISS index management
    # ------------------------------------------------------------------

    def build_index(self, vectors: np.ndarray) -> None:
        """Build a FAISS IndexFlatIP (inner-product / cosine on normalized vecs).

        Args:
            vectors: 2-D float32 array of shape ``(n, dim)``.
        """
        import faiss

        dim = vectors.shape[1] if vectors.ndim == 2 else config.EMBEDDING_DIMENSION
        self._index = faiss.IndexFlatIP(dim)
        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)
        self._index.add(vectors.astype(np.float32))
        logger.info("FAISS index built with %d vectors (dim=%d).", self._index.ntotal, dim)

    def add_to_index(self, vectors: np.ndarray) -> None:
        """Add vectors to an existing index (builds one if needed).

        Args:
            vectors: 2-D float32 array.
        """
        import faiss

        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)
        vectors = vectors.astype(np.float32)
        if self._index is None:
            self.build_index(vectors)
        else:
            self._index.add(vectors)

    def search(self, query_vector: np.ndarray, k: int = 5):
        """Search the FAISS index for the *k* nearest neighbours.

        Args:
            query_vector: 1-D or 2-D float32 query.
            k: Number of neighbours to return.

        Returns:
            Tuple ``(distances, indices)`` – each a numpy array.
            Returns ``(np.array([]), np.array([]))`` when the index is empty.
        """
        if self._index is None or self._index.ntotal == 0:
            return np.array([]), np.array([])
        if query_vector.ndim == 1:
            query_vector = query_vector.reshape(1, -1)
        k = min(k, self._index.ntotal)
        distances, indices = self._index.search(query_vector.astype(np.float32), k)
        return distances[0], indices[0]

    def save_index(self, path: Optional[str] = None) -> None:
        """Persist the FAISS index to disk."""
        import faiss

        path = path or self._index_path
        if self._index is None:
            logger.warning("No FAISS index to save.")
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        faiss.write_index(self._index, path)
        logger.info("FAISS index saved to %s (%d vectors).", path, self._index.ntotal)

    def load_index(self, path: Optional[str] = None) -> bool:
        """Load a FAISS index from disk. Returns True on success."""
        import faiss

        path = path or self._index_path
        if not os.path.exists(path):
            logger.info("No existing FAISS index at %s.", path)
            return False
        self._index = faiss.read_index(path)
        logger.info("FAISS index loaded from %s (%d vectors).", path, self._index.ntotal)
        return True

    @staticmethod
    def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        """Compute cosine similarity between two vectors.

        Assumes vectors may or may not be normalized.
        """
        a = a.flatten().astype(np.float32)
        b = b.flatten().astype(np.float32)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(np.dot(a, b) / (norm_a * norm_b))
