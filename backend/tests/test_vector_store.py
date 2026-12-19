import numpy as np
import pytest
from app.services.embedding_service import embedding_service
from app.services.vector_store import vector_store, VectorStoreService
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.core.config import settings


def test_embedding_generation():
    texts = [
        "Attention Is All You Need introduced the Transformer architecture.",
        "Deep convolutional networks for computer vision.",
    ]
    embeddings = embedding_service.embed_texts(texts)

    assert isinstance(embeddings, np.ndarray)
    assert embeddings.shape == (2, 384)
    assert embeddings.dtype == np.float32

    # Verify L2 normalization (norm should be ~1.0)
    for vec in embeddings:
        norm = np.linalg.norm(vec)
        assert pytest.approx(norm, abs=1e-4) == 1.0

    query_vec = embedding_service.embed_query("Transformer architecture")
    assert query_vec.shape == (1, 384)
    assert pytest.approx(np.linalg.norm(query_vec[0]), abs=1e-4) == 1.0


def test_index_persistence_and_loading(tmp_path):
    chunks = [
        {
            "id": "chk_001",
            "page_number": 1,
            "chunk_index": 0,
            "text": "First passage on artificial intelligence and machine learning.",
            "character_count": 60,
        },
        {
            "id": "chk_002",
            "page_number": 2,
            "chunk_index": 1,
            "text": "Second passage on reinforcement learning and policy gradients.",
            "character_count": 62,
        },
    ]

    vector_store.add_document_chunks(
        document_id="doc_test_1",
        filename="ai_overview.pdf",
        chunks=chunks,
    )

    assert vector_store.index.ntotal == 2
    assert len(vector_store.metadata) == 2

    # Save and reload
    vector_store.save_index()
    loaded_ok = vector_store.load_index()
    assert loaded_ok is True
    assert vector_store.index.ntotal == 2
    assert vector_store.metadata[0]["chunk_id"] == "chk_001"
    assert vector_store.metadata[0]["page_number"] == 1
    assert vector_store.metadata[0]["document_id"] == "doc_test_1"


def test_retrieval_relevance():
    quantum_chunk = {
        "id": "chk_quantum",
        "page_number": 3,
        "chunk_index": 0,
        "text": "Quantum computing utilizes qubits, quantum superposition, and entanglement for exponential speedups.",
        "character_count": 98,
    }
    biology_chunk = {
        "id": "chk_bio",
        "page_number": 1,
        "chunk_index": 0,
        "text": "Ribosomes perform protein synthesis through messenger RNA translation within the cell cytoplasm.",
        "character_count": 95,
    }

    vector_store.add_document_chunks("doc_q", "quantum.pdf", [quantum_chunk])
    vector_store.add_document_chunks("doc_b", "biology.pdf", [biology_chunk])

    query_vec = embedding_service.embed_query("qubit superposition quantum gates")
    results = vector_store.search(query_vec, top_k=2)

    assert len(results) == 2
    top_result = results[0]
    assert top_result["document_id"] == "doc_q"
    assert top_result["chunk_id"] == "chk_quantum"
    assert top_result["page_number"] == 3
    assert top_result["similarity_score"] > 0.4


def test_document_filtering():
    doc1_chunk = {
        "id": "chk_doc1",
        "page_number": 1,
        "chunk_index": 0,
        "text": "Machine learning algorithms learn patterns from training datasets.",
        "character_count": 66,
    }
    doc2_chunk = {
        "id": "chk_doc2",
        "page_number": 1,
        "chunk_index": 0,
        "text": "Machine learning algorithms optimize loss functions on benchmarks.",
        "character_count": 66,
    }

    vector_store.add_document_chunks("doc_alpha", "alpha.pdf", [doc1_chunk])
    vector_store.add_document_chunks("doc_beta", "beta.pdf", [doc2_chunk])

    query_vec = embedding_service.embed_query("machine learning")

    # Filter to only doc_beta
    results = vector_store.search(query_vec, top_k=5, document_ids=["doc_beta"])
    assert len(results) == 1
    assert results[0]["document_id"] == "doc_beta"


def test_deletion_and_rebuilding(db_session):
    doc_a = Document(
        id="doc_keep",
        filename="keep.pdf",
        original_filename="keep.pdf",
        file_path="keep.pdf",
        file_size_bytes=100,
        page_count=1,
        total_characters=50,
        chunk_count=1,
        status=DocumentStatus.READY.value,
    )
    chunk_a = DocumentChunk(
        id="chk_keep",
        document_id="doc_keep",
        chunk_index=0,
        page_number=1,
        text="Content of document that remains in the knowledge base.",
        character_count=55,
    )

    doc_b = Document(
        id="doc_del",
        filename="del.pdf",
        original_filename="del.pdf",
        file_path="del.pdf",
        file_size_bytes=100,
        page_count=1,
        total_characters=50,
        chunk_count=1,
        status=DocumentStatus.READY.value,
    )
    chunk_b = DocumentChunk(
        id="chk_del",
        document_id="doc_del",
        chunk_index=0,
        page_number=1,
        text="Content of document that will be deleted.",
        character_count=41,
    )

    db_session.add_all([doc_a, chunk_a, doc_b, chunk_b])
    db_session.commit()

    count = vector_store.rebuild_from_db(db_session)
    assert count == 2
    assert vector_store.index.ntotal == 2

    # Now delete doc_b from DB and rebuild
    db_session.delete(doc_b)
    db_session.commit()

    count_after = vector_store.rebuild_from_db(db_session)
    assert count_after == 1
    assert vector_store.index.ntotal == 1
    assert vector_store.metadata[0]["document_id"] == "doc_keep"


def test_empty_and_corrupted_index_handling():
    vector_store._init_empty_index()

    # Search on empty index
    query_vec = embedding_service.embed_query("test query")
    res = vector_store.search(query_vec, top_k=5)
    assert res == []

    # Corrupted index simulation
    with open(settings.faiss_index_path, "wb") as f:
        f.write(b"CORRUPTED_GARBAGE_BYTES")
    with open(settings.faiss_metadata_path, "w") as f:
        f.write("{not valid json")

    ok = vector_store.load_index()
    assert ok is False
    assert vector_store.index.ntotal == 0
    assert vector_store.metadata == []
