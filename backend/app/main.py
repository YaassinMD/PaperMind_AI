from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logging import logger
from app.database.session import init_db
from app.api.health import router as health_router
from app.api.documents import router as documents_router
from app.api.chat import router as chat_router
from app.api.ai import router as ai_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    logger.info("Initializing PaperMind AI backend services...")
    settings.ensure_directories()
    init_db()

    # Load and verify vector store state
    from app.services.vector_store import vector_store
    vector_store.load_index()

    logger.info(f"PaperMind AI backend running on {settings.HOST}:{settings.PORT}")
    yield
    logger.info("Shutting down PaperMind AI backend...")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=settings.DESCRIPTION,
    lifespan=lifespan,
)

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(health_router)
app.include_router(documents_router)
app.include_router(chat_router)
app.include_router(ai_router)


@app.get("/")
def root():
    return {
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs": "/docs",
        "health": "/api/health",
        "documents": "/api/documents",
        "chat": "/api/chat",
        "compare": "/api/compare",
        "quiz": "/api/quiz",
        "llm_status": "/api/llm/status",
        "rag_status": "/api/rag/status",
    }
