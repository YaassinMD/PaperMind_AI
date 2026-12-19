import React, { useState, useEffect, useRef } from 'react';
import {
  Send,
  Sparkles,
  Bot,
  User,
  AlertCircle,
  Loader2,
} from 'lucide-react';
import { api } from '../services/api';
import { Document, ChatMessage } from '../types';
import { CitationCard } from '../components/CitationCard';

export const ChatPage: React.FC = () => {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputQuery, setInputQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const suggestedPrompts = [
    'What are the primary research contributions and findings?',
    'Explain the methodology and experimental setup in detail.',
    'What datasets or benchmarks were used for evaluation?',
    'What limitations or open challenges are explicitly mentioned?',
  ];

  useEffect(() => {
    const loadDocs = async () => {
      try {
        const data = await api.getDocuments();
        const ready = data.filter((d) => d.status === 'ready');
        setDocuments(ready);
      } catch (err) {
        console.error(err);
      }
    };
    loadDocs();
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const handleSend = async (questionToSend?: string) => {
    const q = (questionToSend || inputQuery).trim();
    if (!q || loading) return;

    setErrorMsg(null);
    setInputQuery('');

    // Add user message to thread
    const userMsg: ChatMessage = {
      id: `usr_${Date.now()}`,
      role: 'user',
      content: q,
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    try {
      const response = await api.chat({
        question: q,
        document_ids: selectedDocIds.length > 0 ? selectedDocIds : null,
        top_k: 5,
      });

      const assistantMsg: ChatMessage = {
        id: `asst_${Date.now()}`,
        role: 'assistant',
        content: response.answer,
        citations: response.citations,
        model: response.model_used,
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err: any) {
      const detail = err.response?.data?.detail || err.message || 'Chat generation failed.';
      setErrorMsg(typeof detail === 'string' ? detail : JSON.stringify(detail));
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const toggleDocSelection = (id: string) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id]
    );
  };

  return (
    <div className="flex flex-col h-[calc(100vh-8rem)] bg-white rounded-3xl border border-slate-200/90 shadow-sm overflow-hidden">
      {/* Top Bar: Document Scope Selector */}
      <div className="p-4 border-b border-slate-100 bg-slate-50/70 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center space-x-2">
          <Bot className="w-5 h-5 text-brand-600" />
          <span className="font-bold text-sm text-slate-800">Research Chat</span>
          <span className="text-xs text-slate-400 font-medium">|</span>
          <span className="text-xs text-slate-500 font-medium">
            {selectedDocIds.length === 0
              ? `All Indexed Papers (${documents.length})`
              : `${selectedDocIds.length} Selected Paper(s)`}
          </span>
        </div>

        {/* Scope selector tags */}
        <div className="flex items-center space-x-1.5 flex-wrap">
          <button
            onClick={() => setSelectedDocIds([])}
            className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-all ${
              selectedDocIds.length === 0
                ? 'bg-brand-600 text-white shadow-sm'
                : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-100'
            }`}
          >
            All Papers
          </button>
          {documents.map((doc) => {
            const isSelected = selectedDocIds.includes(doc.id);
            return (
              <button
                key={doc.id}
                onClick={() => toggleDocSelection(doc.id)}
                className={`px-2.5 py-1 rounded-lg text-xs font-medium transition-all max-w-[150px] truncate ${
                  isSelected
                    ? 'bg-brand-50 text-brand-700 border border-brand-300 font-semibold'
                    : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-100'
                }`}
                title={doc.original_filename}
              >
                {doc.original_filename}
              </button>
            );
          })}
        </div>
      </div>

      {/* Messages Scroll Area */}
      <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-6">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center max-w-lg mx-auto space-y-4 my-auto">
            <div className="w-14 h-14 rounded-2xl bg-brand-50 flex items-center justify-center text-brand-600 shadow-inner">
              <Sparkles className="w-7 h-7" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900">
                Ask Questions Across Research Papers
              </h2>
              <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                Answers are grounded strictly in your uploaded PDF documents. Every response includes verified original page citations.
              </p>
            </div>

            {/* Suggested prompts */}
            <div className="w-full space-y-2 pt-2">
              <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider text-left">
                Suggested Prompts
              </div>
              <div className="grid grid-cols-1 gap-2 text-left">
                {suggestedPrompts.map((p, idx) => (
                  <button
                    key={idx}
                    onClick={() => handleSend(p)}
                    className="p-3 text-xs bg-slate-50 hover:bg-brand-50/50 hover:border-brand-200 border border-slate-200 rounded-xl text-slate-700 hover:text-brand-700 font-medium transition-all"
                  >
                    "{p}"
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex items-start space-x-3 ${
                msg.role === 'user' ? 'justify-end' : 'justify-start'
              }`}
            >
              {msg.role === 'assistant' && (
                <div className="w-8 h-8 rounded-xl bg-brand-600 text-white flex items-center justify-center flex-shrink-0 shadow-sm mt-0.5">
                  <Bot className="w-4 h-4" />
                </div>
              )}

              <div
                className={`max-w-2xl rounded-2xl p-4 sm:p-5 space-y-3 ${
                  msg.role === 'user'
                    ? 'bg-slate-900 text-white'
                    : 'bg-slate-50 border border-slate-200/90 text-slate-800'
                }`}
              >
                <div className="text-xs sm:text-sm leading-relaxed whitespace-pre-wrap">
                  {msg.content}
                </div>

                {/* Citations list for assistant replies */}
                {msg.citations && msg.citations.length > 0 && (
                  <div className="pt-3 border-t border-slate-200/80 space-y-2">
                    <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 flex items-center justify-between">
                      <span>Grounding Citations ({msg.citations.length})</span>
                      {msg.model && (
                        <span className="font-mono lowercase text-[10px] text-slate-400">
                          {msg.model}
                        </span>
                      )}
                    </div>
                    <div className="space-y-2">
                      {msg.citations.map((c, idx) => (
                        <CitationCard key={idx} citation={c} index={idx} />
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {msg.role === 'user' && (
                <div className="w-8 h-8 rounded-xl bg-slate-800 text-slate-200 flex items-center justify-center flex-shrink-0 mt-0.5">
                  <User className="w-4 h-4" />
                </div>
              )}
            </div>
          ))
        )}

        {/* Loading Thinking Indicator */}
        {loading && (
          <div className="flex items-start space-x-3">
            <div className="w-8 h-8 rounded-xl bg-brand-600 text-white flex items-center justify-center flex-shrink-0 animate-pulse">
              <Bot className="w-4 h-4" />
            </div>
            <div className="bg-slate-50 border border-slate-200 rounded-2xl p-4 flex items-center space-x-3 text-xs text-slate-500 font-medium">
              <Loader2 className="w-4 h-4 animate-spin text-brand-600" />
              <span>Retrieving relevant passages and synthesizing evidence...</span>
            </div>
          </div>
        )}

        {/* Error notification */}
        {errorMsg && (
          <div className="p-4 bg-rose-50 border border-rose-200 rounded-2xl flex items-start space-x-3 text-rose-700 text-xs">
            <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5 text-rose-500" />
            <div>
              <span className="font-semibold block">Ollama LLM Notice</span>
              <span>{errorMsg}</span>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input Box */}
      <div className="p-4 border-t border-slate-200 bg-white">
        <div className="flex items-end space-x-3 bg-slate-50 border border-slate-200/90 rounded-2xl p-2 focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-500/20 transition-all">
          <textarea
            value={inputQuery}
            onChange={(e) => setInputQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question across your research papers (Press Enter to send, Shift+Enter for newline)..."
            rows={2}
            className="flex-1 bg-transparent border-0 resize-none text-xs sm:text-sm text-slate-800 focus:outline-none px-2 py-1 placeholder:text-slate-400"
          />
          <button
            onClick={() => handleSend()}
            disabled={!inputQuery.trim() || loading}
            className="p-2.5 bg-brand-600 hover:bg-brand-700 text-white rounded-xl shadow-sm transition-all disabled:opacity-40 disabled:hover:bg-brand-600 flex-shrink-0"
            title="Send query"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};
