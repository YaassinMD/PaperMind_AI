import os
import re
import pymupdf as fitz  # PyMuPDF
from pathlib import Path
from typing import List, Dict, Any, Tuple
from app.models.document import DocumentStatus
from app.core.logging import logger


class PDFValidationError(Exception):
    """Raised when PDF file validation fails."""
    pass


def sanitize_filename(filename: str) -> str:
    """
    Sanitize the uploaded filename to prevent directory traversal and special character issues.
    """
    # Extract only the base name
    base_name = os.path.basename(filename)
    # Remove path traversal characters
    base_name = re.sub(r'[\/\\:\*\?"<>\|]', '_', base_name)
    # Replace whitespace with underscore
    base_name = re.sub(r'\s+', '_', base_name)
    # Keep only alphanumeric, dots, underscores, hyphens
    base_name = re.sub(r'[^\w\.-]', '', base_name)
    # If empty after cleanup, provide default
    if not base_name or base_name == ".pdf":
        base_name = "document.pdf"
    return base_name


def validate_pdf_file(filename: str, file_bytes: bytes, max_size_bytes: int) -> None:
    """
    Validate PDF extension, file size, non-empty content, and magic bytes signature.
    """
    # Check file size
    if len(file_bytes) == 0:
        raise PDFValidationError("The submitted file is completely empty (0 bytes).")

    if len(file_bytes) > max_size_bytes:
        max_mb = max_size_bytes // (1024 * 1024)
        actual_mb = len(file_bytes) / (1024 * 1024)
        raise PDFValidationError(
            f"File size ({actual_mb:.2f} MB) exceeds maximum allowed limit of {max_mb} MB."
        )

    # Check extension
    if not filename.lower().endswith(".pdf"):
        raise PDFValidationError(f"Invalid file extension for '{filename}'. Only .pdf files are accepted.")

    # Check PDF magic bytes (%PDF- signature in first 1024 bytes)
    header = file_bytes[:1024]
    if b"%PDF-" not in header:
        raise PDFValidationError(
            f"Invalid file signature for '{filename}'. File header does not contain valid '%PDF-' signature."
        )


def chunk_page_text(
    text: str,
    page_number: int,
    chunk_size: int = 1000,
    overlap: int = 150,
) -> List[Dict[str, Any]]:
    """
    Chunk text strictly within a single page boundary, preserving the page citation.
    Uses paragraph/sentence/word boundary awareness with approximate target size and overlap.
    """
    cleaned = text.strip()
    if not cleaned:
        return []

    # If page text fits in one chunk
    if len(cleaned) <= chunk_size:
        return [
            {
                "page_number": page_number,
                "text": cleaned,
                "character_count": len(cleaned),
            }
        ]

    chunks = []
    start = 0
    text_len = len(cleaned)

    while start < text_len:
        end = min(start + chunk_size, text_len)

        if end < text_len:
            # Look for natural split point within overlap window: [end - overlap, end]
            search_start = max(start, end - overlap)
            segment = cleaned[search_start:end]

            # Try splitting by paragraph break first
            p_idx = segment.rfind("\n\n")
            if p_idx != -1:
                split_point = search_start + p_idx + 2
            else:
                # Try splitting by sentence end (. ! ?)
                s_match = list(re.finditer(r'[\.\!\?]\s', segment))
                if s_match:
                    last_s = s_match[-1]
                    split_point = search_start + last_s.end()
                else:
                    # Try newline
                    n_idx = segment.rfind("\n")
                    if n_idx != -1:
                        split_point = search_start + n_idx + 1
                    else:
                        # Try whitespace
                        w_idx = segment.rfind(" ")
                        if w_idx != -1:
                            split_point = search_start + w_idx + 1
                        else:
                            split_point = end
            end = max(start + 1, split_point)

        chunk_text = cleaned[start:end].strip()
        if chunk_text:
            chunks.append(
                {
                    "page_number": page_number,
                    "text": chunk_text,
                    "character_count": len(chunk_text),
                }
            )

        if end >= text_len:
            break

        # Move forward, stepping back by overlap while ensuring positive forward progress
        start = max(start + 1, end - overlap)

    return chunks


def extract_and_chunk_pdf(
    file_path: str,
    chunk_size: int = 1000,
    overlap: int = 150,
) -> Tuple[DocumentStatus, int, int, List[Dict[str, Any]], str | None]:
    """
    Extract text page by page from PDF using PyMuPDF and generate chunks with original 1-based page citations.
    Returns: (status, page_count, total_characters, chunks, error_message)
    """
    try:
        doc = fitz.open(file_path)
    except Exception as e:
        logger.error(f"Failed to open PDF at {file_path}: {e}")
        return (
            DocumentStatus.FAILED,
            0,
            0,
            [],
            f"PyMuPDF could not read this PDF document: {str(e)}",
        )

    try:
        page_count = doc.page_count
        if page_count == 0:
            return (
                DocumentStatus.EMPTY,
                0,
                0,
                [],
                "The PDF document contains 0 pages.",
            )

        total_characters = 0
        all_chunks: List[Dict[str, Any]] = []
        page_texts: List[Tuple[int, str]] = []

        # Extract page by page with 1-based page numbering
        for page_idx in range(page_count):
            page_num = page_idx + 1
            page = doc[page_idx]
            extracted = page.get_text("text") or ""
            # Normalize carriage returns
            normalized = extracted.replace("\r\n", "\n").replace("\r", "\n")
            clean_text = normalized.strip()

            page_texts.append((page_num, clean_text))
            total_characters += len(clean_text)

        # Detect scanned or empty PDF
        if total_characters == 0:
            logger.warning(
                f"PDF at {file_path} contains {page_count} pages but 0 extractable text characters."
            )
            return (
                DocumentStatus.SCANNED_UNSUPPORTED,
                page_count,
                0,
                [],
                "No extractable text found. The document appears to be a scanned or image-only PDF, which requires OCR (not supported in Phase 1).",
            )

        # Generate chunks page by page to strictly preserve page citations
        chunk_idx = 0
        for page_num, text in page_texts:
            if not text:
                continue
            page_chunks = chunk_page_text(
                text=text,
                page_number=page_num,
                chunk_size=chunk_size,
                overlap=overlap,
            )
            for c in page_chunks:
                c["chunk_index"] = chunk_idx
                all_chunks.append(c)
                chunk_idx += 1

        return (DocumentStatus.READY, page_count, total_characters, all_chunks, None)

    finally:
        doc.close()
