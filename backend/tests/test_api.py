import io
import pytest
from app.models.document import DocumentStatus


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "PaperMind AI"
    assert data["database"] == "connected"


def test_upload_single_valid_pdf(client, create_sample_pdf):
    content = create_sample_pdf(["Deep Learning Review: Transformers and Large Models."])
    response = client.post(
        "/api/documents/upload",
        files=[("files", ("transformer_review.pdf", io.BytesIO(content), "application/pdf"))],
    )
    assert response.status_code == 201
    data = response.json()
    assert data["total_received"] == 1
    assert data["successful_count"] == 1
    assert data["failed_count"] == 0

    doc_result = data["documents"][0]
    assert doc_result["status"] == DocumentStatus.READY.value
    assert doc_result["page_count"] == 1
    assert doc_result["chunk_count"] >= 1
    doc_id = doc_result["id"]

    # Verify listing includes it
    list_res = client.get("/api/documents")
    assert list_res.status_code == 200
    docs = list_res.json()
    assert any(d["id"] == doc_id for d in docs)

    # Verify details
    detail_res = client.get(f"/api/documents/{doc_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["id"] == doc_id
    assert len(detail["chunks"]) >= 1
    assert detail["chunks"][0]["page_number"] == 1

    # Verify deletion
    del_res = client.delete(f"/api/documents/{doc_id}")
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True

    # After deletion, 404
    get_after_del = client.get(f"/api/documents/{doc_id}")
    assert get_after_del.status_code == 404


def test_upload_multiple_pdfs(client, create_sample_pdf, create_scanned_pdf):
    valid_pdf = create_sample_pdf(["Valid document page 1", "Valid document page 2"])
    scanned_pdf = create_scanned_pdf(page_count=2)

    response = client.post(
        "/api/documents/upload",
        files=[
            ("files", ("valid_paper.pdf", io.BytesIO(valid_pdf), "application/pdf")),
            ("files", ("scanned_paper.pdf", io.BytesIO(scanned_pdf), "application/pdf")),
        ],
    )
    assert response.status_code == 201
    data = response.json()
    assert data["total_received"] == 2
    assert len(data["documents"]) == 2

    statuses = {d["filename"]: d["status"] for d in data["documents"]}
    assert statuses["valid_paper.pdf"] == DocumentStatus.READY.value
    assert statuses["scanned_paper.pdf"] == DocumentStatus.SCANNED_UNSUPPORTED.value


def test_upload_invalid_file_rejected(client):
    response = client.post(
        "/api/documents/upload",
        files=[("files", ("bad.txt", io.BytesIO(b"Just text"), "text/plain"))],
    )
    assert response.status_code == 201
    data = response.json()
    assert data["failed_count"] == 1
    assert data["documents"][0]["status"] == DocumentStatus.FAILED.value
    assert "Invalid file extension" in data["documents"][0]["message"]


def test_delete_nonexistent_document(client):
    response = client.delete("/api/documents/non_existent_id")
    assert response.status_code == 404
