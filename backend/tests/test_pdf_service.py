import pytest
from app.services.pdf_service import (
    validate_pdf_file,
    sanitize_filename,
    chunk_page_text,
    extract_and_chunk_pdf,
    PDFValidationError,
)
from app.models.document import DocumentStatus


def test_sanitize_filename():
    assert sanitize_filename("research_paper.pdf") == "research_paper.pdf"
    assert sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitize_filename("paper with spaces #1 (v2).pdf") == "paper_with_spaces_1_v2.pdf"
    assert sanitize_filename("") == "document.pdf"


def test_validate_pdf_file_valid(create_sample_pdf):
    pdf_bytes = create_sample_pdf(["Hello world research document"])
    # Should not raise
    validate_pdf_file("test.pdf", pdf_bytes, max_size_bytes=25 * 1024 * 1024)


def test_validate_pdf_file_invalid_extension():
    with pytest.raises(PDFValidationError, match="Invalid file extension"):
        validate_pdf_file("document.txt", b"%PDF-1.4 test", max_size_bytes=1000)


def test_validate_pdf_file_empty_bytes():
    with pytest.raises(PDFValidationError, match="empty"):
        validate_pdf_file("test.pdf", b"", max_size_bytes=1000)


def test_validate_pdf_file_invalid_magic_bytes():
    with pytest.raises(PDFValidationError, match="Invalid file signature"):
        validate_pdf_file("test.pdf", b"NOT_A_PDF_CONTENT", max_size_bytes=1000)


def test_validate_pdf_file_exceeds_size():
    with pytest.raises(PDFValidationError, match="exceeds maximum allowed limit"):
        validate_pdf_file("test.pdf", b"%PDF-" + b"0" * 200, max_size_bytes=100)


def test_chunk_page_text_short():
    short_text = "This is a short paragraph from page 1."
    chunks = chunk_page_text(short_text, page_number=1, chunk_size=1000, overlap=150)
    assert len(chunks) == 1
    assert chunks[0]["page_number"] == 1
    assert chunks[0]["text"] == short_text
    assert chunks[0]["character_count"] == len(short_text)


def test_chunk_page_text_sliding_window():
    # Construct a long text of ~2500 characters
    paragraphs = [
        f"Paragraph {i}: " + ("Sentence explaining key research findings. " * 8)
        for i in range(1, 6)
    ]
    long_text = "\n\n".join(paragraphs)

    chunks = chunk_page_text(long_text, page_number=3, chunk_size=800, overlap=100)
    assert len(chunks) > 1

    # Verify every chunk preserves the page citation
    for chunk in chunks:
        assert chunk["page_number"] == 3
        assert len(chunk["text"]) > 0
        assert chunk["character_count"] == len(chunk["text"])


def test_extract_and_chunk_pdf_multipage(tmp_path, create_sample_pdf):
    page1 = "Page 1 Content: Attention is all you need. Transformers are revolutionary."
    page2 = "Page 2 Content: Self-attention mechanism and multi-head attention."
    pdf_bytes = create_sample_pdf([page1, page2])

    test_file = tmp_path / "sample.pdf"
    test_file.write_bytes(pdf_bytes)

    status, page_count, total_chars, chunks, err = extract_and_chunk_pdf(str(test_file))

    assert status == DocumentStatus.READY
    assert page_count == 2
    assert total_chars > 0
    assert len(chunks) >= 2
    assert err is None

    # Check page citations
    page_numbers = {c["page_number"] for c in chunks}
    assert page_numbers == {1, 2}


def test_extract_and_chunk_scanned_pdf(tmp_path, create_scanned_pdf):
    pdf_bytes = create_scanned_pdf(page_count=3)
    test_file = tmp_path / "scanned.pdf"
    test_file.write_bytes(pdf_bytes)

    status, page_count, total_chars, chunks, err = extract_and_chunk_pdf(str(test_file))

    assert status == DocumentStatus.SCANNED_UNSUPPORTED
    assert page_count == 3
    assert total_chars == 0
    assert len(chunks) == 0
    assert "scanned" in err.lower() or "unsupported" in err.lower()
