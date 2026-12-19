import React from 'react';
import { CheckCircle2, Clock, AlertTriangle, XCircle, FileWarning } from 'lucide-react';
import { DocumentStatus } from '../types';

interface StatusBadgeProps {
  status: DocumentStatus;
  errorMessage?: string | null;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, errorMessage }) => {
  switch (status) {
    case 'ready':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
          Ready
        </span>
      );

    case 'processing':
    case 'pending':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
          <Clock className="w-3.5 h-3.5 text-sky-500 animate-spin" />
          Processing
        </span>
      );

    case 'scanned_or_unsupported':
      return (
        <span
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200 cursor-help"
          title={errorMessage || "Scanned PDF without OCR text. Extractable text unavailable."}
        >
          <AlertTriangle className="w-3.5 h-3.5 text-amber-500" />
          Scanned / No Text
        </span>
      );

    case 'empty_document':
      return (
        <span
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200"
          title={errorMessage || "Document has 0 pages"}
        >
          <FileWarning className="w-3.5 h-3.5 text-slate-400" />
          Empty Document
        </span>
      );

    case 'failed':
    default:
      return (
        <span
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200 cursor-help"
          title={errorMessage || "Extraction or validation failed"}
        >
          <XCircle className="w-3.5 h-3.5 text-rose-500" />
          Failed
        </span>
      );
  }
};
