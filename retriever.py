import time
from pathlib import Path
from typing import List, Tuple
import numpy as np
from google import genai
from google.genai import types
from chunker import Chunk

CACHE_PATH = Path("embeddings_cache.npz")
EMBED_MODEL = "gemini-embedding-2"


class InMemoryRetriever:
    def __init__(self, chunks: List[Chunk], client: genai.Client, min_score: float = 0.45):
        self.chunks = chunks
        self.client = client
        self.min_score = min_score
        self.embeddings = self._load_or_build_embeddings()

    def _embed_texts(self, texts: List[str], task_type: str) -> np.ndarray:
        rows = []
        for text in texts:
            response = self.client.models.embed_content(
                model=EMBED_MODEL,
                contents=text,
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=768,
                ),
            )
            rows.append(response.embeddings[0].values)
            if len(texts) > 1:
                time.sleep(0.15)

        vectors = np.array(rows, dtype=np.float32)
        assert vectors.shape[0] == len(texts), (
            f"Expected {len(texts)} embeddings, got {vectors.shape[0]}"
        )
        norms = np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-10
        return vectors / norms

    def _load_or_build_embeddings(self) -> np.ndarray:
        chunk_ids = np.array([c.chunk_id for c in self.chunks])
        if CACHE_PATH.exists():
            data = np.load(CACHE_PATH, allow_pickle=True)
            if (
                np.array_equal(data["chunk_ids"], chunk_ids)
                and data["embeddings"].shape[0] == len(chunk_ids)
            ):
                return data["embeddings"]

        texts = [c.text for c in self.chunks]
        embeddings = self._embed_texts(texts, task_type="RETRIEVAL_DOCUMENT")
        np.savez(CACHE_PATH, chunk_ids=chunk_ids, embeddings=embeddings)
        return embeddings

    def retrieve(self, query: str, top_k: int = 4) -> List[Tuple[Chunk, float]]:
        q_vec = self._embed_texts([query], task_type="RETRIEVAL_QUERY")[0]
        scores = self.embeddings @ q_vec
        top_indices = np.argsort(scores)[::-1][:top_k]

        results: List[Tuple[Chunk, float]] = []
        for idx in top_indices:
            score = float(scores[idx])
            if score >= self.min_score:
                results.append((self.chunks[idx], round(score, 4)))
        return results