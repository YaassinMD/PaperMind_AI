import React, { useState, useRef } from 'react';
import { Upload, FileUp, X, CheckCircle2, AlertCircle, FileText, Loader2 } from 'lucide-react';
import { api } from '../services/api';
import { UploadResponse } from '../types';

interface FileUploadProps {
  onUploadSuccess: () => void;
}

export const FileUpload: React.FC<FileUploadProps> = ({ onUploadSuccess }) => {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const [uploading, setUploading] = useState<boolean>(false);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const MAX_FILE_SIZE_MB = 25;
  const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024;

  const handleFiles = (incoming: FileList | null) => {
    if (!incoming) return;
    setErrorMessage(null);
    setUploadResult(null);

    const validPdfs: File[] = [];
    const oversizedFiles: string[] = [];
    const nonPdfs: string[] = [];

    Array.from(incoming).forEach((file) => {
      if (!file.name.toLowerCase().endsWith('.pdf')) {
        nonPdfs.push(file.name);
        return;
      }
      if (file.size > MAX_FILE_SIZE_BYTES) {
        oversizedFiles.push(file.name);
        return;
      }
      validPdfs.push(file);
    });

    if (nonPdfs.length > 0) {
      setErrorMessage(`Ignored non-PDF file(s): ${nonPdfs.join(', ')}. Only PDF documents are allowed.`);
    } else if (oversizedFiles.length > 0) {
      setErrorMessage(`Ignored file(s) exceeding ${MAX_FILE_SIZE_MB} MB limit: ${oversizedFiles.join(', ')}.`);
    }

    // Merge with selected files avoiding duplicate names
    setSelectedFiles((prev) => {
      const existingNames = new Set(prev.map((f) => f.name));
      const newlyAdded = validPdfs.filter((f) => !existingNames.has(f.name));
      return [...prev, ...newlyAdded];
    });
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    handleFiles(e.dataTransfer.files);
  };

  const removeFile = (index: number) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleUploadSubmit = async () => {
    if (selectedFiles.length === 0) return;

    setUploading(true);
    setErrorMessage(null);
    setUploadResult(null);

    try {
      const result = await api.uploadDocuments(selectedFiles);
      setUploadResult(result);
      setSelectedFiles([]);
      onUploadSuccess();
    } catch (err: any) {
      const detail = err.response?.data?.detail || err.message || 'Upload failed.';
      setErrorMessage(typeof detail === 'string' ? detail : JSON.stringify(detail));
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm">
      <div className="mb-4">
        <h2 className="text-lg font-bold text-slate-900">Upload Research Documents</h2>
        <p className="text-sm text-slate-500">
          Upload PDF papers to extract page citations, generate text chunks, and prepare for indexing. Up to 25 MB per PDF.
        </p>
      </div>

      {/* Drag & Drop Area */}
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all ${
          isDragging
            ? 'border-brand-500 bg-brand-50/50 scale-[1.005]'
            : 'border-slate-300 hover:border-brand-400 hover:bg-slate-50/50'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          multiple
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <div className="flex flex-col items-center justify-center space-y-3">
          <div className="w-12 h-12 rounded-full bg-brand-50 flex items-center justify-center text-brand-600">
            <Upload className="w-6 h-6" />
          </div>
          <div>
            <span className="font-semibold text-brand-600 hover:underline">Click to browse</span> or drag and drop PDFs here
          </div>
          <span className="text-xs text-slate-400">
            PDFs only &bull; Max 25 MB per document &bull; Multiple files supported
          </span>
        </div>
      </div>

      {/* Error alert */}
      {errorMessage && (
        <div className="mt-4 p-3 bg-rose-50 border border-rose-200 rounded-xl flex items-start space-x-2.5 text-rose-700 text-sm">
          <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0 text-rose-500" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Upload summary banner after successful upload */}
      {uploadResult && (
        <div className="mt-4 p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 text-sm font-semibold text-slate-800">
              <CheckCircle2 className="w-4 h-4 text-emerald-500" />
              <span>
                Processed {uploadResult.total_received} file(s): {uploadResult.successful_count} indexed, {uploadResult.failed_count} failed
              </span>
            </div>
            <button
              onClick={() => setUploadResult(null)}
              className="text-xs text-slate-400 hover:text-slate-600"
            >
              Dismiss
            </button>
          </div>
          <div className="space-y-1.5 text-xs text-slate-600">
            {uploadResult.documents.map((doc, idx) => (
              <div key={idx} className="flex items-center justify-between py-1 border-t border-slate-200/60">
                <span className="font-medium truncate max-w-xs">{doc.filename}</span>
                <span
                  className={
                    doc.status === 'ready'
                      ? 'text-emerald-600 font-semibold'
                      : doc.status === 'scanned_or_unsupported'
                      ? 'text-amber-600 font-medium'
                      : 'text-rose-600'
                  }
                >
                  {doc.message}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Selected file staging list */}
      {selectedFiles.length > 0 && (
        <div className="mt-5 space-y-3">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
            <span>Ready for processing ({selectedFiles.length})</span>
            <button
              onClick={() => setSelectedFiles([])}
              className="text-slate-400 hover:text-rose-600 transition-colors"
            >
              Clear All
            </button>
          </div>

          <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
            {selectedFiles.map((file, idx) => (
              <div
                key={idx}
                className="flex items-center justify-between p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-sm"
              >
                <div className="flex items-center space-x-2.5 truncate">
                  <FileText className="w-4 h-4 text-slate-400 flex-shrink-0" />
                  <span className="font-medium text-slate-700 truncate">{file.name}</span>
                  <span className="text-xs text-slate-400 flex-shrink-0">
                    ({(file.size / (1024 * 1024)).toFixed(2)} MB)
                  </span>
                </div>
                <button
                  onClick={() => removeFile(idx)}
                  className="p-1 text-slate-400 hover:text-rose-600 rounded transition-colors"
                  title="Remove from queue"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>

          <button
            onClick={handleUploadSubmit}
            disabled={uploading}
            className="w-full mt-3 py-2.5 px-4 bg-brand-600 hover:bg-brand-700 text-white font-medium rounded-xl shadow-sm shadow-brand-500/20 transition-all flex items-center justify-center space-x-2 disabled:opacity-50"
          >
            {uploading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Extracting & Chunking Text...</span>
              </>
            ) : (
              <>
                <FileUp className="w-4 h-4" />
                <span>Upload and Process {selectedFiles.length} Document(s)</span>
              </>
            )}
          </button>
        </div>
      )}
    </div>
  );
};
