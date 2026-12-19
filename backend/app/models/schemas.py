from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field
from app.models.document import DocumentStatus


class ChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    chunk_index: int
    page_number: int
    text: str
    character_count: int
    created_at: datetime


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    original_filename: str
    file_size_bytes: int
    page_count: int
    total_characters: int
    chunk_count: int
    status: DocumentStatus
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DocumentDetailResponse(DocumentResponse):
    chunks: List[ChunkResponse] = []


class UploadItemResult(BaseModel):
    id: Optional[str] = None
    filename: str
    status: DocumentStatus
    message: str
    page_count: Optional[int] = None
    chunk_count: Optional[int] = None
    total_characters: Optional[int] = None


class UploadResponse(BaseModel):
    total_received: int
    successful_count: int
    failed_count: int
    documents: List[UploadItemResult]


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    database: str
    timestamp: datetime
