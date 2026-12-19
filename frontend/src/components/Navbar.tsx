import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { FileText, ExternalLink, RefreshCw } from 'lucide-react';
import { api } from '../services/api';
import { HealthResponse } from '../types';

export const Navbar: React.FC = () => {
  const location = useLocation();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [isOnline, setIsOnline] = useState<boolean | null>(null);

  const checkBackendHealth = async () => {
    setLoading(true);
    try {
      const data = await api.getHealth();
      setHealth(data);
      setIsOnline(true);
    } catch (err) {
      setHealth(null);
      setIsOnline(false);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    checkBackendHealth();
    const interval = setInterval(checkBackendHealth, 15000);
    return () => clearInterval(interval);
  }, []);

  return (
    <header className="sticky top-0 z-50 bg-white/95 backdrop-blur border-b border-slate-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          {/* Logo & Navigation */}
          <div className="flex items-center space-x-8">
            <Link to="/" className="flex items-center space-x-3 group">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-brand-600 to-indigo-500 flex items-center justify-center text-white shadow-md shadow-brand-500/20 group-hover:scale-105 transition-transform">
                <FileText className="w-5 h-5" />
              </div>
              <div>
                <span className="text-xl font-bold tracking-tight text-slate-900 group-hover:text-brand-600 transition-colors">
                  PaperMind<span className="text-brand-600"> AI</span>
                </span>
                <span className="block text-[11px] font-medium text-slate-400 -mt-1">
                  Research Document Intelligence
                </span>
              </div>
            </Link>

            <nav className="hidden md:flex items-center space-x-1">
              <Link
                to="/"
                className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                  location.pathname === '/'
                    ? 'bg-slate-100 text-slate-900 font-semibold'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
                }`}
              >
                Documents
              </Link>
              <a
                href="http://localhost:8000/docs"
                target="_blank"
                rel="noreferrer"
                className="px-3 py-1.5 rounded-lg text-sm font-medium text-slate-600 hover:text-slate-900 hover:bg-slate-50 transition-colors inline-flex items-center space-x-1"
              >
                <span>API Docs</span>
                <ExternalLink className="w-3.5 h-3.5 text-slate-400" />
              </a>
            </nav>
          </div>

          {/* Backend Status Indicator */}
          <div className="flex items-center space-x-3">
            <button
              onClick={checkBackendHealth}
              disabled={loading}
              title="Click to re-verify backend health"
              className="inline-flex items-center space-x-2 px-3 py-1.5 rounded-full text-xs font-medium border transition-all hover:bg-slate-50 disabled:opacity-70"
            >
              <span className="relative flex h-2.5 w-2.5">
                {isOnline === true && (
                  <>
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                    <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-emerald-500"></span>
                  </>
                )}
                {isOnline === false && (
                  <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-rose-500"></span>
                )}
                {isOnline === null && (
                  <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-amber-400"></span>
                )}
              </span>
              <span className={isOnline ? 'text-emerald-700' : isOnline === false ? 'text-rose-700' : 'text-slate-600'}>
                {loading
                  ? 'Checking...'
                  : isOnline
                  ? `Backend Live (v${health?.version || '1.0'})`
                  : 'Backend Offline'}
              </span>
              <RefreshCw className={`w-3 h-3 text-slate-400 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>
      </div>
    </header>
  );
};
