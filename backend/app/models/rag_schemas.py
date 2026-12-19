from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field


# --- Chat Schemas ---
class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Question to answer using research papers")
    document_ids: Optional[List[str]] = Field(
        None, description="Optional list of document IDs to restrict search to. If omitted, searches all documents."
    )
    top_k: Optional[int] = Field(5, ge=1, le=20, description="Number of relevant passages to retrieve")


class SourceCitation(BaseModel):
    document_id: str
    filename: str
    page_number: int
    chunk_id: str
    excerpt: str
    similarity_score: Optional[float] = None


class ChatResponse(BaseModel):
    question: str
    answer: str
    citations: List[SourceCitation]
    model_used: str


# --- Summary Schemas ---
class SummaryContent(BaseModel):
    research_objective: str
    methodology: str
    main_findings: List[str]
    important_concepts: List[str]
    limitations: Optional[str] = None


class DocumentSummaryResponse(BaseModel):
    document_id: str
    filename: str
    summary: SummaryContent
    page_count: int
    chunk_count: int
    citations: List[SourceCitation] = []


# --- Compare Schemas ---
class CompareRequest(BaseModel):
    document_id_1: str = Field(..., description="First document ID to compare")
    document_id_2: str = Field(..., description="Second document ID to compare")


class ComparisonDimensions(BaseModel):
    objectives: str
    methodologies: str
    models_and_algorithms: str
    datasets: str
    results: str
    strengths: str
    limitations: str


class DocumentMetadataBrief(BaseModel):
    id: str
    filename: str
    page_count: int


class CompareResponse(BaseModel):
    document_1: DocumentMetadataBrief
    document_2: DocumentMetadataBrief
    comparison: ComparisonDimensions
    citations_doc_1: List[SourceCitation]
    citations_doc_2: List[SourceCitation]


# --- Quiz Schemas ---
class QuizRequest(BaseModel):
    document_ids: List[str] = Field(..., min_length=1, description="One or more document IDs to generate quiz from")
    num_questions: int = Field(5, ge=1, le=15, description="Number of MCQs to generate")
    difficulty: Literal["Easy", "Medium", "Hard"] = Field("Medium", description="Quiz difficulty level")


class QuizQuestionItem(BaseModel):
    question: str
    options: List[str] = Field(..., min_length=4, max_length=4)
    correct_answer: str
    explanation: str
    document_id: str
    source_document: str
    page_number: int


class QuizResponse(BaseModel):
    questions: List[QuizQuestionItem]
    total_questions: int
    difficulty: str
    source_document_ids: List[str]


# --- Status Schemas ---
class LLMStatusResponse(BaseModel):
    status: str
    ollama_url: str
    configured_model: str
    model_available: bool
    available_models: List[str]
    error: Optional[str] = None


class RAGStatusResponse(BaseModel):
    status: str
    total_chunks_indexed: int
    total_documents_indexed: int
    embedding_model: str
    embedding_dimension: int
    index_persisted: bool
    index_file_path: str
    indexed_document_ids: List[str]
