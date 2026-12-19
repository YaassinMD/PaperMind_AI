import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  BookOpen,
  CheckCircle2,
  Tag,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import { api } from '../services/api';
import { Document, DocumentSummaryResponse } from '../types';
import { CitationCard } from '../components/CitationCard';

export const SummaryPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const preselectedDocId = searchParams.get('doc') || '';

  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string>(preselectedDocId);
  const [loading, setLoading] = useState<boolean>(false);
  const [summaryData, setSummaryData] = useState<DocumentSummaryResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const loadDocs = async () => {
      try {
        const data = await api.getDocuments();
        const ready = data.filter((d) => d.status === 'ready');
        setDocuments(ready);
        if (!selectedDocId && ready.length > 0) {
          setSelectedDocId(ready[0].id);
        }
      } catch (err) {
        console.error(err);
      }
    };
    loadDocs();
  }, []);

  const handleGenerateSummary = async () => {
    if (!selectedDocId) return;

    setLoading(true);
    setErrorMsg(null);
    setSummaryData(null);

    try {
      const data = await api.getDocumentSummary(selectedDocId);
      setSummaryData(data);
    } catch (err: any) {
      const detail = err.response?.data?.detail || err.message || 'Summary generation failed.';
      setErrorMsg(typeof detail === 'string' ? detail : JSON.stringify(detail));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Document Summarization
        </h1>
        <p className="text-sm text-slate-500">
          Hierarchical synthesis extracting research objectives, methodology, key findings, concepts, and limitations.
        </p>
      </div>

      {/* Document Selector */}
      <div className="bg-white rounded-3xl border border-slate-200/90 p-6 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
          <div className="flex-1 space-y-1.5">
            <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">
              Select Research Paper
            </label>
            <select
              value={selectedDocId}
              onChange={(e) => setSelectedDocId(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs sm:text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
            >
              {documents.length === 0 ? (
                <option value="">No ready documents available</option>
              ) : (
                documents.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.original_filename} ({d.page_count} pages, {d.chunk_count} chunks)
                  </option>
                ))
              )}
            </select>
          </div>

          <button
            onClick={handleGenerateSummary}
            disabled={!selectedDocId || loading}
            className="sm:self-end px-6 py-2.5 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs sm:text-sm rounded-xl shadow-sm shadow-brand-600/20 transition-all flex items-center justify-center space-x-2 disabled:opacity-40"
          >
            {loading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Synthesizing Batched Chunks...</span>
              </>
            ) : (
              <>
                <BookOpen className="w-4 h-4" />
                <span>Generate Structured Summary</span>
              </>
            )}
          </button>
        </div>

        {errorMsg && (
          <div className="p-3.5 bg-rose-50 border border-rose-200 rounded-xl flex items-start space-x-2.5 text-xs text-rose-700">
            <AlertCircle className="w-4 h-4 text-rose-500 flex-shrink-0 mt-0.5" />
            <span>{errorMsg}</span>
          </div>
        )}
      </div>

      {/* Summary Output */}
      {summaryData && (
        <div className="space-y-6 animate-in fade-in duration-300">
          {/* Paper Banner */}
          <div className="p-5 bg-gradient-to-r from-slate-900 to-indigo-950 text-white rounded-3xl shadow-sm flex items-center justify-between">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-brand-300">
                Research Summary
              </span>
              <h2 className="text-lg font-bold mt-0.5">{summaryData.filename}</h2>
            </div>
            <div className="text-right text-xs text-slate-300 font-mono">
              <div>{summaryData.page_count} Pages</div>
              <div>{summaryData.chunk_count} Chunks Analyzed</div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Research Objective */}
            <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-2">
              <span className="text-xs font-bold text-brand-700 uppercase tracking-wider">
                Research Objective
              </span>
              <p className="text-xs sm:text-sm text-slate-700 leading-relaxed">
                {summaryData.summary.research_objective}
              </p>
            </div>

            {/* Methodology */}
            <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-2">
              <span className="text-xs font-bold text-indigo-700 uppercase tracking-wider">
                Methodology & Setup
              </span>
              <p className="text-xs sm:text-sm text-slate-700 leading-relaxed">
                {summaryData.summary.methodology}
              </p>
            </div>
          </div>

          {/* Main Findings */}
          <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-3">
            <span className="text-xs font-bold text-emerald-700 uppercase tracking-wider">
              Main Findings & Contributions
            </span>
            <ul className="space-y-2">
              {summaryData.summary.main_findings.map((finding, idx) => (
                <li key={idx} className="flex items-start space-x-2 text-xs sm:text-sm text-slate-700">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 flex-shrink-0 mt-0.5" />
                  <span>{finding}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Important Concepts & Limitations */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Concepts */}
            <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-3">
              <span className="text-xs font-bold text-violet-700 uppercase tracking-wider">
                Important Concepts & Keywords
              </span>
              <div className="flex flex-wrap gap-1.5">
                {summaryData.summary.important_concepts.map((concept, idx) => (
                  <span
                    key={idx}
                    className="inline-flex items-center gap-1 px-3 py-1 bg-violet-50 text-violet-700 border border-violet-200/70 rounded-lg text-xs font-semibold"
                  >
                    <Tag className="w-3 h-3 text-violet-500" />
                    <span>{concept}</span>
                  </span>
                ))}
              </div>
            </div>

            {/* Limitations */}
            <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-2">
              <span className="text-xs font-bold text-amber-700 uppercase tracking-wider">
                Reported Limitations & Constraints
              </span>
              <p className="text-xs sm:text-sm text-slate-700 leading-relaxed">
                {summaryData.summary.limitations || 'No explicit limitations reported in extracted sections.'}
              </p>
            </div>
          </div>

          {/* Source Citations */}
          {summaryData.citations && summaryData.citations.length > 0 && (
            <div className="space-y-3">
              <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                Source Document Citations
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {summaryData.citations.map((c, idx) => (
                  <CitationCard key={idx} citation={c} />
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
