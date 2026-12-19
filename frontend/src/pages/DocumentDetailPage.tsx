import React, { useEffect, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  Copy,
  Check,
  Search,
  AlertTriangle,
  Trash2,
  BookOpen,
  MessageSquare,
} from 'lucide-react';
import { api } from '../services/api';
import { DocumentDetail } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmModal } from '../components/ConfirmModal';

export const DocumentDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [selectedPageFilter, setSelectedPageFilter] = useState<number | 'all'>('all');
  const [copiedChunkId, setCopiedChunkId] = useState<string | null>(null);
  const [showDeleteModal, setShowDeleteModal] = useState(false);

  useEffect(() => {
    if (!id) return;
    const fetchDoc = async () => {
      try {
        const data = await api.getDocument(id);
        setDoc(data);
      } catch (err) {
        setDoc(null);
      } finally {
        setLoading(false);
      }
    };
    fetchDoc();
  }, [id]);

  const copyToClipboard = (text: string, chunkId: string) => {
    navigator.clipboard.writeText(text);
    setCopiedChunkId(chunkId);
    setTimeout(() => setCopiedChunkId(null), 2000);
  };

  const handleConfirmDelete = async () => {
    if (!doc) return;
    try {
      await api.deleteDocument(doc.id);
      navigate('/documents');
    } catch (err: any) {
      alert(`Deletion failed: ${err.message}`);
    } finally {
      setShowDeleteModal(false);
    }
  };

  if (loading) {
    return (
      <div className="p-16 text-center">
        <div className="animate-spin w-8 h-8 border-2 border-brand-500 border-t-transparent rounded-full mx-auto mb-3"></div>
        <p className="text-sm text-slate-500 font-medium">Loading document and chunk citations...</p>
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center max-w-lg mx-auto space-y-4">
        <h2 className="text-lg font-bold text-slate-900">Document not found</h2>
        <p className="text-sm text-slate-500">
          The requested research paper does not exist or has been deleted.
        </p>
        <Link
          to="/documents"
          className="inline-flex items-center space-x-2 px-4 py-2 bg-brand-600 text-white rounded-xl text-xs font-semibold"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Documents</span>
        </Link>
      </div>
    );
  }

  // Filter chunks based on search query and page filter
  const filteredChunks = (doc.chunks || []).filter((chunk) => {
    const matchesSearch =
      chunk.text.toLowerCase().includes(searchTerm.toLowerCase()) ||
      chunk.id.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesPage =
      selectedPageFilter === 'all' || chunk.page_number === selectedPageFilter;
    return matchesSearch && matchesPage;
  });

  const uniquePages = Array.from(
    new Set((doc.chunks || []).map((c) => c.page_number))
  ).sort((a, b) => a - b);

  return (
    <div className="space-y-6">
      {/* Back and Action Nav */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <Link
          to="/documents"
          className="inline-flex items-center space-x-2 text-xs font-semibold text-slate-600 hover:text-slate-900 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Document Library</span>
        </Link>

        <div className="flex items-center space-x-2">
          {doc.status === 'ready' && (
            <>
              <Link
                to={`/summary?doc=${doc.id}`}
                className="inline-flex items-center space-x-1.5 px-3 py-1.5 text-xs font-semibold text-brand-700 bg-brand-50 hover:bg-brand-100 rounded-xl transition-colors"
              >
                <BookOpen className="w-3.5 h-3.5" />
                <span>Summarize</span>
              </Link>
              <Link
                to="/chat"
                className="inline-flex items-center space-x-1.5 px-3 py-1.5 text-xs font-semibold text-indigo-700 bg-indigo-50 hover:bg-indigo-100 rounded-xl transition-colors"
              >
                <MessageSquare className="w-3.5 h-3.5" />
                <span>Ask in Chat</span>
              </Link>
            </>
          )}

          <button
            onClick={() => setShowDeleteModal(true)}
            className="inline-flex items-center space-x-1.5 px-3 py-1.5 text-xs font-semibold text-rose-700 bg-rose-50 hover:bg-rose-100 border border-rose-200/80 rounded-xl transition-colors"
          >
            <Trash2 className="w-3.5 h-3.5" />
            <span>Delete</span>
          </button>
        </div>
      </div>

      {/* Document Metadata Card */}
      <div className="bg-white rounded-3xl border border-slate-200/80 p-6 shadow-sm space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-100">
          <div>
            <div className="flex items-center space-x-3 mb-1">
              <h1 className="text-xl sm:text-2xl font-bold text-slate-900">{doc.original_filename}</h1>
              <StatusBadge status={doc.status} errorMessage={doc.error_message} />
            </div>
            <p className="text-xs text-slate-400 font-mono">Document ID: {doc.id}</p>
          </div>
        </div>

        {/* Informative alert if unsupported / scanned */}
        {doc.status === 'scanned_or_unsupported' && (
          <div className="p-4 bg-amber-50 border border-amber-200 rounded-2xl text-amber-800 text-xs space-y-1">
            <div className="flex items-center space-x-2 font-semibold">
              <AlertTriangle className="w-4 h-4 text-amber-600" />
              <span>Unsupported / Scanned Document Detected</span>
            </div>
            <p className="text-amber-700 leading-relaxed">
              PyMuPDF was unable to extract selectable text from this PDF. This occurs when documents are scanned images or flattened rasters without an embedded text layer. Selectable text is required for vector indexing.
            </p>
          </div>
        )}

        {/* Stats Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-2">
          <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-100">
            <span className="text-[11px] text-slate-400 font-bold uppercase tracking-wider">Pages</span>
            <div className="text-lg font-bold text-slate-800 mt-0.5">{doc.page_count}</div>
          </div>
          <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-100">
            <span className="text-[11px] text-slate-400 font-bold uppercase tracking-wider">Text Chunks</span>
            <div className="text-lg font-bold text-slate-800 mt-0.5">{doc.chunk_count}</div>
          </div>
          <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-100">
            <span className="text-[11px] text-slate-400 font-bold uppercase tracking-wider">Characters</span>
            <div className="text-lg font-bold text-slate-800 mt-0.5">{doc.total_characters.toLocaleString()}</div>
          </div>
          <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-100">
            <span className="text-[11px] text-slate-400 font-bold uppercase tracking-wider">File Size</span>
            <div className="text-lg font-bold text-slate-800 mt-0.5">
              {(doc.file_size_bytes / (1024 * 1024)).toFixed(2)} MB
            </div>
          </div>
        </div>
      </div>

      {/* Chunk Citations Section */}
      <div className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Extracted Chunks & Page Citations</h2>
            <p className="text-xs text-slate-500">
              Showing {filteredChunks.length} of {doc.chunk_count} chunk(s) preserving original page boundaries
            </p>
          </div>

          {/* Filters */}
          <div className="flex items-center space-x-2">
            <div className="relative">
              <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder="Search text in chunks..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-9 pr-3 py-1.5 text-xs bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-brand-500 w-48 sm:w-64"
              />
            </div>

            {uniquePages.length > 1 && (
              <select
                value={selectedPageFilter}
                onChange={(e) =>
                  setSelectedPageFilter(
                    e.target.value === 'all' ? 'all' : parseInt(e.target.value, 10)
                  )
                }
                className="py-1.5 px-2.5 text-xs bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-brand-500 text-slate-700"
              >
                <option value="all">All Pages ({uniquePages.length})</option>
                {uniquePages.map((pg) => (
                  <option key={pg} value={pg}>
                    Page {pg}
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>

        {/* Chunks List */}
        {filteredChunks.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-slate-500 text-xs">
            No chunks match the current filter criteria.
          </div>
        ) : (
          <div className="space-y-3">
            {filteredChunks.map((chunk) => (
              <div
                key={chunk.id}
                className="bg-white rounded-2xl border border-slate-200/90 p-4 sm:p-5 shadow-sm hover:border-brand-300 transition-all space-y-2.5"
              >
                <div className="flex items-center justify-between text-xs">
                  <div className="flex items-center space-x-2">
                    <span className="font-semibold px-2.5 py-0.5 rounded-lg bg-brand-50 text-brand-700 border border-brand-200/60 font-mono">
                      Page {chunk.page_number}
                    </span>
                    <span className="font-mono text-slate-400 text-[11px]">
                      Chunk #{chunk.chunk_index} ({chunk.id})
                    </span>
                  </div>

                  <div className="flex items-center space-x-2">
                    <span className="text-slate-400 text-xs">{chunk.character_count} chars</span>
                    <button
                      onClick={() => copyToClipboard(chunk.text, chunk.id)}
                      className="p-1 text-slate-400 hover:text-brand-600 rounded transition-colors"
                      title="Copy chunk text"
                    >
                      {copiedChunkId === chunk.id ? (
                        <Check className="w-3.5 h-3.5 text-emerald-600" />
                      ) : (
                        <Copy className="w-3.5 h-3.5" />
                      )}
                    </button>
                  </div>
                </div>

                <p className="text-xs font-mono text-slate-700 bg-slate-50/80 p-3.5 rounded-xl leading-relaxed whitespace-pre-wrap border border-slate-100">
                  {chunk.text}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Confirmation Modal */}
      <ConfirmModal
        isOpen={showDeleteModal}
        title="Delete Document"
        message={`Delete "${doc.original_filename}"? This removes all chunk citations and FAISS vectors permanently.`}
        confirmLabel="Delete Permanently"
        isDestructive={true}
        onConfirm={handleConfirmDelete}
        onCancel={() => setShowDeleteModal(false)}
      />
    </div>
  );
};
