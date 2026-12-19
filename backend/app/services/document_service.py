import os
import uuid
from pathlib import Path
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.logging import logger
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.models.schemas import UploadItemResult
from app.services.pdf_service import (
    validate_pdf_file,
    sanitize_filename,
    extract_and_chunk_pdf,
    PDFValidationError,
)


def save_pdf_to_disk(file_bytes: bytes, original_filename: str) -> Tuple[str, str, Path]:
    """
    Generate unique document ID and safe filename, then persist PDF to uploads directory.
    Returns: (document_id, safe_filename, full_file_path)
    """
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    clean_name = sanitize_filename(original_filename)
    safe_filename = f"{doc_id}_{clean_name}"
    file_path = settings.UPLOAD_DIR / safe_filename

    with open(file_path, "wb") as f:
        f.write(file_bytes)

    return doc_id, safe_filename, file_path


def process_single_upload(
    db: Session,
    original_filename: str,
    file_bytes: bytes,
) -> UploadItemResult:
    """
    Validates, saves, extracts, chunks, and persists a single uploaded PDF.
    """
    # 1. Validation
    try:
        validate_pdf_file(
            filename=original_filename,
            file_bytes=file_bytes,
            max_size_bytes=settings.MAX_FILE_SIZE_BYTES,
        )
    except PDFValidationError as ve:
        logger.warning(f"Upload validation failed for '{original_filename}': {ve}")
        return UploadItemResult(
            id=None,
            filename=original_filename,
            status=DocumentStatus.FAILED,
            message=str(ve),
        )
    except Exception as e:
        logger.error(f"Unexpected validation error for '{original_filename}': {e}")
        return UploadItemResult(
            id=None,
            filename=original_filename,
            status=DocumentStatus.FAILED,
            message=f"Validation failed: {str(e)}",
        )

    # 2. Save file to disk
    try:
        doc_id, safe_filename, file_path = save_pdf_to_disk(file_bytes, original_filename)
    except Exception as e:
        logger.error(f"Failed to write uploaded file to disk for '{original_filename}': {e}")
        return UploadItemResult(
            id=None,
            filename=original_filename,
            status=DocumentStatus.FAILED,
            message=f"Disk storage error: {str(e)}",
        )

    # 3. Text extraction and chunking
    status, page_count, total_chars, chunks, error_msg = extract_and_chunk_pdf(
        file_path=str(file_path),
        chunk_size=settings.CHUNK_SIZE,
        overlap=settings.CHUNK_OVERLAP,
    )

    # 4. Database persistence
    try:
        doc = Document(
            id=doc_id,
            filename=safe_filename,
            original_filename=original_filename,
            file_path=str(file_path),
            file_size_bytes=len(file_bytes),
            page_count=page_count,
            total_characters=total_chars,
            chunk_count=len(chunks),
            status=status.value,
            error_message=error_msg,
        )
        db.add(doc)

        # If READY, persist all chunk records
        saved_chunk_payloads = []
        if status == DocumentStatus.READY and chunks:
            for c in chunks:
                chunk_id = f"chk_{uuid.uuid4().hex[:12]}"
                chunk_obj = DocumentChunk(
                    id=chunk_id,
                    document_id=doc_id,
                    chunk_index=c["chunk_index"],
                    page_number=c["page_number"],
                    text=c["text"],
                    character_count=c["character_count"],
                )
                db.add(chunk_obj)
                saved_chunk_payloads.append(
                    {
                        "id": chunk_id,
                        "page_number": c["page_number"],
                        "chunk_index": c["chunk_index"],
                        "text": c["text"],
                        "character_count": c["character_count"],
                    }
                )

        db.commit()
        db.refresh(doc)

        # Index vectors in FAISS if READY
        if status == DocumentStatus.READY and saved_chunk_payloads:
            try:
                from app.services.vector_store import vector_store
                vector_store.add_document_chunks(
                    document_id=doc.id,
                    filename=doc.original_filename,
                    chunks=saved_chunk_payloads,
                )
            except Exception as ve:
                logger.error(f"Vector store indexing failed for document '{doc.id}': {ve}")

        success_message = (
            "Document processed and indexed successfully."
            if status == DocumentStatus.READY
            else (error_msg or f"Document processing finished with status: {status.value}")
        )

        return UploadItemResult(
            id=doc.id,
            filename=original_filename,
            status=status,
            message=success_message,
            page_count=doc.page_count,
            chunk_count=doc.chunk_count,
            total_characters=doc.total_characters,
        )

    except Exception as e:
        db.rollback()
        logger.error(f"Database error while saving document '{original_filename}': {e}")
        # Clean up file on failure
        if file_path.exists():
            try:
                os.remove(file_path)
            except OSError:
                pass
        return UploadItemResult(
            id=None,
            filename=original_filename,
            status=DocumentStatus.FAILED,
            message=f"Database transaction error: {str(e)}",
        )


def list_documents(db: Session) -> List[Document]:
    """Retrieve all uploaded documents ordered by creation time descending."""
    return db.query(Document).order_by(Document.created_at.desc()).all()


def get_document_by_id(db: Session, document_id: str) -> Optional[Document]:
    """Retrieve single document with chunks."""
    return db.query(Document).filter(Document.id == document_id).first()


def delete_document(db: Session, document_id: str) -> bool:
    """
    Delete document and all its chunks from the database, and remove stored PDF from disk.
    Returns True if found and deleted, False if not found.
    """
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        return False

    file_path = Path(doc.file_path)
    try:
        if file_path.exists():
            os.remove(file_path)
    except OSError as e:
        logger.warning(f"Could not remove PDF file '{file_path}' from disk: {e}")

    db.delete(doc)
    db.commit()
    logger.info(f"Document '{document_id}' and all associated chunks deleted successfully.")

    # Rebuild FAISS index safely after document deletion
    try:
        from app.services.vector_store import vector_store
        vector_store.rebuild_from_db(db)
    except Exception as e:
        logger.error(f"Failed to rebuild FAISS index after deletion of document '{document_id}': {e}")

    return True
