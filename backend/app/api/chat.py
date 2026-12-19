from fastapi import APIRouter, HTTPException, status
from app.models.rag_schemas import ChatRequest, ChatResponse
from app.services.rag_service import rag_service
from app.services.ollama_service import (
    OllamaConnectionError,
    OllamaModelNotFoundError,
    OllamaTimeoutError,
    OllamaError,
)
from app.core.logging import logger

router = APIRouter(prefix="/api/chat", tags=["RAG & Chat"])


@router.post("", response_model=ChatResponse)
def cross_document_chat(request: ChatRequest) -> ChatResponse:
    """
    Cross-document conversational search and QA grounded in research paper citations.
    Retrieves top relevant passages using FAISS cosine similarity and generates an answer using local Ollama.
    """
    try:
        return rag_service.answer_chat(
            question=request.question,
            document_ids=request.document_ids,
            top_k=request.top_k or 5,
        )
    except OllamaConnectionError as ce:
        logger.error(f"Chat failed - Ollama connection error: {ce}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(ce),
        )
    except OllamaModelNotFoundError as me:
        logger.error(f"Chat failed - Model not found: {me}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(me),
        )
    except OllamaTimeoutError as te:
        logger.error(f"Chat timed out: {te}")
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(te),
        )
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred during chat processing: {str(e)}",
        )
