import React, { useState } from 'react';
import { FileText, Copy, Check } from 'lucide-react';
import { SourceCitation } from '../types';

interface CitationCardProps {
  citation: SourceCitation;
  index?: number;
}

export const CitationCard: React.FC<CitationCardProps> = ({ citation }) => {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(citation.excerpt);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="bg-slate-50/90 border border-slate-200/90 rounded-xl p-3.5 hover:border-brand-300 transition-all text-xs space-y-2">
      <div className="flex items-center justify-between text-slate-500">
        <div className="flex items-center space-x-2 truncate">
          <FileText className="w-3.5 h-3.5 text-brand-600 flex-shrink-0" />
          <span className="font-semibold text-slate-800 truncate" title={citation.filename}>
            {citation.filename}
          </span>
          <span className="px-2 py-0.5 rounded-md bg-brand-50 text-brand-700 font-mono font-semibold border border-brand-200/60 flex-shrink-0">
            Page {citation.page_number}
          </span>
        </div>

        <div className="flex items-center space-x-2 flex-shrink-0 ml-2">
          {citation.similarity_score !== undefined && citation.similarity_score !== null && (
            <span className="text-[11px] font-mono text-slate-400" title="Cosine Similarity">
              {(citation.similarity_score * 100).toFixed(0)}% match
            </span>
          )}
          <button
            onClick={handleCopy}
            className="p-1 text-slate-400 hover:text-slate-700 rounded transition-colors"
            title="Copy excerpt"
          >
            {copied ? (
              <Check className="w-3.5 h-3.5 text-emerald-600" />
            ) : (
              <Copy className="w-3.5 h-3.5" />
            )}
          </button>
        </div>
      </div>

      <p className="font-mono text-slate-600 bg-white p-2.5 rounded-lg border border-slate-100 text-[11px] leading-relaxed line-clamp-4 hover:line-clamp-none transition-all">
        "{citation.excerpt}"
      </p>
    </div>
  );
};
