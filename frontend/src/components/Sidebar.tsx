import React, { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Files,
  MessageSquare,
  GitCompare,
  BookOpen,
  GraduationCap,
  Sparkles,
  Server,
  Cpu,
  Database,
  ExternalLink,
  X,
} from 'lucide-react';
import { api } from '../services/api';
import { HealthResponse, LLMStatusResponse, RAGStatusResponse } from '../types';

interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ mobileOpen, onCloseMobile }) => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [llmStatus, setLlmStatus] = useState<LLMStatusResponse | null>(null);
  const [ragStatus, setRagStatus] = useState<RAGStatusResponse | null>(null);

  const fetchStatuses = async () => {
    try {
      const [hRes, lRes, rRes] = await Promise.allSettled([
        api.getHealth(),
        api.getLLMStatus(),
        api.getRAGStatus(),
      ]);
      if (hRes.status === 'fulfilled') setHealth(hRes.value);
      if (lRes.status === 'fulfilled') setLlmStatus(lRes.value);
      if (rRes.status === 'fulfilled') setRagStatus(rRes.value);
    } catch {
      // Handled silently
    }
  };

  useEffect(() => {
    fetchStatuses();
    const interval = setInterval(fetchStatuses, 20000);
    return () => clearInterval(interval);
  }, []);

  const navItems = [
    { name: 'Dashboard', to: '/', icon: LayoutDashboard },
    { name: 'Document Library', to: '/documents', icon: Files },
    { name: 'Research Chat', to: '/chat', icon: MessageSquare, badge: 'RAG' },
    { name: 'Paper Comparison', to: '/compare', icon: GitCompare },
    { name: 'Document Summary', to: '/summary', icon: BookOpen },
    { name: 'Practice Quiz', to: '/quiz', icon: GraduationCap },
  ];

  return (
    <>
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-950/60 backdrop-blur-sm lg:hidden transition-opacity"
          onClick={onCloseMobile}
        />
      )}

      {/* Sidebar Container */}
      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 w-72 bg-slate-900 border-r border-slate-800 flex flex-col justify-between transition-transform duration-300 ease-in-out lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand Header */}
        <div>
          <div className="h-18 px-6 py-5 border-b border-slate-800/80 flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-brand-500 to-indigo-600 flex items-center justify-center text-white shadow-lg shadow-brand-500/25">
                <Sparkles className="w-5 h-5 text-white" />
              </div>
              <div>
                <span className="text-lg font-bold tracking-tight text-white flex items-center gap-1">
                  PaperMind<span className="text-brand-400">AI</span>
                </span>
                <span className="block text-[11px] font-medium text-slate-400 italic">
                  Intelligent Research Companion
                </span>
              </div>
            </div>

            <button
              onClick={onCloseMobile}
              className="lg:hidden p-1.5 text-slate-400 hover:text-white rounded-lg hover:bg-slate-800"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Navigation Links */}
          <nav className="p-4 space-y-1.5">
            <div className="px-3 py-2 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
              Research Workspaces
            </div>
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={onCloseMobile}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-brand-600/90 text-white shadow-md shadow-brand-600/20 font-semibold'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/70'
                  }`
                }
              >
                <div className="flex items-center space-x-3">
                  <item.icon className="w-4 h-4 flex-shrink-0" />
                  <span>{item.name}</span>
                </div>
                {item.badge && (
                  <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-md bg-brand-500/20 text-brand-300 border border-brand-500/30">
                    {item.badge}
                  </span>
                )}
              </NavLink>
            ))}
          </nav>
        </div>

        {/* System Diagnostics & Footer */}
        <div className="p-4 border-t border-slate-800/80 space-y-3 bg-slate-950/40">
          <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider px-1">
            Engine Telemetry
          </div>

          <div className="space-y-2 text-xs">
            {/* Backend FastAPI Status */}
            <div className="flex items-center justify-between p-2 rounded-lg bg-slate-800/50 border border-slate-800 text-slate-300">
              <div className="flex items-center space-x-2">
                <Server className="w-3.5 h-3.5 text-slate-400" />
                <span>FastAPI Engine</span>
              </div>
              <span className="flex items-center gap-1.5 font-medium">
                <span
                  className={`w-2 h-2 rounded-full ${
                    health?.status === 'healthy' ? 'bg-emerald-400' : 'bg-rose-500'
                  }`}
                />
                <span className={health?.status === 'healthy' ? 'text-emerald-400' : 'text-rose-400'}>
                  {health?.status === 'healthy' ? 'Live' : 'Offline'}
                </span>
              </span>
            </div>

            {/* Local Ollama LLM Status */}
            <div className="flex items-center justify-between p-2 rounded-lg bg-slate-800/50 border border-slate-800 text-slate-300">
              <div className="flex items-center space-x-2">
                <Cpu className="w-3.5 h-3.5 text-slate-400" />
                <span className="truncate max-w-[110px]" title={llmStatus?.configured_model || 'qwen2.5:3b'}>
                  {llmStatus?.configured_model || 'qwen2.5:3b'}
                </span>
              </div>
              <span className="flex items-center gap-1.5 font-medium">
                <span
                  className={`w-2 h-2 rounded-full ${
                    llmStatus?.status === 'online'
                      ? 'bg-emerald-400'
                      : llmStatus?.status === 'model_missing'
                      ? 'bg-amber-400'
                      : 'bg-rose-500'
                  }`}
                />
                <span
                  className={
                    llmStatus?.status === 'online'
                      ? 'text-emerald-400'
                      : llmStatus?.status === 'model_missing'
                      ? 'text-amber-400'
                      : 'text-rose-400'
                  }
                >
                  {llmStatus?.status === 'online' ? 'Ready' : llmStatus?.status === 'model_missing' ? 'Pull' : 'Offline'}
                </span>
              </span>
            </div>

            {/* Vector Store Chunks */}
            <div className="flex items-center justify-between p-2 rounded-lg bg-slate-800/50 border border-slate-800 text-slate-300">
              <div className="flex items-center space-x-2">
                <Database className="w-3.5 h-3.5 text-slate-400" />
                <span>FAISS Index</span>
              </div>
              <span className="font-mono text-brand-300 font-semibold">
                {ragStatus?.total_chunks_indexed ?? 0} chunks
              </span>
            </div>
          </div>

          <a
            href="http://localhost:8000/docs"
            target="_blank"
            rel="noreferrer"
            className="flex items-center justify-center space-x-1.5 py-2 text-xs text-slate-400 hover:text-slate-200 transition-colors"
          >
            <span>Interactive API Documentation</span>
            <ExternalLink className="w-3 h-3 text-slate-500" />
          </a>
        </div>
      </aside>
    </>
  );
};
