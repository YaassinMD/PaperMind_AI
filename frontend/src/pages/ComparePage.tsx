import React, { useState, useEffect } from 'react';
import {
  GitCompare,
  AlertCircle,
  Loader2,
  CheckCircle2,
} from 'lucide-react';
import { api } from '../services/api';
import { Document, CompareResponse } from '../types';
import { CitationCard } from '../components/CitationCard';

export const ComparePage: React.FC = () => {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [docId1, setDocId1] = useState<string>('');
  const [docId2, setDocId2] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<CompareResponse | null>(null);

  useEffect(() => {
    const loadDocs = async () => {
      try {
        const data = await api.getDocuments();
        const ready = data.filter((d) => d.status === 'ready');
        setDocuments(ready);
        if (ready.length >= 2) {
          setDocId1(ready[0].id);
          setDocId2(ready[1].id);
        } else if (ready.length === 1) {
          setDocId1(ready[0].id);
        }
      } catch (err) {
        console.error(err);
      }
    };
    loadDocs();
  }, []);

  const handleCompare = async () => {
    if (!docId1 || !docId2) {
      setErrorMsg('Please select two documents to compare.');
      return;
    }
    if (docId1 === docId2) {
      setErrorMsg('Please select two distinct documents.');
      return;
    }

    setLoading(true);
    setErrorMsg(null);
    setResult(null);

    try {
      const response = await api.compareDocuments({
        document_id_1: docId1,
        document_id_2: docId2,
      });
      setResult(response);
    } catch (err: any) {
      const detail = err.response?.data?.detail || err.message || 'Comparison failed.';
      setErrorMsg(typeof detail === 'string' ? detail : JSON.stringify(detail));
    } finally {
      setLoading(false);
    }
  };

  const dimensions = [
    { title: 'Research Objectives', key: 'objectives' as const },
    { title: 'Methodology & Approach', key: 'methodologies' as const },
    { title: 'Models & Algorithms', key: 'models_and_algorithms' as const },
    { title: 'Datasets & Benchmarks', key: 'datasets' as const },
    { title: 'Results & Findings', key: 'results' as const },
    { title: 'Key Strengths', key: 'strengths' as const },
    { title: 'Reported Limitations', key: 'limitations' as const },
  ];

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Paper Comparison
        </h1>
        <p className="text-sm text-slate-500">
          Compare research objectives, methodologies, models, datasets, and results side-by-side.
        </p>
      </div>

      {/* Selectors Card */}
      <div className="bg-white rounded-3xl border border-slate-200/90 p-6 shadow-sm space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Paper 1 Selector */}
          <div className="space-y-1.5">
            <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">
              Primary Paper (A)
            </label>
            <select
              value={docId1}
              onChange={(e) => setDocId1(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs sm:text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
            >
              <option value="">Select first document...</option>
              {documents.map((d) => (
                <option key={d.id} value={d.id} disabled={d.id === docId2}>
                  {d.original_filename} ({d.page_count} pages)
                </option>
              ))}
            </select>
          </div>

          {/* Paper 2 Selector */}
          <div className="space-y-1.5">
            <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">
              Comparative Paper (B)
            </label>
            <select
              value={docId2}
              onChange={(e) => setDocId2(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs sm:text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
            >
              <option value="">Select second document...</option>
              {documents.map((d) => (
                <option key={d.id} value={d.id} disabled={d.id === docId1}>
                  {d.original_filename} ({d.page_count} pages)
                </option>
              ))}
            </select>
          </div>
        </div>

        {errorMsg && (
          <div className="p-3.5 bg-rose-50 border border-rose-200 rounded-xl flex items-start space-x-2.5 text-xs text-rose-700">
            <AlertCircle className="w-4 h-4 text-rose-500 flex-shrink-0 mt-0.5" />
            <span>{errorMsg}</span>
          </div>
        )}

        <button
          onClick={handleCompare}
          disabled={!docId1 || !docId2 || docId1 === docId2 || loading}
          className="w-full sm:w-auto px-6 py-2.5 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs sm:text-sm rounded-xl shadow-sm shadow-brand-600/20 transition-all flex items-center justify-center space-x-2 disabled:opacity-40"
        >
          {loading ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Analyzing Both Papers with Qwen 2.5...</span>
            </>
          ) : (
            <>
              <GitCompare className="w-4 h-4" />
              <span>Run Comparative Analysis</span>
            </>
          )}
        </button>
      </div>

      {/* Comparison Results */}
      {result && (
        <div className="space-y-6 animate-in fade-in duration-300">
          {/* Paper titles banner */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="p-4 bg-brand-50/60 border border-brand-200/80 rounded-2xl">
              <span className="text-[11px] font-bold uppercase tracking-wider text-brand-600">
                Paper A
              </span>
              <h3 className="font-bold text-slate-900 text-sm mt-0.5">
                {result.document_1.filename}
              </h3>
              <span className="text-xs text-slate-500">{result.document_1.page_count} Pages</span>
            </div>

            <div className="p-4 bg-indigo-50/60 border border-indigo-200/80 rounded-2xl">
              <span className="text-[11px] font-bold uppercase tracking-wider text-indigo-600">
                Paper B
              </span>
              <h3 className="font-bold text-slate-900 text-sm mt-0.5">
                {result.document_2.filename}
              </h3>
              <span className="text-xs text-slate-500">{result.document_2.page_count} Pages</span>
            </div>
          </div>

          {/* 7 Dimensions Cards */}
          <div className="space-y-4">
            {dimensions.map((dim) => (
              <div
                key={dim.key}
                className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-2"
              >
                <div className="flex items-center space-x-2 text-xs font-bold uppercase tracking-wider text-brand-700">
                  <CheckCircle2 className="w-4 h-4 text-brand-500" />
                  <span>{dim.title}</span>
                </div>
                <p className="text-xs sm:text-sm text-slate-700 leading-relaxed whitespace-pre-wrap pl-6">
                  {result.comparison[dim.key]}
                </p>
              </div>
            ))}
          </div>

          {/* Citations Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-4">
            {/* Citations Paper A */}
            <div className="space-y-3">
              <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                Citations from {result.document_1.filename}
              </h3>
              <div className="space-y-2">
                {result.citations_doc_1.map((c, idx) => (
                  <CitationCard key={idx} citation={c} />
                ))}
              </div>
            </div>

            {/* Citations Paper B */}
            <div className="space-y-3">
              <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                Citations from {result.document_2.filename}
              </h3>
              <div className="space-y-2">
                {result.citations_doc_2.map((c, idx) => (
                  <CitationCard key={idx} citation={c} />
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
