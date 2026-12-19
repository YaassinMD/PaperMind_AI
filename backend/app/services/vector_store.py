import os
import json
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
import faiss
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.logging import logger
from app.services.embedding_service import embedding_service
from app.models.document import Document, DocumentChunk, DocumentStatus


class VectorStoreService:
    """
    Persistent Vector Store backed by FAISS IndexFlatIP (cosine similarity on normalized vectors)
    and JSON metadata mapping. Synchronizes with SQLite document chunks.
    """
    _instance: Optional["VectorStoreService"] = None
    _lock = threading.Lock()

    def __init__(self):
        self.dimension = settings.EMBEDDING_DIMENSION
        self.index_path = settings.faiss_index_path
        self.metadata_path = settings.faiss_metadata_path
        self.index: faiss.IndexFlatIP = faiss.IndexFlatIP(self.dimension)
        self.metadata: List[Dict[str, Any]] = []
        self._rw_lock = threading.Lock()

        # Try loading persisted index on startup
        self.load_index()

    @classmethod
    def get_instance(cls) -> "VectorStoreService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def _init_empty_index(self) -> None:
        """Reset to an empty FAISS index and empty metadata."""
        self.index = faiss.IndexFlatIP(self.dimension)
        self.metadata = []

    def load_index(self) -> bool:
        """
        Load index and metadata from disk. If missing or corrupted, initializes an empty index.
        """
        with self._rw_lock:
            if not self.index_path.exists() or not self.metadata_path.exists():
                logger.info("No existing FAISS index found on disk. Initialized empty index.")
                self._init_empty_index()
                return False

            try:
                loaded_index = faiss.read_index(str(self.index_path))
                with open(self.metadata_path, "r", encoding="utf-8") as f:
                    loaded_meta = json.load(f)

                if loaded_index.ntotal != len(loaded_meta):
                    logger.warning(
                        f"Corrupted index detected: FAISS count ({loaded_index.ntotal}) != metadata count ({len(loaded_meta)}). Reinitializing."
                    )
                    self._init_empty_index()
                    return False

                self.index = loaded_index
                self.metadata = loaded_meta
                logger.info(
                    f"Successfully loaded FAISS index with {self.index.ntotal} chunk vectors from {self.index_path}."
                )
                return True

            except Exception as e:
                logger.error(f"Error loading FAISS index or metadata from disk: {e}. Reinitializing empty index.")
                self._init_empty_index()
                return False

    def save_index(self) -> None:
        """
        Persist FAISS index and metadata to data/indexes/.
        """
        try:
            settings.INDEX_DIR.mkdir(parents=True, exist_ok=True)
            faiss.write_index(self.index, str(self.index_path))
            with open(self.metadata_path, "w", encoding="utf-8") as f:
                json.dump(self.metadata, f, ensure_ascii=False, indent=2)
            logger.info(f"Persisted {self.index.ntotal} vectors and metadata to {settings.INDEX_DIR}.")
        except Exception as e:
            logger.error(f"Failed to persist FAISS index to disk: {e}")

    def add_document_chunks(
        self,
        document_id: str,
        filename: str,
        chunks: List[Dict[str, Any]],
    ) -> None:
        """
        Embed and append newly uploaded document chunks into the FAISS index and metadata.
        """
        if not chunks:
            return

        texts = [c["text"] for c in chunks]
        embeddings = embedding_service.embed_texts(texts)

        with self._rw_lock:
            self.index.add(embeddings)
            for c in chunks:
                self.metadata.append(
                    {
                        "chunk_id": c.get("id") or c.get("chunk_id", ""),
                        "document_id": document_id,
                        "filename": filename,
                        "page_number": c["page_number"],
                        "chunk_index": c.get("chunk_index", 0),
                        "text": c["text"],
                        "character_count": c.get("character_count", len(c["text"])),
                    }
                )
            self.save_index()

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        document_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Perform cosine similarity vector search across all or selected documents.
        Never loses source document ID or original page citations.
        """
        with self._rw_lock:
            total_items = self.index.ntotal
            if total_items == 0:
                return []

            # If filtering by document_ids, retrieve more candidates then filter
            fetch_k = total_items if document_ids else min(top_k, total_items)
            distances, indices = self.index.search(query_embedding, fetch_k)

            results: List[Dict[str, Any]] = []
            allowed_docs = set(document_ids) if document_ids else None

            for dist, idx in zip(distances[0], indices[0]):
                if idx < 0 or idx >= len(self.metadata):
                    continue

                item = self.metadata[idx]
                if allowed_docs is not None and item["document_id"] not in allowed_docs:
                    continue

                res = dict(item)
                res["similarity_score"] = float(dist)
                results.append(res)

                if len(results) >= top_k:
                    break

            return results

    def rebuild_from_db(self, db: Session) -> int:
        """
        Reconstruct FAISS index and metadata from scratch using ready documents in SQLite.
        Guarantees safe state synchronization after deletions.
        """
        logger.info("Rebuilding vector store index from SQLite database...")
        # Query ready documents and their chunks
        ready_docs = db.query(Document).filter(Document.status == DocumentStatus.READY.value).all()
        doc_map = {d.id: d.original_filename for d in ready_docs}

        if not ready_docs:
            with self._rw_lock:
                self._init_empty_index()
                self.save_index()
            logger.info("No ready documents found. Vector index reset to empty.")
            return 0

        ready_doc_ids = list(doc_map.keys())
        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id.in_(ready_doc_ids))
            .order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
            .all()
        )

        if not chunks:
            with self._rw_lock:
                self._init_empty_index()
                self.save_index()
            return 0

        texts = [c.text for c in chunks]
        embeddings = embedding_service.embed_texts(texts)

        with self._rw_lock:
            self._init_empty_index()
            self.index.add(embeddings)
            for c in chunks:
                self.metadata.append(
                    {
                        "chunk_id": c.id,
                        "document_id": c.document_id,
                        "filename": doc_map.get(c.document_id, "unknown.pdf"),
                        "page_number": c.page_number,
                        "chunk_index": c.chunk_index,
                        "text": c.text,
                        "character_count": c.character_count,
                    }
                )
            self.save_index()

        logger.info(f"Rebuilt index with {len(chunks)} chunks across {len(ready_docs)} documents.")
        return len(chunks)

    def get_status(self) -> Dict[str, Any]:
        """Return diagnostic metrics of the current vector index."""
        with self._rw_lock:
            doc_ids = list({m["document_id"] for m in self.metadata})
            return {
                "status": "ready" if self.index.ntotal > 0 else "empty",
                "total_chunks_indexed": self.index.ntotal,
                "total_documents_indexed": len(doc_ids),
                "embedding_model": settings.EMBEDDING_MODEL_NAME,
                "embedding_dimension": self.dimension,
                "index_persisted": self.index_path.exists() and self.metadata_path.exists(),
                "index_file_path": str(self.index_path),
                "indexed_document_ids": doc_ids,
            }


vector_store = VectorStoreService.get_instance()
