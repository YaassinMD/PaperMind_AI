from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.rag_schemas import (
    CompareRequest,
    CompareResponse,
    QuizRequest,
    QuizResponse,
    LLMStatusResponse,
    RAGStatusResponse,
)
from app.services.rag_service import rag_service
from app.services.ollama_service import (
    ollama_service,
    OllamaConnectionError,
    OllamaModelNotFoundError,
    OllamaTimeoutError,
)
from app.services.vector_store import vector_store
from app.core.config import settings
from app.core.logging import logger

router = APIRouter(tags=["AI Engine"])


@router.post("/api/compare", response_model=CompareResponse)
def compare_papers(request: CompareRequest, db: Session = Depends(get_db)) -> CompareResponse:
    """
    Compare two research papers across 7 dimensions:
    Objectives, Methodologies, Models & Algorithms, Datasets, Results, Strengths, and Limitations.
    """
    if request.document_id_1 == request.document_id_2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot compare a document to itself. Please provide two distinct document IDs.",
        )

    try:
        return rag_service.compare_documents(
            doc_id_1=request.document_id_1,
            doc_id_2=request.document_id_2,
            db=db,
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))
    except OllamaConnectionError as ce:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(ce))
    except OllamaModelNotFoundError as me:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(me))
    except OllamaTimeoutError as te:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(te))
    except Exception as e:
        logger.error(f"Compare error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Comparison failed: {str(e)}",
        )


@router.post("/api/quiz", response_model=QuizResponse)
def generate_quiz(request: QuizRequest, db: Session = Depends(get_db)) -> QuizResponse:
    """
    Generate grounded multiple-choice questions (MCQs) from selected research papers.
    Validates JSON schema and options count, retrying if necessary.
    """
    if not request.document_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one document ID must be specified for quiz generation.",
        )

    try:
        return rag_service.generate_quiz(
            document_ids=request.document_ids,
            num_questions=request.num_questions,
            difficulty=request.difficulty,
            db=db,
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except OllamaConnectionError as ce:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(ce))
    except OllamaModelNotFoundError as me:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(me))
    except OllamaTimeoutError as te:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(te))
    except Exception as e:
        logger.error(f"Quiz generation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Quiz generation failed: {str(e)}",
        )


@router.get("/api/llm/status", response_model=LLMStatusResponse)
def get_llm_status() -> LLMStatusResponse:
    """
    Check the connectivity of the local Ollama LLM and availability of the configured model.
    """
    connected, msg = ollama_service.check_connection()
    if not connected:
        return LLMStatusResponse(
            status="offline",
            ollama_url=settings.OLLAMA_BASE_URL,
            configured_model=settings.OLLAMA_MODEL,
            model_available=False,
            available_models=[],
            error=msg,
        )

    model_available, models, model_msg = ollama_service.check_model_available()
    return LLMStatusResponse(
        status="online" if model_available else "model_missing",
        ollama_url=settings.OLLAMA_BASE_URL,
        configured_model=settings.OLLAMA_MODEL,
        model_available=model_available,
        available_models=models,
        error=None if model_available else model_msg,
    )


@router.get("/api/rag/status", response_model=RAGStatusResponse)
def get_rag_status() -> RAGStatusResponse:
    """
    Retrieve real-time status of the FAISS vector index and embedding model.
    """
    status_data = vector_store.get_status()
    return RAGStatusResponse(
        status=status_data["status"],
        total_chunks_indexed=status_data["total_chunks_indexed"],
        total_documents_indexed=status_data["total_documents_indexed"],
        embedding_model=status_data["embedding_model"],
        embedding_dimension=status_data["embedding_dimension"],
        index_persisted=status_data["index_persisted"],
        index_file_path=status_data["index_file_path"],
        indexed_document_ids=status_data["indexed_document_ids"],
    )
