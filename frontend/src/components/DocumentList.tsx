import React from 'react';
import { Link } from 'react-router-dom';
import { FileText, Trash2, ArrowRight, Layers, FileCode } from 'lucide-react';
import { Document } from '../types';
import { StatusBadge } from './StatusBadge';

interface DocumentListProps {
  documents: Document[];
  loading: boolean;
  onDelete: (id: string, name: string) => void;
}

export const DocumentList: React.FC<DocumentListProps> = ({
  documents,
  loading,
  onDelete,
}) => {
  const formatBytes = (bytes: number): string => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
  };

  const formatDate = (isoString: string): string => {
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString(undefined, {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return isoString;
    }
  };

  if (loading) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200/80 p-12 text-center">
        <div className="animate-spin w-8 h-8 border-2 border-brand-500 border-t-transparent rounded-full mx-auto mb-3"></div>
        <p className="text-sm text-slate-500 font-medium">Loading indexed documents...</p>
      </div>
    );
  }

  if (documents.length === 0) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200/80 p-12 text-center">
        <div className="w-12 h-12 bg-slate-100 rounded-2xl flex items-center justify-center text-slate-400 mx-auto mb-3">
          <FileText className="w-6 h-6" />
        </div>
        <h3 className="text-base font-semibold text-slate-900">No documents in knowledge base</h3>
        <p className="text-sm text-slate-500 mt-1 max-w-sm mx-auto">
          Upload PDF research papers using the uploader above to begin extracting and chunking.
        </p>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
      <div className="p-5 border-b border-slate-100 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Research Documents</h2>
          <p className="text-xs text-slate-500">
            {documents.length} document{documents.length === 1 ? '' : 's'} registered in knowledge base
          </p>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-sm">
          <thead>
            <tr className="bg-slate-50/80 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
              <th className="py-3.5 px-4">Document</th>
              <th className="py-3.5 px-4">Status</th>
              <th className="py-3.5 px-4 text-center">Pages</th>
              <th className="py-3.5 px-4 text-center">Chunks</th>
              <th className="py-3.5 px-4">Size</th>
              <th className="py-3.5 px-4">Uploaded</th>
              <th className="py-3.5 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {documents.map((doc) => (
              <tr key={doc.id} className="hover:bg-slate-50/60 transition-colors">
                <td className="py-3.5 px-4">
                  <div className="flex items-start space-x-3">
                    <div className="w-9 h-9 rounded-lg bg-brand-50 text-brand-600 flex items-center justify-center flex-shrink-0 mt-0.5">
                      <FileCode className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <Link
                        to={`/documents/${doc.id}`}
                        className="font-semibold text-slate-900 hover:text-brand-600 transition-colors block truncate max-w-xs md:max-w-md"
                        title={doc.original_filename}
                      >
                        {doc.original_filename}
                      </Link>
                      <span className="text-xs text-slate-400 font-mono">
                        {doc.id}
                      </span>
                    </div>
                  </div>
                </td>
                <td className="py-3.5 px-4 whitespace-nowrap">
                  <StatusBadge status={doc.status} errorMessage={doc.error_message} />
                </td>
                <td className="py-3.5 px-4 text-center font-medium text-slate-700">
                  {doc.page_count}
                </td>
                <td className="py-3.5 px-4 text-center">
                  <span className="inline-flex items-center gap-1 font-medium text-slate-700">
                    <Layers className="w-3.5 h-3.5 text-slate-400" />
                    {doc.chunk_count}
                  </span>
                </td>
                <td className="py-3.5 px-4 text-slate-500 whitespace-nowrap">
                  {formatBytes(doc.file_size_bytes)}
                </td>
                <td className="py-3.5 px-4 text-slate-500 whitespace-nowrap text-xs">
                  {formatDate(doc.created_at)}
                </td>
                <td className="py-3.5 px-4 text-right whitespace-nowrap space-x-2">
                  <Link
                    to={`/documents/${doc.id}`}
                    className="inline-flex items-center space-x-1 px-3 py-1.5 text-xs font-semibold text-brand-700 bg-brand-50 hover:bg-brand-100 rounded-lg transition-colors"
                  >
                    <span>View Chunks</span>
                    <ArrowRight className="w-3 h-3" />
                  </Link>
                  <button
                    onClick={() => onDelete(doc.id, doc.original_filename)}
                    className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors"
                    title="Delete document"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
