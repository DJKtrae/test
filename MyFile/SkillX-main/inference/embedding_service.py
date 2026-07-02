"""Embedding service for skill and plan retrieval."""

import logging
import os
from typing import Any, Dict, List, Optional

import numpy as np
import requests

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Embedding service for similarity-based retrieval.

    Supports multiple backends:
    - HTTP API (e.g., local Qwen embedding server)
    - In-process model (future)
    """

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:7000",
        model: str = "Qwen3-Embedding-8B",
        timeout: int = 30,
        api_key_env: str = "SILICONFLOW_API_KEY"
    ):
        """
        Initialize embedding service.

        Args:
            base_url: API endpoint for embedding service
            model: Embedding model name
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.api_key_env = api_key_env
        self._cache: Dict[str, np.ndarray] = {}

    def encode(self, texts: List[str], use_cache: bool = True) -> np.ndarray:
        """
        Encode texts into embeddings.

        Args:
            texts: List of texts to encode
            use_cache: Whether to use cached embeddings

        Returns:
            Numpy array of shape (len(texts), embedding_dim)
        """
        if not texts:
            return np.array([])

        embeddings = []
        uncached_indices = []
        uncached_texts = []

        for i, text in enumerate(texts):
            if use_cache and text in self._cache:
                embeddings.append(self._cache[text])
            else:
                uncached_indices.append(i)
                uncached_texts.append(text)
                embeddings.append(None)

        if uncached_texts:
            new_embeddings = self._call_api(uncached_texts)
            for idx, text, emb in zip(uncached_indices, uncached_texts, new_embeddings):
                embeddings[idx] = emb
                if use_cache:
                    self._cache[text] = emb

        return np.array(embeddings)

    def _call_api(self, texts: List[str]) -> List[np.ndarray]:
        """Call embedding API."""
        try:
            if self._uses_openai_embeddings_api():
                response = requests.post(
                    self.base_url,
                    headers=self._auth_headers(),
                    json={"input": texts, "model": self.model},
                    timeout=self.timeout,
                )
                response.raise_for_status()
                data = response.json()
                embeddings = [item.get("embedding") for item in data.get("data", [])]
            else:
                response = requests.post(
                    f"{self.base_url}/encode",
                    json={"texts": texts, "model": self.model},
                    timeout=self.timeout
                )
                response.raise_for_status()
                data = response.json()
                embeddings = data.get("embeddings", [])

            if len(embeddings) != len(texts):
                raise ValueError(
                    f"Embedding API returned {len(embeddings)} vectors for {len(texts)} texts"
                )
            return [np.array(emb, dtype=np.float32) for emb in embeddings]
        except requests.RequestException as e:
            logger.error(f"Embedding API error: {e}")
            return self._zero_embeddings(texts)
        except Exception as e:
            logger.error(f"Embedding API response error: {e}")
            return self._zero_embeddings(texts)

    def _uses_openai_embeddings_api(self) -> bool:
        """Return true for OpenAI-compatible /v1/embeddings endpoints."""
        return self.base_url.endswith("/embeddings") or "/v1/embeddings" in self.base_url

    def _auth_headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        api_key = os.environ.get(self.api_key_env) or os.environ.get("OPENAI_API_KEY")
        if api_key:
            if api_key.startswith("Bearer "):
                headers["Authorization"] = api_key
            else:
                headers["Authorization"] = f"Bearer {api_key}"
        return headers

    def _zero_embeddings(self, texts: List[str]) -> List[np.ndarray]:
        dim = 4096
        return [np.zeros(dim, dtype=np.float32) for _ in texts]

    def similarity(
        self,
        query_embedding: np.ndarray,
        corpus_embeddings: np.ndarray
    ) -> np.ndarray:
        """
        Compute cosine similarity.

        Args:
            query_embedding: Query embedding (1D or 2D array)
            corpus_embeddings: Corpus embeddings (2D array)

        Returns:
            Similarity scores
        """
        if len(query_embedding.shape) == 1:
            query_embedding = query_embedding.reshape(1, -1)

        query_norm = query_embedding / (np.linalg.norm(query_embedding, axis=1, keepdims=True) + 1e-10)
        corpus_norm = corpus_embeddings / (np.linalg.norm(corpus_embeddings, axis=1, keepdims=True) + 1e-10)

        return np.dot(query_norm, corpus_norm.T).flatten()

    def top_k(
        self,
        query: str,
        corpus: List[str],
        corpus_embeddings: Optional[np.ndarray] = None,
        k: int = 5,
        threshold: float = 0.0
    ) -> List[Dict[str, Any]]:
        """
        Find top-k similar items.

        Args:
            query: Query text
            corpus: List of corpus texts
            corpus_embeddings: Pre-computed corpus embeddings (optional)
            k: Number of results
            threshold: Minimum similarity threshold

        Returns:
            List of dicts with index, text, and similarity
        """
        if not corpus:
            return []

        query_emb = self.encode([query])[0]
        if corpus_embeddings is None:
            corpus_embeddings = self.encode(corpus)

        similarities = self.similarity(query_emb, corpus_embeddings)

        indices = np.argsort(similarities)[::-1]
        results = []
        for idx in indices[:k]:
            if similarities[idx] >= threshold:
                results.append({
                    "index": int(idx),
                    "text": corpus[idx],
                    "similarity": float(similarities[idx])
                })

        return results
