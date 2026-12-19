import axios from 'axios';
import {
  Document,
  DocumentDetail,
  HealthResponse,
  UploadResponse,
  ChatRequest,
  ChatResponse,
  DocumentSummaryResponse,
  CompareRequest,
  CompareResponse,
  QuizRequest,
  QuizResponse,
  LLMStatusResponse,
  RAGStatusResponse,
} from '../types';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000, // 2 minutes for deep LLM operations
  headers: {
    'Accept': 'application/json',
  },
});

export const api = {
  // System health & diagnostics
  getHealth: async (): Promise<HealthResponse> => {
    const response = await apiClient.get<HealthResponse>('/api/health');
    return response.data;
  },

  getLLMStatus: async (): Promise<LLMStatusResponse> => {
    const response = await apiClient.get<LLMStatusResponse>('/api/llm/status');
    return response.data;
  },

  getRAGStatus: async (): Promise<RAGStatusResponse> => {
    const response = await apiClient.get<RAGStatusResponse>('/api/rag/status');
    return response.data;
  },

  // Document Library
  getDocuments: async (): Promise<Document[]> => {
    const response = await apiClient.get<Document[]>('/api/documents');
    return response.data;
  },

  getDocument: async (documentId: string): Promise<DocumentDetail> => {
    const response = await apiClient.get<DocumentDetail>(`/api/documents/${documentId}`);
    return response.data;
  },

  uploadDocuments: async (files: File[]): Promise<UploadResponse> => {
    const formData = new FormData();
    files.forEach((file) => {
      formData.append('files', file);
    });

    const response = await apiClient.post<UploadResponse>('/api/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  deleteDocument: async (documentId: string): Promise<{ success: boolean; message: string }> => {
    const response = await apiClient.delete<{ success: boolean; message: string }>(
      `/api/documents/${documentId}`
    );
    return response.data;
  },

  // AI & RAG Engine Operations
  chat: async (request: ChatRequest): Promise<ChatResponse> => {
    const response = await apiClient.post<ChatResponse>('/api/chat', request);
    return response.data;
  },

  getDocumentSummary: async (documentId: string): Promise<DocumentSummaryResponse> => {
    const response = await apiClient.post<DocumentSummaryResponse>(
      `/api/documents/${documentId}/summary`
    );
    return response.data;
  },

  compareDocuments: async (request: CompareRequest): Promise<CompareResponse> => {
    const response = await apiClient.post<CompareResponse>('/api/compare', request);
    return response.data;
  },

  generateQuiz: async (request: QuizRequest): Promise<QuizResponse> => {
    const response = await apiClient.post<QuizResponse>('/api/quiz', request);
    return response.data;
  },
};
