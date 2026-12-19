import json
from unittest.mock import patch
import pytest
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.services.vector_store import vector_store
from app.services.ollama_service import (
    OllamaService,
    OllamaConnectionError,
    OllamaModelNotFoundError,
)


@pytest.fixture
def setup_two_sample_papers(db_session):
    doc1 = Document(
        id="doc_transformer",
        filename="attention.pdf",
        original_filename="attention.pdf",
        file_path="attention.pdf",
        file_size_bytes=5000,
        page_count=5,
        total_characters=1500,
        chunk_count=2,
        status=DocumentStatus.READY.value,
    )
    chunk1_1 = DocumentChunk(
        id="chk_t1",
        document_id="doc_transformer",
        chunk_index=0,
        page_number=1,
        text="The dominant sequence transduction models are based on complex recurrent or convolutional neural networks.",
        character_count=107,
    )
    chunk1_2 = DocumentChunk(
        id="chk_t2",
        document_id="doc_transformer",
        chunk_index=1,
        page_number=2,
        text="We propose the Transformer, a model architecture eschewing recurrence and relying entirely on an attention mechanism.",
        character_count=119,
    )

    doc2 = Document(
        id="doc_bert",
        filename="bert.pdf",
        original_filename="bert.pdf",
        file_path="bert.pdf",
        file_size_bytes=6000,
        page_count=6,
        total_characters=1800,
        chunk_count=2,
        status=DocumentStatus.READY.value,
    )
    chunk2_1 = DocumentChunk(
        id="chk_b1",
        document_id="doc_bert",
        chunk_index=0,
        page_number=1,
        text="We introduce a new language representation model called BERT, which stands for Bidirectional Encoder Representations from Transformers.",
        character_count=136,
    )
    chunk2_2 = DocumentChunk(
        id="chk_b2",
        document_id="doc_bert",
        chunk_index=1,
        page_number=3,
        text="BERT is designed to pre-train deep bidirectional representations from unlabeled text by jointly conditioning on both left and right context.",
        character_count=140,
    )

    db_session.add_all([doc1, chunk1_1, chunk1_2, doc2, chunk2_1, chunk2_2])
    db_session.commit()

    # Index both in vector store
    vector_store.rebuild_from_db(db_session)
    return doc1, doc2


def test_status_endpoints(client):
    # LLM status
    res = client.get("/api/llm/status")
    assert res.status_code == 200
    data = res.json()
    assert "configured_model" in data
    assert "ollama_url" in data

    # RAG status
    rag_res = client.get("/api/rag/status")
    assert rag_res.status_code == 200
    rag_data = rag_res.json()
    assert "total_chunks_indexed" in rag_data
    assert "embedding_model" in rag_data
    assert rag_data["embedding_dimension"] == 384


def test_chat_grounded_citations(client, setup_two_sample_papers):
    mock_llm_answer = "The Transformer replaces recurrence with self-attention mechanisms."

    with patch("app.services.ollama_service.OllamaService.chat", return_value=mock_llm_answer):
        response = client.post(
            "/api/chat",
            json={
                "question": "What architecture does the Transformer propose?",
                "top_k": 3,
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == mock_llm_answer
    assert len(data["citations"]) > 0

    citation = data["citations"][0]
    assert "document_id" in citation
    assert "filename" in citation
    assert "page_number" in citation
    assert citation["page_number"] >= 1
    assert "chunk_id" in citation
    assert "excerpt" in citation


def test_chat_missing_ollama_error(client, setup_two_sample_papers):
    with patch(
        "app.services.ollama_service.OllamaService.chat",
        side_effect=OllamaConnectionError("Ollama daemon is not running"),
    ):
        response = client.post(
            "/api/chat",
            json={"question": "Test query"},
        )
    assert response.status_code == 503
    assert "Ollama daemon is not running" in response.json()["detail"]


def test_document_summary_mocked_llm(client, setup_two_sample_papers):
    doc1, _ = setup_two_sample_papers

    mock_summary_json = json.dumps(
        {
            "research_objective": "Propose an attention-only sequence transduction architecture.",
            "methodology": "Multi-head scaled dot-product attention without recurrence.",
            "main_findings": ["Trained faster than recurrent architectures.", "State-of-the-art translation BLEU scores."],
            "important_concepts": ["Self-Attention", "Positional Encoding", "Multi-Head Attention"],
            "limitations": "Computational complexity scales quadratically with sequence length.",
        }
    )

    with patch("app.services.ollama_service.OllamaService.chat", return_value=mock_summary_json):
        response = client.post(f"/api/documents/{doc1.id}/summary")

    assert response.status_code == 200
    data = response.json()
    assert data["document_id"] == doc1.id
    assert data["filename"] == "attention.pdf"
    assert data["summary"]["research_objective"] == "Propose an attention-only sequence transduction architecture."
    assert len(data["summary"]["main_findings"]) == 2
    assert len(data["citations"]) > 0
    assert data["citations"][0]["page_number"] >= 1


def test_paper_comparison_mocked_llm(client, setup_two_sample_papers):
    doc1, doc2 = setup_two_sample_papers

    mock_comparison_json = json.dumps(
        {
            "objectives": "Transformer focuses on machine translation; BERT focuses on general language representations.",
            "methodologies": "Transformer uses encoder-decoder; BERT uses encoder-only bidirectional masking.",
            "models_and_algorithms": "Self-attention versus masked language modeling.",
            "datasets": "WMT 2014 English-to-German versus BooksCorpus and Wikipedia.",
            "results": "Transformer achieved 28.4 BLEU; BERT achieved SOTA across 11 NLP tasks.",
            "strengths": "Fast parallel training versus general pre-trained embeddings.",
            "limitations": "Quadratic attention memory versus heavy compute requirements.",
        }
    )

    with patch("app.services.ollama_service.OllamaService.chat", return_value=mock_comparison_json):
        response = client.post(
            "/api/compare",
            json={"document_id_1": doc1.id, "document_id_2": doc2.id},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["document_1"]["id"] == doc1.id
    assert data["document_2"]["id"] == doc2.id
    assert "objectives" in data["comparison"]
    assert "methodologies" in data["comparison"]
    assert len(data["citations_doc_1"]) > 0
    assert len(data["citations_doc_2"]) > 0


def test_paper_comparison_same_document_rejected(client, setup_two_sample_papers):
    doc1, _ = setup_two_sample_papers
    response = client.post(
        "/api/compare",
        json={"document_id_1": doc1.id, "document_id_2": doc1.id},
    )
    assert response.status_code == 400


def test_quiz_generation_and_retry(client, setup_two_sample_papers):
    doc1, _ = setup_two_sample_papers

    valid_quiz_json = json.dumps(
        [
            {
                "question": "What replaces recurrence in the Transformer model?",
                "options": ["Self-Attention", "LSTM", "Markov Chains", "Convolution"],
                "correct_answer": "Self-Attention",
                "explanation": "The Transformer relies entirely on self-attention mechanisms.",
                "document_id": doc1.id,
                "source_document": doc1.original_filename,
                "page_number": 2,
            }
        ]
    )

    # First attempt returns invalid text, second attempt returns valid JSON to test retry mechanism
    with patch(
        "app.services.ollama_service.OllamaService.chat",
        side_effect=["Not JSON output", valid_quiz_json],
    ):
        response = client.post(
            "/api/quiz",
            json={
                "document_ids": [doc1.id],
                "num_questions": 1,
                "difficulty": "Easy",
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["total_questions"] == 1
    assert len(data["questions"]) == 1
    q = data["questions"][0]
    assert q["question"] == "What replaces recurrence in the Transformer model?"
    assert len(q["options"]) == 4
    assert q["correct_answer"] == "Self-Attention"
    assert q["page_number"] == 2
    assert q["source_document"] == "attention.pdf"
