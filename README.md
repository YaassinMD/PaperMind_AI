# PaperMind AI — Intelligent Multi-Document Research Assistant

> **Phase 1, 2 & 3 Complete: Document Ingestion, Persistent Vector Store (FAISS), Grounded AI Engine (Ollama RAG) & SaaS Research Frontend**  
> PaperMind AI enables researchers to upload multi-page academic papers, extract clean text preserving original page citations, index chunks in a persistent FAISS vector store, and perform grounded cross-document QA, hierarchical summarization, comparative analysis, and interactive quiz generation through a modern React SaaS interface.

---

## Problem Statement & Project Objectives

### The Problem
Researchers, graduate students, and engineers frequently read dozens of multi-page academic papers across complex domains. Traditional LLM interfaces suffer from critical limitations:
1. **Hallucinated Citations**: Standard chatbots invent page numbers and quote non-existent passages.
2. **Context Window Saturation**: Uploading several 30-page papers overwhelms consumer hardware and causes attention degradation.
3. **Privacy Concerns & API Costs**: Commercial cloud AI providers charge per-token fees and log proprietary unpublished drafts.
4. **Lack of Comparative Synthesis**: Cross-paper comparison (e.g. contrasting models or datasets) requires tedious manual cross-referencing.

### Project Objectives
- **Local & Private Execution**: Run 100% locally on standard consumer GPUs (e.g. NVIDIA RTX 3050, 6 GB VRAM) using Ollama (`qwen2.5:3b`) with zero cloud dependencies.
- **Verifiable Grounded Citations**: Preserve original 1-based PDF page numbers at every processing stage. Every chat answer and comparison references the exact source file, page, and excerpt.
- **Hierarchical Processing**: Avoid context window blowouts through sliding-window chunking (~1,000 chars, 150 overlap) and batch-synthesized summaries.
- **Research Productivity Tools**: Provide dedicated interfaces for cross-paper QA, multi-dimension side-by-side comparison, 5-part structured literature reviews, and interactive quiz self-assessments.

---

## Architecture & Tech Stack

### AI & Vector Store
- **Embedding Model**: `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions, L2-normalized)
- **Vector Search Engine**: FAISS CPU (`IndexFlatIP` for exact cosine similarity)
- **Local LLM Runtime**: Ollama HTTP API (`POST /api/chat`)
- **Default LLM Model**: `qwen2.5:3b`

### Backend
- **Framework**: Python 3.11+, FastAPI
- **PDF Extraction**: PyMuPDF (`pymupdf`)
- **Metadata Database**: SQLite with SQLAlchemy ORM
- **HTTP Client**: HTTPX
- **Validation**: Pydantic v2
- **Testing**: pytest, HTTPX TestClient

### Frontend
- **Framework**: React 18 with TypeScript
- **Build Tool**: Vite
- **Styling**: Tailwind CSS
- **HTTP Client**: Axios
- **Routing**: React Router DOM v6
- **Icons**: Lucide React

---

## Directory Structure

```text
PaperMind-AI/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── health.py        # GET /api/health
│   │   │   ├── documents.py     # Upload, list, detail, delete, and POST /api/documents/{id}/summary
│   │   │   ├── chat.py          # POST /api/chat (Cross-document grounded QA)
│   │   │   └── ai.py            # POST /api/compare, POST /api/quiz, GET /api/llm/status, GET /api/rag/status
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py        # Environment settings (Ollama, FAISS paths, limits)
│   │   │   └── logging.py       # Structured logging configuration
│   │   ├── database/
│   │   │   ├── __init__.py
│   │   │   └── session.py       # SQLite connection and session lifecycle
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── document.py      # SQLAlchemy models (Document, DocumentChunk)
│   │   │   ├── schemas.py       # Pydantic document schemas
│   │   │   └── rag_schemas.py   # Pydantic schemas for Chat, Summary, Compare, Quiz, Status
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── pdf_service.py       # Magic bytes, PyMuPDF extraction, chunking
│   │   │   ├── document_service.py  # File storage, DB transactions, FAISS sync
│   │   │   ├── embedding_service.py # Singleton sentence-transformers encoder
│   │   │   ├── vector_store.py      # Persistent FAISS IndexFlatIP & metadata mapping
│   │   │   ├── ollama_service.py    # Local Ollama HTTP API client
│   │   │   └── rag_service.py       # Grounded QA, batch summarization, comparison, quizzes
│   │   ├── __init__.py
│   │   └── main.py              # FastAPI application, CORS, and lifespan events
│   ├── data/
│   │   ├── uploads/             # Persisted PDF research documents
│   │   └── indexes/             # faiss_index.bin and chunks_metadata.json
│   ├── tests/
│   │   ├── conftest.py          # Fixtures, test DB, test index directories
│   │   ├── test_api.py          # Upload, detail, list, and delete integration tests
│   │   ├── test_pdf_service.py  # Unit tests for extraction, validation, and chunking
│   │   ├── test_vector_store.py # Embedding, FAISS persistence, filtering, and rebuild tests
│   │   └── test_rag_pipeline.py # Grounded chat, summary, comparison, quiz, status tests
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── .env.example
│   └── .env
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── Navbar.tsx       # Navigation and live backend status indicator
│   │   │   ├── StatusBadge.tsx  # Document processing state badges
│   │   │   ├── FileUpload.tsx   # Multi-file drag-and-drop uploader with validation
│   │   │   └── DocumentList.tsx # Documents table with actions and metadata
│   │   ├── pages/
│   │   │   ├── DashboardPage.tsx     # Metrics, upload zone, and document table
│   │   │   └── DocumentDetailPage.tsx # Chunk viewer, page citation filters, search
│   │   ├── services/
│   │   │   └── api.ts           # Axios client configured for FastAPI endpoints
│   │   ├── types/
│   │   │   └── index.ts         # TypeScript interfaces for API contracts
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   ├── index.css
│   │   └── vite-env.d.ts
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   └── index.html
├── README.md
└── .gitignore
```

---

## AI & RAG Engine Features (Phase 2)

1. **Persistent Vector Store (FAISS CPU)**:
   - Encodes text chunks with `sentence-transformers/all-MiniLM-L6-v2` (384-d).
   - Normalizes vectors to unit length and uses FAISS `IndexFlatIP` for cosine similarity search.
   - Automatically saves index (`faiss_index.bin`) and metadata mapping (`chunks_metadata.json`) to `backend/data/indexes/`.
   - Supports both multi-document search and document-filtered retrieval (`document_ids`).
   - Automatically synchronizes with SQLite: rebuilds cleanly after document deletions.
   - Gracefully handles empty and corrupted indexes without crashing.

2. **Local Ollama LLM Integration**:
   - Zero paid APIs or cloud dependencies.
   - Communicates directly with the Ollama HTTP API (`POST /api/chat`).
   - Configurable model (default: `qwen2.5:3b`) and request timeouts.
   - Diagnostic connectivity (`check_connection`) and model presence checks (`check_model_available`).
   - Returns structured HTTP 503 errors with actionable commands if Ollama is offline or the model is missing.

3. **Core RAG Pipeline**:
   - Question → Embedding → FAISS vector search → Context assembly → Ollama → Answer + Citations.
   - Retrieves top $k$ relevant passages (default $k=5$).
   - Injects document evidence with explicit `[Source i | Document: '{filename}', Page {page_number}]` labels.
   - Strict system prompts enforce that the LLM answers exclusively using supplied evidence and explicitly acknowledges missing information.
   - Citations are sourced directly from backend chunk metadata, never hallucinated by the LLM.

4. **Document Summarization (`POST /api/documents/{id}/summary`)**:
   - Hierarchical chunk batching avoids context window overflow on long papers.
   - Produces a structured JSON summary with:
     - Research objective
     - Methodology
     - Main findings
     - Important concepts
     - Documented limitations

5. **Paper Comparison (`POST /api/compare`)**:
   - Accepts two document IDs.
   - Retrieves relevant passages across both documents.
   - Analyzes 7 dimensions: Objectives, Methodologies, Models & Algorithms, Datasets, Results, Strengths, and Limitations.
   - Explicitly notes when information is unavailable in either paper and returns source citations for both.

6. **MCQ Generation (`POST /api/quiz`)**:
   - Generates Multiple-Choice Questions of selected difficulty (`Easy`, `Medium`, `Hard`).
   - Returns 4 options per question, correct answer, explanation, source document, and original page number.
   - Robust JSON extraction with automatic retries on malformed outputs.

7. **System & Diagnostic Endpoints**:
   - `GET /api/llm/status`: Checks Ollama daemon connectivity and installed models.
   - `GET /api/rag/status`: Reports total indexed chunks, indexed documents, and embedding configuration.

---

## API Endpoints Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Service and SQLite database connectivity status |
| `POST` | `/api/documents/upload` | Multipart upload for one or multiple PDF documents |
| `GET` | `/api/documents` | List all uploaded documents with metadata and statuses |
| `GET` | `/api/documents/{id}` | Retrieve document details along with extracted chunks |
| `DELETE` | `/api/documents/{id}` | Delete document, chunks, file, and rebuild vector index |
| `POST` | `/api/chat` | Cross-document grounded question answering with citations |
| `POST` | `/api/documents/{id}/summary` | Generate structured 5-part research summary |
| `POST` | `/api/compare` | Compare two research papers across 7 dimensions |
| `POST` | `/api/quiz` | Generate grounded multiple choice questions from documents |
| `GET` | `/api/llm/status` | Ollama connectivity and model availability status |
| `GET` | `/api/rag/status` | FAISS index stats, indexed document IDs, and embedding info |

---

## Local Setup & Startup Instructions

### 1. Ollama Setup (Local LLM)

1. Install Ollama from [ollama.com](https://ollama.com).
2. Start the Ollama service:
   ```bash
   ollama serve
   ```
3. Pull the default `qwen2.5:3b` model:
   ```bash
   ollama pull qwen2.5:3b
   ```

### 2. Backend Setup

```bash
cd backend

# Create and activate virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run full backend test suite (unit tests use mocked LLM responses)
python -m pytest tests -v

# Start FastAPI backend server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API Base URL: `http://localhost:8000`
- Interactive Swagger Docs: `http://localhost:8000/docs`

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Build verification
npm run build

# Start Vite development server
npm run dev
```

- Web Interface: `http://localhost:5173`

---

## Verification & Test Results

The backend test suite contains **28 comprehensive automated tests** across 4 test modules:

```bash
python -m pytest backend/tests -v
```

### Test Suite Execution Output:
- `backend/tests/test_api.py` (5 tests):
  - `test_health_endpoint`: PASSED
  - `test_upload_single_valid_pdf`: PASSED
  - `test_upload_multiple_pdfs`: PASSED
  - `test_upload_invalid_file_rejected`: PASSED
  - `test_delete_nonexistent_document`: PASSED
- `backend/tests/test_pdf_service.py` (10 tests):
  - `test_sanitize_filename`: PASSED
  - `test_validate_pdf_file_valid`: PASSED
  - `test_validate_pdf_file_invalid_extension`: PASSED
  - `test_validate_pdf_file_empty_bytes`: PASSED
  - `test_validate_pdf_file_invalid_magic_bytes`: PASSED
  - `test_validate_pdf_file_exceeds_size`: PASSED
  - `test_chunk_page_text_short`: PASSED
  - `test_chunk_page_text_sliding_window`: PASSED
  - `test_extract_and_chunk_pdf_multipage`: PASSED
  - `test_extract_and_chunk_scanned_pdf`: PASSED
- `backend/tests/test_vector_store.py` (6 tests):
  - `test_embedding_generation`: PASSED
  - `test_index_persistence_and_loading`: PASSED
  - `test_retrieval_relevance`: PASSED
  - `test_document_filtering`: PASSED
  - `test_deletion_and_rebuilding`: PASSED
  - `test_empty_and_corrupted_index_handling`: PASSED
- `backend/tests/test_rag_pipeline.py` (7 tests):
  - `test_status_endpoints`: PASSED
  - `test_chat_grounded_citations`: PASSED
  - `test_chat_missing_ollama_error`: PASSED
  - `test_document_summary_mocked_llm`: PASSED
  - `test_paper_comparison_mocked_llm`: PASSED
  - `test_paper_comparison_same_document_rejected`: PASSED
  - `test_quiz_generation_and_retry`: PASSED

**Result**: 28 passed in ~20s, 0 failures. Unit tests run completely offline and do not require a live Ollama daemon.

---

## 1-Click Startup Scripts (Windows)

For streamlined local evaluation, Windows PowerShell startup scripts are provided in the project root:

| Script | Purpose |
|---|---|
| `start_papermind.ps1` | **Master orchestrator**: checks Python, Node.js, and Ollama connectivity; launches backend and frontend in separate consoles |
| `start_backend.ps1` | Activates virtual environment and starts FastAPI with Uvicorn at `http://127.0.0.1:8000` |
| `start_frontend.ps1` | Checks dependencies and starts Vite development server at `http://localhost:5173` |

To launch PaperMind AI with a single command:
```powershell
.\start_papermind.ps1
```

---

## Known Limitations

1. **Scanned & Flattened PDFs**: Phase 1 & 2 prioritize text-native PDFs. Image-only or scanned papers without embedded OCR text layers are flagged as `scanned_or_unsupported` rather than hallucinating empty extractions.
2. **Context Limits on Ultra-Long Textbooks**: While batching accommodates multi-page papers (10–50 pages), processing 500-page textbooks in a single prompt requires extended batching cycles.
3. **Local GPU Availability**: If Ollama is offline or model `qwen2.5:3b` is not installed, AI features gracefully return clear HTTP 503 notifications while document browsing and FAISS vector indexing remain fully operational.

---

## Future Improvements

1. **Integrated Tesseract / PaddleOCR**: Ingest scanned archival documents and handwritten research notes seamlessly.
2. **Hybrid BM25 + Dense Retrieval**: Reciprocal Rank Fusion (RRF) combining keyword BM25 with FAISS dense vector retrieval for rare mathematical formulas and author names.
3. **BibTeX & Zotero Export**: One-click citation export into BibTeX format with automatic DOI lookup.
4. **Interactive Graph Visualizer**: Citation network graph visualizing relationships and cross-references across papers in your knowledge base.

