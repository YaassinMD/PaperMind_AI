import threading
from typing import List, Optional
import numpy as np
from app.core.config import settings
from app.core.logging import logger


class EmbeddingService:
    """
    Singleton service for generating text embeddings using sentence-transformers.
    Loads sentence-transformers/all-MiniLM-L6-v2 once in memory.
    """
    _instance: Optional["EmbeddingService"] = None
    _lock = threading.Lock()

    def __init__(self):
        self.model_name = settings.EMBEDDING_MODEL_NAME
        self.dimension = settings.EMBEDDING_DIMENSION
        self._model = None
        self._load_lock = threading.Lock()

    @classmethod
    def get_instance(cls) -> "EmbeddingService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def _get_model(self):
        if self._model is None:
            with self._load_lock:
                if self._model is None:
                    logger.info(f"Loading embedding model: {self.model_name}...")
                    from sentence_transformers import SentenceTransformer
                    # Attempt local cache first to avoid network delay
                    try:
                        self._model = SentenceTransformer(self.model_name, local_files_only=True)
                    except Exception:
                        self._model = SentenceTransformer(self.model_name)
                    logger.info(f"Embedding model '{self.model_name}' loaded successfully.")
        return self._model

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        """
        Generate L2-normalized embeddings for a list of texts.
        Returns shape (len(texts), dimension) with dtype float32.
        """
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        model = self._get_model()
        # normalize_embeddings=True ensures inner-product search equals cosine similarity
        embeddings = model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return embeddings.astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        """
        Generate L2-normalized embedding for a single query string.
        Returns shape (1, dimension) with dtype float32.
        """
        model = self._get_model()
        embedding = model.encode(
            [query],
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return embedding.astype(np.float32)


embedding_service = EmbeddingService.get_instance()
