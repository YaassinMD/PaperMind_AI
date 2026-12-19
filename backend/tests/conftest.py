import os
import sys
import io
import pymupdf as fitz
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add backend directory to sys.path so 'app' can be imported anywhere
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

TEST_DB_PATH = BACKEND_ROOT / "tests" / "test_papermind.db"
TEST_UPLOAD_DIR = BACKEND_ROOT / "tests" / "test_uploads"
TEST_INDEX_DIR = BACKEND_ROOT / "tests" / "test_indexes"

# Setup test environment variables before importing app
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["UPLOAD_DIR"] = str(TEST_UPLOAD_DIR)
os.environ["INDEX_DIR"] = str(TEST_INDEX_DIR)
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from app.database.session import Base, get_db
from app.main import app
from app.core.config import settings
from app.services.vector_store import vector_store

# Test database engine bound to file
test_engine = create_engine(
    f"sqlite:///{TEST_DB_PATH}",
    connect_args={"check_same_thread": False},
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    TEST_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    TEST_INDEX_DIR.mkdir(parents=True, exist_ok=True)
    yield
    # Cleanup test db and uploaded files
    if TEST_DB_PATH.exists():
        try:
            TEST_DB_PATH.unlink()
        except OSError:
            pass
    if TEST_UPLOAD_DIR.exists():
        for f in TEST_UPLOAD_DIR.glob("*"):
            try:
                f.unlink()
            except OSError:
                pass
    if TEST_INDEX_DIR.exists():
        for f in TEST_INDEX_DIR.glob("*"):
            try:
                f.unlink()
            except OSError:
                pass


@pytest.fixture(autouse=True)
def init_test_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    vector_store._init_empty_index()
    if settings.faiss_index_path.exists():
        try:
            settings.faiss_index_path.unlink()
        except OSError:
            pass
    if settings.faiss_metadata_path.exists():
        try:
            settings.faiss_metadata_path.unlink()
        except OSError:
            pass
    yield
    Base.metadata.drop_all(bind=test_engine)
    vector_store._init_empty_index()


@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def create_sample_pdf():
    """Helper to create a realistic sample PDF in memory using PyMuPDF."""
    def _create(pages_text: list[str]) -> bytes:
        doc = fitz.open()
        for text in pages_text:
            page = doc.new_page(width=595, height=842)
            # Insert text at top-left
            rect = fitz.Rect(50, 50, 545, 792)
            page.insert_textbox(rect, text, fontsize=11)
        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes

    return _create


@pytest.fixture
def create_scanned_pdf():
    """Helper to create an empty/scanned-like PDF (pages with no extractable text)."""
    def _create(page_count: int = 2) -> bytes:
        doc = fitz.open()
        for _ in range(page_count):
            # Create a blank page (like a raw scanned image without OCR text)
            doc.new_page(width=595, height=842)
        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes

    return _create
