from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.schemas import (
    DocumentResponse,
    DocumentDetailResponse,
    UploadResponse,
    UploadItemResult,
)
from app.models.rag_schemas import DocumentSummaryResponse
from app.models.document import DocumentStatus
from app.services.document_service import (
    process_single_upload,
    list_documents,
    get_document_by_id,
    delete_document,
)
from app.services.rag_service import rag_service
from app.services.ollama_service import (
    OllamaConnectionError,
    OllamaModelNotFoundError,
    OllamaTimeoutError,
)
from app.core.logging import logger

router = APIRouter(prefix="/api/documents", tags=["Documents"])


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_documents(
    files: List[UploadFile] = File(..., description="One or more PDF research documents"),
    db: Session = Depends(get_db),
) -> UploadResponse:
    """
    Upload one or multiple PDF research documents.
    Validates file signatures, extensions, and sizes (up to 25 MB).
    Extracts text page-by-page using PyMuPDF and creates text chunks preserving page citations.
    """
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one PDF file must be provided.",
        )

    results: List[UploadItemResult] = []
    success_count = 0
    failed_count = 0

    for upload_file in files:
        try:
            content = await upload_file.read()
            filename = upload_file.filename or "unknown.pdf"

            item_result = process_single_upload(
                db=db,
                original_filename=filename,
                file_bytes=content,
            )

            results.append(item_result)
            if item_result.status in (DocumentStatus.READY, DocumentStatus.SCANNED_UNSUPPORTED):
                success_count += 1
            else:
                failed_count += 1

        except Exception as e:
            logger.error(f"Error handling file '{upload_file.filename}': {e}")
            results.append(
                UploadItemResult(
                    id=None,
                    filename=upload_file.filename or "unknown.pdf",
                    status=DocumentStatus.FAILED,
                    message=f"Server upload processing failed: {str(e)}",
                )
            )
            failed_count += 1

    return UploadResponse(
        total_received=len(files),
        successful_count=success_count,
        failed_count=failed_count,
        documents=results,
    )


@router.get("", response_model=List[DocumentResponse])
def get_all_documents(db: Session = Depends(get_db)) -> List[DocumentResponse]:
    """
    Retrieve all uploaded research documents and their processing statuses.
    """
    return list_documents(db)


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document(document_id: str, db: Session = Depends(get_db)) -> DocumentDetailResponse:
    """
    Retrieve detailed metadata and text chunks for a specific document.
    """
    doc = get_document_by_id(db, document_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with ID '{document_id}' was not found.",
        )
    return doc


@router.post("/{document_id}/summary", response_model=DocumentSummaryResponse)
def generate_document_summary(document_id: str, db: Session = Depends(get_db)) -> DocumentSummaryResponse:
    """
    Generate an academic summary for a research paper containing:
    - Research objective
    - Methodology
    - Main findings
    - Important concepts
    - Limitations (when supported)
    Processes long documents in batches and synthesizes findings with source metadata.
    """
    try:
        return rag_service.summarize_document(document_id=document_id, db=db)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except OllamaConnectionError as ce:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(ce))
    except OllamaModelNotFoundError as me:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(me))
    except OllamaTimeoutError as te:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(te))
    except Exception as e:
        logger.error(f"Summary generation error for '{document_id}': {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document summary generation failed: {str(e)}",
        )


@router.delete("/{document_id}", status_code=status.HTTP_200_OK)
def remove_document(document_id: str, db: Session = Depends(get_db)):
    """
    Delete a document, its persisted chunks, and its underlying PDF file from disk.
    """
    deleted = delete_document(db, document_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with ID '{document_id}' was not found.",
        )
    return {
        "success": True,
        "message": f"Document '{document_id}' deleted successfully.",
        "document_id": document_id,
    }
