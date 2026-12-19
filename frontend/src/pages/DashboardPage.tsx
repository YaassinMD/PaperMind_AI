import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Files,
  CheckCircle2,
  Database,
  Cpu,
  Upload,
  MessageSquare,
  GitCompare,
  GraduationCap,
  ArrowRight,
  Sparkles,
} from 'lucide-react';
import { api } from '../services/api';
import { Document, LLMStatusResponse, RAGStatusResponse } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmModal } from '../components/ConfirmModal';

export const DashboardPage: React.FC = () => {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [llmStatus, setLlmStatus] = useState<LLMStatusResponse | null>(null);
  const [ragStatus, setRagStatus] = useState<RAGStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);

  // Deletion modal
  const [deleteDocTarget, setDeleteDocTarget] = useState<Document | null>(null);

  const loadDashboardData = async () => {
    try {
      const [docsRes, lRes, rRes] = await Promise.allSettled([
        api.getDocuments(),
        api.getLLMStatus(),
        api.getRAGStatus(),
      ]);

      if (docsRes.status === 'fulfilled') setDocuments(docsRes.value);
      if (lRes.status === 'fulfilled') setLlmStatus(lRes.value);
      if (rRes.status === 'fulfilled') setRagStatus(rRes.value);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboardData();
  }, []);

  const handleConfirmDelete = async () => {
    if (!deleteDocTarget) return;
    try {
      await api.deleteDocument(deleteDocTarget.id);
      setDocuments((prev) => prev.filter((d) => d.id !== deleteDocTarget.id));
      // Refresh RAG stats
      const rRes = await api.getRAGStatus();
      setRagStatus(rRes);
    } catch (err: any) {
      alert(`Deletion failed: ${err.message}`);
    } finally {
      setDeleteDocTarget(null);
    }
  };

  const readyDocs = documents.filter((d) => d.status === 'ready');
  const recentDocs = documents.slice(0, 5);

  const quickActions = [
    {
      title: 'Upload Documents',
      desc: 'Add research PDFs to extract citations and index vectors.',
      icon: Upload,
      to: '/documents?upload=true',
      color: 'bg-brand-50 text-brand-600 border-brand-200/60 hover:border-brand-400',
    },
    {
      title: 'Research Chat',
      desc: 'Ask questions across papers with grounded source citations.',
      icon: MessageSquare,
      to: '/chat',
      color: 'bg-indigo-50 text-indigo-600 border-indigo-200/60 hover:border-indigo-400',
    },
    {
      title: 'Compare Papers',
      desc: 'Contrast objectives, methods, datasets, and findings.',
      icon: GitCompare,
      to: '/compare',
      color: 'bg-violet-50 text-violet-600 border-violet-200/60 hover:border-violet-400',
    },
    {
      title: 'Generate Quiz',
      desc: 'Test comprehension with auto-generated grounded MCQs.',
      icon: GraduationCap,
      to: '/quiz',
      color: 'bg-emerald-50 text-emerald-600 border-emerald-200/60 hover:border-emerald-400',
    },
  ];

  return (
    <div className="space-y-8">
      {/* Welcome Banner */}
      <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 rounded-3xl p-8 sm:p-10 text-white shadow-xl relative overflow-hidden border border-slate-800">
        <div className="relative z-10 max-w-2xl space-y-3">
          <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-brand-500/20 text-brand-300 text-xs font-semibold border border-brand-500/30">
            <Sparkles className="w-3.5 h-3.5 text-brand-400" />
            <span>AI Research Assistant Platform</span>
          </div>
          <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight">
            Welcome to PaperMind AI
          </h1>
          <p className="text-slate-300 text-sm leading-relaxed">
            Your intelligent companion for multi-document research. Upload papers, explore citations, compare methodologies, synthesize literature reviews, and ask complex questions backed by verifiable source citations.
          </p>
        </div>
      </div>

      {/* Metrics Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total Documents */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm flex items-center space-x-4">
          <div className="w-12 h-12 rounded-xl bg-slate-100 text-slate-700 flex items-center justify-center flex-shrink-0">
            <Files className="w-6 h-6" />
          </div>
          <div>
            <div className="text-2xl font-bold text-slate-900">{documents.length}</div>
            <div className="text-xs font-medium text-slate-500">Uploaded Documents</div>
          </div>
        </div>

        {/* Successfully Processed */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm flex items-center space-x-4">
          <div className="w-12 h-12 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center flex-shrink-0">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <div>
            <div className="text-2xl font-bold text-slate-900">{readyDocs.length}</div>
            <div className="text-xs font-medium text-slate-500">Ready for Querying</div>
          </div>
        </div>

        {/* FAISS Chunks Indexed */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm flex items-center space-x-4">
          <div className="w-12 h-12 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center flex-shrink-0">
            <Database className="w-6 h-6" />
          </div>
          <div>
            <div className="text-2xl font-bold text-slate-900">
              {ragStatus?.total_chunks_indexed ?? 0}
            </div>
            <div className="text-xs font-medium text-slate-500">Vectors in FAISS Store</div>
          </div>
        </div>

        {/* Local Ollama Status */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm flex items-center space-x-4">
          <div className="w-12 h-12 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center flex-shrink-0">
            <Cpu className="w-6 h-6" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center space-x-1.5">
              <span
                className={`w-2 h-2 rounded-full ${
                  llmStatus?.status === 'online'
                    ? 'bg-emerald-500'
                    : llmStatus?.status === 'model_missing'
                    ? 'bg-amber-500'
                    : 'bg-rose-500'
                }`}
              />
              <span className="text-base font-bold text-slate-900 capitalize truncate">
                {llmStatus?.status === 'online'
                  ? 'Ollama Ready'
                  : llmStatus?.status === 'model_missing'
                  ? 'Model Missing'
                  : 'Ollama Offline'}
              </span>
            </div>
            <div className="text-xs font-mono text-slate-400 truncate" title={llmStatus?.configured_model}>
              {llmStatus?.configured_model || 'qwen2.5:3b'}
            </div>
          </div>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="space-y-3">
        <h2 className="text-base font-bold text-slate-900">Quick Actions</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {quickActions.map((action) => (
            <Link
              key={action.title}
              to={action.to}
              className={`p-5 rounded-2xl border transition-all bg-white shadow-sm hover:shadow-md flex flex-col justify-between group ${action.color}`}
            >
              <div className="space-y-3">
                <div className="w-10 h-10 rounded-xl bg-white/90 shadow-sm flex items-center justify-center">
                  <action.icon className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-bold text-slate-900 text-sm group-hover:text-brand-600 transition-colors">
                    {action.title}
                  </h3>
                  <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                    {action.desc}
                  </p>
                </div>
              </div>
              <div className="mt-4 flex items-center text-xs font-semibold space-x-1 group-hover:translate-x-1 transition-transform">
                <span>Launch</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </div>
            </Link>
          ))}
        </div>
      </div>

      {/* Recent Documents Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900">Recent Documents</h2>
            <p className="text-xs text-slate-500">
              Latest papers processed and indexed in the knowledge base
            </p>
          </div>
          <Link
            to="/documents"
            className="text-xs font-semibold text-brand-600 hover:text-brand-700 flex items-center space-x-1"
          >
            <span>View All Library</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {loading ? (
          <div className="p-12 text-center text-slate-500">
            <div className="animate-spin w-8 h-8 border-2 border-brand-500 border-t-transparent rounded-full mx-auto mb-3"></div>
            <p className="text-xs">Loading dashboard data...</p>
          </div>
        ) : recentDocs.length === 0 ? (
          <div className="p-12 text-center text-slate-500 space-y-3">
            <div className="w-12 h-12 bg-slate-100 rounded-2xl flex items-center justify-center text-slate-400 mx-auto">
              <Files className="w-6 h-6" />
            </div>
            <p className="text-sm">No research documents uploaded yet.</p>
            <Link
              to="/documents?upload=true"
              className="inline-flex items-center space-x-1.5 px-4 py-2 bg-brand-600 text-white text-xs font-semibold rounded-xl hover:bg-brand-700 transition-colors shadow-sm"
            >
              <Upload className="w-3.5 h-3.5" />
              <span>Upload Your First PDF</span>
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200/80 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="py-3 px-4">Document</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-center">Pages</th>
                  <th className="py-3 px-4 text-center">Chunks</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {recentDocs.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 font-medium text-slate-900 truncate max-w-xs">
                      <Link
                        to={`/documents/${doc.id}`}
                        className="hover:text-brand-600 transition-colors"
                      >
                        {doc.original_filename}
                      </Link>
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge status={doc.status} errorMessage={doc.error_message} />
                    </td>
                    <td className="py-3 px-4 text-center text-slate-600 font-medium">
                      {doc.page_count}
                    </td>
                    <td className="py-3 px-4 text-center font-mono text-slate-600">
                      {doc.chunk_count}
                    </td>
                    <td className="py-3 px-4 text-right space-x-2 whitespace-nowrap">
                      <Link
                        to={`/documents/${doc.id}`}
                        className="px-2.5 py-1 text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200 rounded-lg transition-colors inline-block"
                      >
                        Details
                      </Link>
                      <button
                        onClick={() => setDeleteDocTarget(doc)}
                        className="px-2.5 py-1 text-xs font-semibold text-rose-600 hover:bg-rose-50 rounded-lg transition-colors"
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Confirmation Modal */}
      <ConfirmModal
        isOpen={Boolean(deleteDocTarget)}
        title="Delete Research Document"
        message={`Are you sure you want to delete "${deleteDocTarget?.original_filename}"? This will permanently remove its SQLite record, storage file, and its vectors from the FAISS index.`}
        confirmLabel="Delete Permanently"
        isDestructive={true}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteDocTarget(null)}
      />
    </div>
  );
};
