export type DocumentStatus =
  | 'pending'
  | 'processing'
  | 'ready'
  | 'failed'
  | 'scanned_or_unsupported'
  | 'empty_document';

export interface DocumentChunk {
  id: string;
  document_id: string;
  chunk_index: number;
  page_number: number;
  text: string;
  character_count: number;
  created_at: string;
}

export interface Document {
  id: string;
  filename: string;
  original_filename: string;
  file_size_bytes: number;
  page_count: number;
  total_characters: number;
  chunk_count: number;
  status: DocumentStatus;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentDetail extends Document {
  chunks: DocumentChunk[];
}

export interface UploadItemResult {
  id: string | null;
  filename: string;
  status: DocumentStatus;
  message: string;
  page_count?: number | null;
  chunk_count?: number | null;
  total_characters?: number | null;
}

export interface UploadResponse {
  total_received: number;
  successful_count: number;
  failed_count: number;
  documents: UploadItemResult[];
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  database: string;
  timestamp: string;
}

// --- Phase 2 AI & RAG Interfaces ---

export interface SourceCitation {
  document_id: string;
  filename: string;
  page_number: number;
  chunk_id: string;
  excerpt: string;
  similarity_score?: number | null;
}

export interface ChatRequest {
  question: string;
  document_ids?: string[] | null;
  top_k?: number;
}

export interface ChatResponse {
  question: string;
  answer: string;
  citations: SourceCitation[];
  model_used: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: SourceCitation[];
  model?: string;
  timestamp: Date;
}

export interface SummaryContent {
  research_objective: string;
  methodology: string;
  main_findings: string[];
  important_concepts: string[];
  limitations?: string | null;
}

export interface DocumentSummaryResponse {
  document_id: string;
  filename: string;
  summary: SummaryContent;
  page_count: number;
  chunk_count: number;
  citations: SourceCitation[];
}

export interface CompareRequest {
  document_id_1: string;
  document_id_2: string;
}

export interface ComparisonDimensions {
  objectives: string;
  methodologies: string;
  models_and_algorithms: string;
  datasets: string;
  results: string;
  strengths: string;
  limitations: string;
}

export interface CompareResponse {
  document_1: {
    id: string;
    filename: string;
    page_count: number;
  };
  document_2: {
    id: string;
    filename: string;
    page_count: number;
  };
  comparison: ComparisonDimensions;
  citations_doc_1: SourceCitation[];
  citations_doc_2: SourceCitation[];
}

export interface QuizRequest {
  document_ids: string[];
  num_questions: number;
  difficulty: 'Easy' | 'Medium' | 'Hard';
}

export interface QuizQuestionItem {
  question: string;
  options: string[];
  correct_answer: string;
  explanation: string;
  document_id: string;
  source_document: string;
  page_number: number;
}

export interface QuizResponse {
  questions: QuizQuestionItem[];
  total_questions: number;
  difficulty: string;
  source_document_ids: string[];
}

export interface LLMStatusResponse {
  status: string;
  ollama_url: string;
  configured_model: string;
  model_available: boolean;
  available_models: string[];
  error?: string | null;
}

export interface RAGStatusResponse {
  status: string;
  total_chunks_indexed: number;
  total_documents_indexed: number;
  embedding_model: string;
  embedding_dimension: number;
  index_persisted: boolean;
  index_file_path: string;
  indexed_document_ids: string[];
}
