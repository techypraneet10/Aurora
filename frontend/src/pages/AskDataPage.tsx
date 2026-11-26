import React, { useState, useEffect } from 'react';
import {
  Search,
  Sparkles,
  Terminal,
  Database,
  CheckCircle2,
  AlertCircle,
  Copy,
  Check,
  Table as TableIcon,
  Lightbulb,
  Briefcase,
  ArrowUpRight,
  HelpCircle,
  Activity,
  AlertTriangle,
  FileSpreadsheet,
  FileText,
  BrainCircuit,
  ChevronDown,
  ChevronUp,
  ChevronRight,
  Clock,
  RotateCw,
  Trash2,
  X,
  Filter,
} from 'lucide-react';
import { AuroraChartViewer } from '../components/AuroraChartViewer';
import { apiService } from '../services/api';
import { formatEntityLabel } from '../utils/entityFormatter';
import type { AgentRunResponse, HealthResponse, HistoryEntry } from '../types';

interface AskDataPageProps {
  health: HealthResponse | null;
  initialQuestion?: string;
}

interface SuggestionGroup {
  category: string;
  questions: string[];
}

const CURATED_SUGGESTIONS: SuggestionGroup[] = [
  {
    category: 'Sales',
    questions: [
      'Which product categories generate the most revenue?',
      'Which customer states generate the highest sales?',
    ],
  },
  {
    category: 'Orders',
    questions: [
      'What is the total number of orders in the database?',
      'What percentage of orders were canceled?',
    ],
  },
  {
    category: 'Customers',
    questions: [
      'What is the average customer review score?',
      'What is the average review score by product category?',
    ],
  },
  {
    category: 'Logistics',
    questions: [
      'What are the monthly order trends over time?',
      'What are the top 5 states with the highest freight cost?',
    ],
  },
];

function formatRelativeTime(isoString: string): string {
  try {
    const date = new Date(isoString);
    const now = new Date();
    const diffSec = Math.floor((now.getTime() - date.getTime()) / 1000);
    if (diffSec < 45) return 'Just now';
    if (diffSec < 90) return '1m ago';
    if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
    if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
    if (diffSec < 172800) return 'Yesterday';
    return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  } catch {
    return 'Recently';
  }
}

function getChartBadgeStyle(chartType: string): { bg: string; color: string; border: string } {
  switch (chartType?.toLowerCase()) {
    case 'bar':
      return { bg: '#EFF6FF', color: '#2563EB', border: '#BFDBFE' };
    case 'line':
      return { bg: '#ECFDF5', color: '#059669', border: '#A7F3D0' };
    case 'area':
      return { bg: '#FDF4FF', color: '#C026D3', border: '#F5D0FE' };
    case 'donut':
    case 'pie':
      return { bg: '#FFFBEB', color: '#D97706', border: '#FDE68A' };
    case 'kpi':
      return { bg: '#F5F3FF', color: '#7C3AED', border: '#DDD6FE' };
    default:
      return { bg: '#F1F5F9', color: '#475569', border: '#E2E8F0' };
  }
}

export const AskDataPage: React.FC<AskDataPageProps> = ({ health: _health, initialQuestion = '' }) => {
  const [question, setQuestion] = useState(
    initialQuestion || 'Which product categories generate the most revenue?'
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AgentRunResponse | null>(null);
  const [copied, setCopied] = useState(false);
  const [downloadingCsv, setDownloadingCsv] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [showAllSuggestions, setShowAllSuggestions] = useState(false);
  const [showWorkflowTraces, setShowWorkflowTraces] = useState(false);
  const [showSqlAndData, setShowSqlAndData] = useState(false);
  const [activePage, setActivePage] = useState(1);
  const rowsPerPage = 12;

  // History State
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [showHistoryDrawer, setShowHistoryDrawer] = useState(false);
  const [historyFilter, setHistoryFilter] = useState('');
  const [activeHistoryId, setActiveHistoryId] = useState<string | null>(null);

  // Sync initialQuestion if passed from navigation
  useEffect(() => {
    if (initialQuestion && initialQuestion.trim()) {
      setQuestion(initialQuestion);
    }
  }, [initialQuestion]);

  // Load query history on mount from localStorage with backend session fallback
  useEffect(() => {
    try {
      const stored = localStorage.getItem('aurora_query_history');
      if (stored) {
        const parsed = JSON.parse(stored);
        if (Array.isArray(parsed) && parsed.length > 0) {
          const seen = new Set<string>();
          const deduped: HistoryEntry[] = [];
          for (const item of parsed) {
            const k = (item.question || '').trim().toLowerCase();
            if (k && !seen.has(k)) {
              seen.add(k);
              deduped.push(item);
            }
          }
          setHistory(deduped);
          return;
        }
      }
    } catch (e) {
      console.warn('Failed to parse query history from localStorage:', e);
    }

    // Backend fallback if localStorage is empty
    apiService
      .getSessions(15)
      .then((sessions) => {
        if (Array.isArray(sessions) && sessions.length > 0) {
          const seen = new Set<string>();
          const backendEntries: HistoryEntry[] = [];
          for (const s of sessions) {
            const k = (s.query || '').trim().toLowerCase();
            if (k && !seen.has(k)) {
              seen.add(k);
              backendEntries.push({
                id: s.id,
                question: s.query,
                timestamp: s.created_at || new Date().toISOString(),
                chartType: 'bar',
                rowCount: 0,
                response: null as any,
              });
            }
          }
          setHistory(backendEntries);
        }
      })
      .catch((err) => {
        console.warn('Could not fetch historical sessions from backend:', err);
      });
  }, []);

  // Handle ESC key to close history drawer
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && showHistoryDrawer) {
        setShowHistoryDrawer(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [showHistoryDrawer]);

  const handleAsk = async (qToAsk?: string) => {
    const targetQ = qToAsk || question;
    if (!targetQ.trim() || loading) return;

    if (qToAsk) {
      setQuestion(qToAsk);
    }

    setLoading(true);
    setError(null);
    setActivePage(1);

    try {
      // Direct LangGraph workflow execution via /api/v1/agents/run
      const resp = await apiService.runAgentWorkflow(targetQ, 'sample_orders.csv', 500);
      setResult(resp);
      if (resp.status === 'failed' || resp.status === 'error' || resp.error) {
        setError(resp.error || 'The analysis workflow encountered an error.');
      } else {
        // Save to query history with deduplication and cap at 25
        const entryId = resp.session_id || `hist_${Date.now()}`;
        const newEntry: HistoryEntry = {
          id: entryId,
          question: targetQ,
          timestamp: new Date().toISOString(),
          chartType: resp.chart_config?.chart_type || (resp.records && resp.records.length ? 'bar' : 'kpi'),
          rowCount: resp.row_count ?? (resp.records ? resp.records.length : 0),
          response: resp,
        };
        setActiveHistoryId(entryId);
        setHistory((prev) => {
          const filtered = prev.filter(
            (h) => h.question.trim().toLowerCase() !== targetQ.trim().toLowerCase()
          );
          const updated = [newEntry, ...filtered].slice(0, 25);
          try {
            localStorage.setItem('aurora_query_history', JSON.stringify(updated));
          } catch (e) {
            console.warn('Failed to save query history to localStorage:', e);
          }
          return updated;
        });
      }
    } catch (err: any) {
      setError(err.message || 'Workflow execution failed. Please verify backend connection.');
    } finally {
      setLoading(false);
    }
  };

  const restoreFromHistory = async (entry: HistoryEntry) => {
    setActiveHistoryId(entry.id);
    setQuestion(entry.question);
    setError(null);

    // Instant zero-latency restore if response payload exists in memory
    if (entry.response && (entry.response.direct_answer || entry.response.records)) {
      setResult(entry.response);
      return;
    }

    // Backend fallback: fetch full session payload if it was seeded without response body
    setLoading(true);
    try {
      const sessionData = await apiService.getSession(entry.id);
      if (sessionData && sessionData.response && (sessionData.response.direct_answer || sessionData.response.records)) {
        setResult(sessionData.response);
        setHistory((prev) => {
          const updated = prev.map((h) => (h.id === entry.id ? { ...h, response: sessionData.response } : h));
          try {
            localStorage.setItem('aurora_query_history', JSON.stringify(updated));
          } catch (_) {}
          return updated;
        });
      } else {
        await handleAsk(entry.question);
      }
    } catch (err) {
      await handleAsk(entry.question);
    } finally {
      setLoading(false);
    }
  };

  const deleteHistoryItem = (id: string, e?: React.MouseEvent) => {
    if (e) e.stopPropagation();
    setHistory((prev) => {
      const updated = prev.filter((item) => item.id !== id);
      try {
        localStorage.setItem('aurora_query_history', JSON.stringify(updated));
      } catch (_) {}
      return updated;
    });
    if (activeHistoryId === id) {
      setActiveHistoryId(null);
    }
  };

  const clearAllHistory = () => {
    if (window.confirm('Are you sure you want to clear your entire search history?')) {
      setHistory([]);
      try {
        localStorage.removeItem('aurora_query_history');
      } catch (_) {}
      setActiveHistoryId(null);
    }
  };

  const filteredHistory = history.filter((item) =>
    item.question.toLowerCase().includes(historyFilter.toLowerCase().trim())
  );

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadCsv = async () => {
    if (!result || downloadingCsv) return;
    setDownloadingCsv(true);
    try {
      await apiService.downloadCsv(result as any, `aurora_${Date.now()}.csv`);
    } catch (err: any) {
      alert(`CSV export failed: ${err.message}`);
    } finally {
      setDownloadingCsv(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!result || downloadingPdf) return;
    setDownloadingPdf(true);
    try {
      await apiService.downloadPdfReport(result as any, `aurora_report_${Date.now()}.pdf`);
    } catch (err: any) {
      alert(`PDF report failed: ${err.message}`);
    } finally {
      setDownloadingPdf(false);
    }
  };

  const formatCellValue = (val: any, colName?: string): string => {
    if (val === null || val === undefined) return 'NULL';
    if (typeof val === 'number') {
      if (Number.isInteger(val)) return val.toLocaleString();
      return val.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 });
    }
    return formatEntityLabel(val, colName);
  };

  const totalPages = result && result.records ? Math.ceil((result.records.length || 0) / rowsPerPage) : 0;
  const paginatedRecords = result && result.records
    ? result.records.slice((activePage - 1) * rowsPerPage, activePage * rowsPerPage)
    : [];

  const groupComp = result?.statistical_summary?.group_comparisons;
  const trendAnalysis = result?.statistical_summary?.trend_analysis;

  // Flattened initial suggestions (first 4 items)
  const initialSuggestions = CURATED_SUGGESTIONS.flatMap((group) =>
    group.questions.map((q) => ({ category: group.category, question: q }))
  ).slice(0, 4);

  // Deduplicate recent entries strictly by normalized question text for rendering
  const recentEntries = React.useMemo(() => {
    const seen = new Set<string>();
    const list: HistoryEntry[] = [];
    for (const entry of history) {
      const key = (entry.question || '').trim().toLowerCase();
      if (key && !seen.has(key)) {
        seen.add(key);
        list.push(entry);
      }
      if (list.length >= 4) break;
    }
    return list;
  }, [history]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px', maxWidth: '1240px', margin: '0 auto', width: '100%', position: 'relative' }}>
      {/* 0. TOP WORKSPACE & SEARCH HISTORY HEADER */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '12px',
          paddingTop: '4px',
          paddingBottom: '2px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span style={{ fontSize: '0.78rem', color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.05em', fontWeight: 600 }}>
            Workspace:
          </span>
          <span
            style={{
              fontSize: '0.78rem',
              color: '#2563EB',
              fontWeight: 600,
              background: '#EFF6FF',
              padding: '3px 10px',
              borderRadius: '6px',
              border: '1px solid #BFDBFE',
            }}
          >
            Olist E-Commerce Analytics (1.55M rows)
          </span>
        </div>

        {/* Enterprise Light-Mode "History (N)" Button */}
        <button
          type="button"
          onClick={() => setShowHistoryDrawer(true)}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '8px',
            padding: '7px 15px',
            borderRadius: '8px',
            background: '#FFFFFF',
            color: '#0F172A',
            border: '1px solid #E2E8F0',
            fontSize: '0.82rem',
            fontWeight: 600,
            cursor: 'pointer',
            boxShadow: '0 1px 3px rgba(0, 0, 0, 0.06)',
            transition: 'all 0.15s ease',
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.borderColor = '#CBD5E1';
            e.currentTarget.style.background = '#F8FAFC';
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.borderColor = '#E2E8F0';
            e.currentTarget.style.background = '#FFFFFF';
          }}
          title="Open Search History & Saved Results drawer"
        >
          <Clock size={15} color="#2563EB" />
          <span>History</span>
          <span
            style={{
              background: '#EFF6FF',
              color: '#2563EB',
              borderRadius: '10px',
              padding: '2px 7px',
              fontSize: '0.72rem',
              fontWeight: 700,
              lineHeight: 1,
            }}
          >
            {history.length}
          </span>
        </button>
      </div>

      {/* 1. HERO TITLE & SUBTITLE */}
      <div style={{ textAlign: 'center', paddingTop: '4px', paddingBottom: '6px' }}>
        <h1
          style={{
            fontSize: '2.25rem',
            fontWeight: 700,
            letterSpacing: '-0.03em',
            marginBottom: '8px',
            color: '#0F172A',
          }}
        >
          Ask your data <span className="gradient-text">anything.</span>
        </h1>
        <p style={{ color: '#475569', fontSize: '1.05rem', margin: 0 }}>
          Turn business questions into insights with AI.
        </p>
      </div>

      {/* 2. PROMINENT SEARCH INPUT BOX */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleAsk();
          }}
        >
          <div className="hero-search-wrapper">
            <Search size={20} color="#2563EB" style={{ flexShrink: 0, opacity: 0.9 }} />
            <input
              type="text"
              className="hero-search-input"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a question about your business data..."
              disabled={loading}
            />
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexShrink: 0 }}>
              <span className="enter-hint" style={{ display: question.trim() ? 'flex' : 'none' }}>
                Press <strong>Enter ↵</strong>
              </span>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={loading || !question.trim()}
                style={{ padding: '10px 22px' }}
              >
                {loading ? (
                  <>
                    <Sparkles size={16} className="spinning" />
                    <span>Analyzing...</span>
                  </>
                ) : (
                  <>
                    <Sparkles size={16} />
                    <span>Ask AURORA</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </form>

        {/* Recent Searches Quick-Access Pills (Deduplicated) */}
        {recentEntries.length > 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', paddingTop: '2px' }}>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '5px',
                fontSize: '0.74rem',
                color: '#64748B',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
                fontWeight: 600,
              }}
            >
              <Clock size={12} color="#2563EB" />
              Recent:
            </span>
            {recentEntries.map((entry) => (
              <button
                key={entry.id}
                onClick={() => restoreFromHistory(entry)}
                disabled={loading}
                className="suggestion-chip"
                style={{
                  fontSize: '0.76rem',
                  maxWidth: '260px',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  whiteSpace: 'nowrap',
                  borderColor: activeHistoryId === entry.id ? '#2563EB' : '#E2E8F0',
                  background: activeHistoryId === entry.id ? '#EFF6FF' : '#FFFFFF',
                  color: activeHistoryId === entry.id ? '#2563EB' : '#475569',
                  fontWeight: activeHistoryId === entry.id ? 600 : 500,
                }}
                title={`Instant restore: "${entry.question}" (${entry.rowCount} rows, ${formatRelativeTime(entry.timestamp)})`}
              >
                <span>{entry.question}</span>
              </button>
            ))}
          </div>
        )}

        {/* 3. COMPACT SUGGESTIONS DIRECTLY BELOW SEARCH BAR */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <span style={{ fontSize: '0.74rem', color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.05em', fontWeight: 600 }}>
                Suggested:
              </span>
              {initialSuggestions.map((item, idx) => (
                <button
                  key={idx}
                  onClick={() => handleAsk(item.question)}
                  disabled={loading}
                  className="suggestion-chip"
                >
                  <span style={{ color: '#2563EB', fontSize: '0.72rem', fontWeight: 700 }}>
                    {item.category}:
                  </span>
                  <span>{item.question}</span>
                </button>
              ))}
            </div>

            <button
              onClick={() => setShowAllSuggestions(!showAllSuggestions)}
              style={{
                background: 'transparent',
                border: 'none',
                color: '#2563EB',
                fontSize: '0.76rem',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '4px',
                padding: '4px 6px',
                fontWeight: 600,
              }}
            >
              <span>{showAllSuggestions ? 'Show less' : 'More questions'}</span>
              {showAllSuggestions ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            </button>
          </div>

          {/* Expanded Suggestions Panel (Categorized) */}
          {showAllSuggestions && (
            <div
              className="glass-card"
              style={{
                padding: '16px 20px',
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
                gap: '14px',
                marginTop: '4px',
                background: '#FFFFFF',
                border: '1px solid #E2E8F0',
                boxShadow: '0 4px 16px rgba(15, 23, 42, 0.08)',
              }}
            >
              {CURATED_SUGGESTIONS.map((group, gIdx) => (
                <div key={gIdx} style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  <div style={{ fontSize: '0.76rem', fontWeight: 700, color: '#2563EB', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                    {group.category} Analytics
                  </div>
                  {group.questions.map((q, qIdx) => (
                    <button
                      key={qIdx}
                      onClick={() => {
                        handleAsk(q);
                        setShowAllSuggestions(false);
                      }}
                      disabled={loading}
                      style={{
                        background: 'transparent',
                        border: 'none',
                        color: '#475569',
                        fontSize: '0.8rem',
                        textAlign: 'left',
                        padding: '4px 0',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '6px',
                      }}
                      onMouseEnter={(e) => (e.currentTarget.style.color = '#2563EB')}
                      onMouseLeave={(e) => (e.currentTarget.style.color = '#475569')}
                    >
                      <ChevronRight size={12} color="#94A3B8" />
                      <span>{q}</span>
                    </button>
                  ))}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Error Callout */}
      {error && (
        <div
          className="glass-card"
          style={{
            borderColor: '#FECACA',
            background: '#FEF2F2',
            color: '#DC2626',
            display: 'flex',
            alignItems: 'center',
            gap: '12px',
            padding: '16px 20px',
          }}
        >
          <AlertCircle size={20} />
          <span style={{ fontSize: '0.9rem', fontWeight: 500 }}>{error}</span>
        </div>
      )}

      {/* 4. RESULTS DASHBOARD — CARD-BASED DESIGN */}
      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          {/* Action & Telemetry Toolbar */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '12px',
              padding: '4px 2px',
            }}
          >
            {/* Status & Latency Badges */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '0.8rem', color: '#475569' }}>
              <div
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '6px',
                  backgroundColor: '#ECFDF5',
                  color: '#047857',
                  border: '1px solid #A7F3D0',
                  padding: '3px 9px',
                  borderRadius: '999px',
                  fontWeight: 600,
                }}
              >
                <CheckCircle2 size={14} />
                <span>Analysis Complete</span>
              </div>
              <span style={{ color: '#CBD5E1' }}>•</span>
              <span>
                <strong style={{ color: '#0F172A' }}>{result.row_count || 0}</strong> {result.row_count === 1 ? 'row' : 'rows'}
              </span>
              <span style={{ color: '#CBD5E1' }}>•</span>
              <span>
                Latency: <strong style={{ color: '#0F172A' }}>{result.total_execution_time_ms || result.total_time_ms || 0} ms</strong>
              </span>
            </div>

            {/* Quick Actions (Exports & Collapsible Detail Toggles) */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <button
                onClick={handleDownloadCsv}
                disabled={downloadingCsv}
                className="btn btn-secondary"
                style={{ padding: '6px 12px', fontSize: '0.78rem' }}
                title="Export results in CSV format"
              >
                <FileSpreadsheet size={13} color="#059669" />
                <span>{downloadingCsv ? 'Exporting...' : 'Export CSV'}</span>
              </button>

              <button
                onClick={handleDownloadPdf}
                disabled={downloadingPdf}
                className="btn btn-secondary"
                style={{ padding: '6px 12px', fontSize: '0.78rem' }}
                title="Download formatted executive PDF report"
              >
                <FileText size={13} color="#2563EB" />
                <span>{downloadingPdf ? 'Generating...' : 'PDF Report'}</span>
              </button>

              <button
                onClick={() => setShowWorkflowTraces(!showWorkflowTraces)}
                className={`btn ${showWorkflowTraces ? 'btn-primary' : 'btn-secondary'}`}
                style={{ padding: '6px 12px', fontSize: '0.78rem' }}
                title="Toggle LangGraph multi-agent orchestration telemetry"
              >
                <BrainCircuit size={13} />
                <span>Agent Workflow</span>
                {showWorkflowTraces ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
              </button>

              <button
                onClick={() => setShowSqlAndData(!showSqlAndData)}
                className={`btn ${showSqlAndData ? 'btn-primary' : 'btn-secondary'}`}
                style={{ padding: '6px 12px', fontSize: '0.78rem' }}
                title="Toggle SQL viewer and raw data table"
              >
                <TableIcon size={13} />
                <span>SQL & Data</span>
                {showSqlAndData ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
              </button>
            </div>
          </div>

          {/* 4A. CARD 1: DIRECT ANSWER (PROMINENT FULL-WIDTH HIGHLIGHTED CARD) */}
          {result.direct_answer && (
            <div
              className="glass-card"
              style={{
                padding: '22px 26px',
                background: 'linear-gradient(135deg, #EFF6FF 0%, #FFFFFF 100%)',
                borderColor: '#BFDBFE',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '10px' }}>
                <Sparkles size={16} color="#2563EB" />
                <span style={{ fontSize: '0.78rem', fontWeight: 700, color: '#2563EB', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                  Direct Answer
                </span>
              </div>
              <div
                style={{
                  fontSize: '1.08rem',
                  fontWeight: 600,
                  lineHeight: 1.6,
                  color: '#0F172A',
                  letterSpacing: '-0.01em',
                }}
              >
                {result.direct_answer}
              </div>
            </div>
          )}

          {/* 4B. CARD 2: KEY METRICS (2-3 KPI CARDS IN A RESPONSIVE ROW) */}
          {(groupComp || trendAnalysis) && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
              {groupComp?.top_contributor && (
                <div className="glass-card" style={{ padding: '18px 20px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
                  <div style={{ fontSize: '0.75rem', color: '#64748B', textTransform: 'uppercase', fontWeight: 600, letterSpacing: '0.04em' }}>
                    Top Contributor
                  </div>
                  <div style={{ fontSize: '1.3rem', fontWeight: 700, color: '#2563EB', marginTop: '6px', fontVariantNumeric: 'tabular-nums' }}>
                    {formatEntityLabel(groupComp.top_contributor.category)}
                  </div>
                  <div style={{ fontSize: '0.82rem', color: '#475569', marginTop: '3px' }}>
                    {formatCellValue(groupComp.top_contributor.value)} ({groupComp.top_contributor.share_pct}% share)
                  </div>
                </div>
              )}

              {groupComp?.top_3_share_pct && (
                <div className="glass-card" style={{ padding: '18px 20px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
                  <div style={{ fontSize: '0.75rem', color: '#64748B', textTransform: 'uppercase', fontWeight: 600, letterSpacing: '0.04em' }}>
                    Top 3 Concentration (Pareto)
                  </div>
                  <div style={{ fontSize: '1.3rem', fontWeight: 700, color: '#4F46E5', marginTop: '6px', fontVariantNumeric: 'tabular-nums' }}>
                    {groupComp.top_3_share_pct}%
                  </div>
                  <div style={{ fontSize: '0.82rem', color: '#475569', marginTop: '3px' }}>
                    Top-to-second ratio: {groupComp.top_to_second_ratio}x
                  </div>
                </div>
              )}

              {trendAnalysis?.peak_period && (
                <div className="glass-card" style={{ padding: '18px 20px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
                  <div style={{ fontSize: '0.75rem', color: '#64748B', textTransform: 'uppercase', fontWeight: 600, letterSpacing: '0.04em' }}>
                    Peak Period
                  </div>
                  <div style={{ fontSize: '1.3rem', fontWeight: 700, color: '#0D9488', marginTop: '6px', fontVariantNumeric: 'tabular-nums' }}>
                    {trendAnalysis.peak_period}
                  </div>
                  <div style={{ fontSize: '0.82rem', color: '#475569', marginTop: '3px' }}>
                    Volume: {formatCellValue(trendAnalysis.peak_value)} ({trendAnalysis.trend_direction})
                  </div>
                </div>
              )}
            </div>
          )}

          {/* 4C. CARD 3: INTERACTIVE VISUALIZATION (FULL WIDTH CARD WITH CHART SWITCHING) */}
          {result.chart_config && result.chart_config.chart_type !== 'none' && (
            <AuroraChartViewer config={result.chart_config} />
          )}

          {/* 4D. CARDS 4-7: 2-COLUMN GRID FOR INSIGHT CARDS ON DESKTOP */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(380px, 1fr))', gap: '18px' }}>
            {/* Card 4: Empirical Data Insights */}
            {result.key_insights && result.key_insights.length > 0 && (
              <div className="glass-card" style={{ padding: '20px 24px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '9px', marginBottom: '14px' }}>
                  <Lightbulb size={16} color="#D97706" />
                  <h3 style={{ fontSize: '0.94rem', fontWeight: 600, margin: 0, color: '#0F172A' }}>Empirical Data Insights</h3>
                </div>
                <ul style={{ margin: 0, paddingLeft: '18px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  {result.key_insights.map((ins, i) => (
                    <li key={i} style={{ fontSize: '0.88rem', color: '#0F172A', lineHeight: 1.6 }}>
                      {ins}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Card 5: Strategic Implications */}
            {result.business_implications && result.business_implications.length > 0 && (
              <div className="glass-card" style={{ padding: '20px 24px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '9px', marginBottom: '14px' }}>
                  <Briefcase size={16} color="#4F46E5" />
                  <h3 style={{ fontSize: '0.94rem', fontWeight: 600, margin: 0, color: '#0F172A' }}>Strategic Implications</h3>
                </div>
                <ul style={{ margin: 0, paddingLeft: '18px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  {result.business_implications.map((imp, i) => (
                    <li key={i} style={{ fontSize: '0.88rem', color: '#0F172A', lineHeight: 1.6 }}>
                      {imp}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Card 6: Trajectory & Patterns (Only if provided) */}
            {result.trends_and_patterns && (
              <div className="glass-card" style={{ padding: '20px 24px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '9px', marginBottom: '10px' }}>
                  <Activity size={16} color="#2563EB" />
                  <h3 style={{ fontSize: '0.94rem', fontWeight: 600, margin: 0, color: '#0F172A' }}>Trajectory & Patterns</h3>
                </div>
                <div style={{ fontSize: '0.88rem', color: '#334155', lineHeight: 1.6 }}>
                  {result.trends_and_patterns}
                </div>
              </div>
            )}

            {/* Card 7: Detected Outliers & Anomalies (Only if provided) */}
            {result.anomalies && result.anomalies.length > 0 && (
              <div className="glass-card" style={{ padding: '20px 24px', background: '#FFFBEB', borderColor: '#FDE68A' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '9px', marginBottom: '10px', color: '#B45309' }}>
                  <AlertTriangle size={16} />
                  <h3 style={{ fontSize: '0.94rem', fontWeight: 600, margin: 0 }}>Detected Outliers & Anomalies</h3>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                  {result.anomalies.map((anom, i) => (
                    <div key={i} style={{ fontSize: '0.86rem', color: '#92400E', display: 'flex', alignItems: 'flex-start', gap: '8px', lineHeight: 1.5 }}>
                      <span style={{ color: '#D97706', marginTop: '2px' }}>•</span>
                      <span>{typeof anom === 'string' ? anom : (anom as any).description || JSON.stringify(anom)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* 4E. CARD 8: SUGGESTED FOLLOW-UP ANALYSES */}
          {result.suggested_questions && result.suggested_questions.length > 0 && (
            <div className="glass-card" style={{ padding: '18px 22px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px' }}>
                <HelpCircle size={15} color="#2563EB" />
                <span style={{ fontSize: '0.78rem', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.04em', color: '#64748B' }}>
                  Suggested Follow-Up Analyses
                </span>
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                {result.suggested_questions.map((sq, i) => (
                  <button
                    key={i}
                    onClick={() => handleAsk(sq)}
                    disabled={loading}
                    className="suggestion-chip"
                    style={{ fontSize: '0.82rem', padding: '6px 14px' }}
                  >
                    <span>{sq}</span>
                    <ArrowUpRight size={13} color="#2563EB" />
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* 5. COLLAPSIBLE TECHNICAL SECTION: LANGGRAPH EXECUTION TRACES */}
          {showWorkflowTraces && result.traces && result.traces.length > 0 && (
            <div className="glass-card" style={{ padding: '20px 24px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '16px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <BrainCircuit size={17} color="#2563EB" />
                  <span style={{ fontSize: '0.9rem', fontWeight: 600, color: '#0F172A' }}>
                    LangGraph Multi-Agent Orchestration ({result.traces.length} Nodes)
                  </span>
                </div>
                <span style={{ fontSize: '0.76rem', color: '#047857', fontWeight: 600, background: '#ECFDF5', padding: '2px 8px', borderRadius: '4px', border: '1px solid #A7F3D0' }}>
                  All Nodes Finished • {result.total_execution_time_ms || 0} ms
                </span>
              </div>

              {/* Node Breadcrumbs */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '8px', marginBottom: '16px' }}>
                {result.traces.map((trace, idx) => (
                  <div
                    key={idx}
                    style={{
                      background: '#F8FAFC',
                      border: '1px solid #E2E8F0',
                      borderRadius: '8px',
                      padding: '10px 12px',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: '#2563EB', fontWeight: 600 }}>
                      <span>Step {trace.step_number}</span>
                      <span style={{ color: '#64748B' }}>
                        {trace.execution_time_ms ? `${Math.round(trace.execution_time_ms)}ms` : '<1ms'}
                      </span>
                    </div>
                    <div style={{ fontWeight: 600, fontSize: '0.82rem', color: '#0F172A', textTransform: 'capitalize', marginTop: '2px' }}>
                      {trace.agent_role.replace(/_/g, ' ')}
                    </div>
                  </div>
                ))}
              </div>

              {/* Planner Hypothesis Strategy */}
              {result.plan && result.plan.length > 0 && (
                <div style={{ marginBottom: '16px' }}>
                  <div style={{ fontSize: '0.76rem', fontWeight: 600, color: '#64748B', textTransform: 'uppercase', marginBottom: '6px' }}>
                    Planner Research Plan:
                  </div>
                  <ul style={{ margin: 0, paddingLeft: '18px', fontSize: '0.82rem', color: '#475569', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    {result.plan.map((p, i) => (
                      <li key={i}>{p}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Step Logs */}
              <div>
                <div style={{ fontSize: '0.76rem', fontWeight: 600, color: '#64748B', textTransform: 'uppercase', marginBottom: '6px' }}>
                  Detailed Agent Thought Traces:
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  {result.traces.map((trace, i) => (
                    <div key={i} style={{ padding: '8px 12px', background: '#F8FAFC', borderRadius: '6px', fontSize: '0.78rem', border: '1px solid #E2E8F0' }}>
                      <span style={{ color: '#2563EB', fontWeight: 600 }}>{trace.agent_role.toUpperCase()}: </span>
                      <span style={{ color: '#334155' }}>{trace.thought_process}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* 5B. COLLAPSIBLE TECHNICAL SECTION: SQL VIEWER & RAW DATA TABLE */}
          {showSqlAndData && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              {/* Generated SQL Viewer */}
              {result.generated_sql && (
                <div className="glass-card" style={{ padding: '18px 22px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <Terminal size={15} color="#2563EB" />
                      <span style={{ fontWeight: 600, fontSize: '0.86rem', color: '#0F172A' }}>Executed SQLite SQL Query</span>
                    </div>
                    <button
                      onClick={() => copyToClipboard(result.generated_sql || '')}
                      className="btn btn-secondary"
                      style={{ padding: '4px 10px', fontSize: '0.74rem' }}
                    >
                      {copied ? <Check size={12} color="#059669" /> : <Copy size={12} />}
                      <span>{copied ? 'Copied' : 'Copy SQL'}</span>
                    </button>
                  </div>

                  <pre
                    style={{
                      background: '#F8FAFC',
                      padding: '14px',
                      borderRadius: '8px',
                      fontSize: '0.84rem',
                      fontFamily: 'var(--font-mono)',
                      color: '#0F172A',
                      overflowX: 'auto',
                      lineHeight: 1.5,
                      border: '1px solid #E2E8F0',
                      margin: 0,
                    }}
                  >
                    {result.generated_sql}
                  </pre>
                </div>
              )}

              {/* Records Table or Empty State */}
              {result.records && result.records.length > 0 ? (
                <div className="glass-card" style={{ padding: '18px 22px', background: '#FFFFFF', border: '1px solid #E2E8F0' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px', flexWrap: 'wrap', gap: '8px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <TableIcon size={16} color="#2563EB" />
                      <span style={{ fontWeight: 600, fontSize: '0.88rem', color: '#0F172A' }}>Query Results Table</span>
                      <span style={{ fontSize: '0.76rem', color: '#64748B' }}>
                        (Showing {(activePage - 1) * rowsPerPage + 1} - {Math.min(activePage * rowsPerPage, result.records.length)} of {result.records.length})
                      </span>
                    </div>

                    {totalPages > 1 && (
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <button
                          onClick={() => setActivePage((p) => Math.max(1, p - 1))}
                          disabled={activePage === 1}
                          className="btn btn-secondary"
                          style={{ padding: '3px 8px', fontSize: '0.74rem' }}
                        >
                          Prev
                        </button>
                        <span style={{ fontSize: '0.76rem', color: '#475569' }}>
                          Page {activePage} of {totalPages}
                        </span>
                        <button
                          onClick={() => setActivePage((p) => Math.min(totalPages, p + 1))}
                          disabled={activePage === totalPages}
                          className="btn btn-secondary"
                          style={{ padding: '3px 8px', fontSize: '0.74rem' }}
                        >
                          Next
                        </button>
                      </div>
                    )}
                  </div>

                  <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
                      <thead>
                        <tr style={{ borderBottom: '1px solid #E2E8F0', background: '#F8FAFC', textAlign: 'left' }}>
                          <th style={{ padding: '8px 10px', color: '#64748B', width: '36px' }}>#</th>
                          {result.columns && result.columns.map((col) => (
                            <th key={col} style={{ padding: '8px 10px', color: '#475569', fontWeight: 600 }}>
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {paginatedRecords.map((row, rowIdx) => (
                          <tr key={rowIdx} style={{ borderBottom: '1px solid #F1F5F9' }}>
                            <td style={{ padding: '8px 10px', color: '#64748B', fontSize: '0.74rem' }}>
                              {(activePage - 1) * rowsPerPage + rowIdx + 1}
                            </td>
                            {result.columns && result.columns.map((col) => (
                              <td key={col} style={{ padding: '8px 10px', color: '#0F172A', fontFamily: typeof row[col] === 'number' ? 'monospace' : 'inherit' }}>
                                {formatCellValue(row[col], col)}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : (
                <div className="glass-card" style={{ padding: '28px 20px', textAlign: 'center', borderColor: '#E2E8F0', background: '#F8FAFC' }}>
                  <Database size={30} color="#2563EB" style={{ marginBottom: '8px', opacity: 0.8 }} />
                  <div style={{ fontWeight: 600, fontSize: '0.94rem', marginBottom: '4px', color: '#0F172A' }}>Zero Matching Records</div>
                  <div style={{ color: '#475569', fontSize: '0.82rem', maxWidth: '460px', margin: '0 auto', lineHeight: 1.5 }}>
                    The SQL query completed execution safely with 0 matching records in the Olist database.
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* 6. ENTERPRISE LIGHT-MODE SEARCH HISTORY & SAVED RESULTS DRAWER */}
      {showHistoryDrawer && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Query History & Saved Results"
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(15, 23, 42, 0.45)',
            backdropFilter: 'blur(3px)',
            zIndex: 9998,
            transition: 'opacity 0.2s ease',
          }}
          onClick={() => setShowHistoryDrawer(false)}
        />
      )}

      <div
        style={{
          position: 'fixed',
          top: 0,
          right: 0,
          bottom: 0,
          width: '100%',
          maxWidth: '460px',
          backgroundColor: '#FFFFFF',
          boxShadow: '-8px 0 36px rgba(15, 23, 42, 0.2)',
          zIndex: 9999,
          display: 'flex',
          flexDirection: 'column',
          transform: showHistoryDrawer ? 'translateX(0)' : 'translateX(100%)',
          transition: 'transform 0.28s cubic-bezier(0.16, 1, 0.3, 1)',
          borderLeft: '1px solid #E2E8F0',
          color: '#0F172A',
          visibility: showHistoryDrawer ? 'visible' : 'hidden',
        }}
      >
        {/* Drawer Header */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '18px 20px',
            borderBottom: '1px solid #E2E8F0',
            backgroundColor: '#FFFFFF',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div
              style={{
                width: '32px',
                height: '32px',
                borderRadius: '8px',
                backgroundColor: '#EFF6FF',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#2563EB',
              }}
            >
              <Clock size={17} />
            </div>
            <div>
              <div style={{ fontSize: '1rem', fontWeight: 700, color: '#0F172A', lineHeight: 1.2 }}>
                Search History
              </div>
              <div style={{ fontSize: '0.74rem', color: '#64748B', marginTop: '2px' }}>
                Instant restore of past results & charts
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <span
              style={{
                fontSize: '0.72rem',
                fontWeight: 600,
                color: '#475569',
                backgroundColor: '#F1F5F9',
                padding: '3px 8px',
                borderRadius: '12px',
                border: '1px solid #E2E8F0',
              }}
            >
              {history.length} {history.length === 1 ? 'query' : 'queries'}
            </span>
            <button
              type="button"
              onClick={() => setShowHistoryDrawer(false)}
              style={{
                background: 'transparent',
                border: 'none',
                cursor: 'pointer',
                color: '#64748B',
                padding: '6px',
                borderRadius: '6px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                transition: 'background-color 0.15s ease',
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.backgroundColor = '#F1F5F9';
                e.currentTarget.style.color = '#0F172A';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.backgroundColor = 'transparent';
                e.currentTarget.style.color = '#64748B';
              }}
              title="Close drawer (Esc)"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        {/* Search & Filter Toolbar */}
        <div
          style={{
            padding: '14px 20px',
            backgroundColor: '#F8FAFC',
            borderBottom: '1px solid #E2E8F0',
            display: 'flex',
            flexDirection: 'column',
            gap: '10px',
          }}
        >
          <div style={{ position: 'relative', width: '100%' }}>
            <Filter
              size={14}
              color="#94A3B8"
              style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)' }}
            />
            <input
              type="text"
              placeholder="Filter past questions..."
              value={historyFilter}
              onChange={(e) => setHistoryFilter(e.target.value)}
              style={{
                width: '100%',
                padding: '8px 30px 8px 32px',
                borderRadius: '6px',
                border: '1px solid #CBD5E1',
                backgroundColor: '#FFFFFF',
                fontSize: '0.84rem',
                color: '#0F172A',
                outline: 'none',
                boxSizing: 'border-box',
              }}
            />
            {historyFilter && (
              <button
                type="button"
                onClick={() => setHistoryFilter('')}
                style={{
                  position: 'absolute',
                  right: '8px',
                  top: '50%',
                  transform: 'translateY(-50%)',
                  background: 'transparent',
                  border: 'none',
                  cursor: 'pointer',
                  padding: '2px',
                  color: '#94A3B8',
                }}
              >
                <X size={14} />
              </button>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontSize: '0.74rem', color: '#64748B' }}>
              Showing {filteredHistory.length} of {history.length} items
            </span>
            {history.length > 0 && (
              <button
                type="button"
                onClick={clearAllHistory}
                style={{
                  background: 'transparent',
                  border: 'none',
                  color: '#DC2626',
                  fontSize: '0.74rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                  padding: '2px 4px',
                  borderRadius: '4px',
                }}
                onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = '#FEE2E2')}
                onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = 'transparent')}
                title="Clear all saved history"
              >
                <Trash2 size={12} />
                <span>Clear history</span>
              </button>
            )}
          </div>
        </div>

        {/* History Items Scroll List */}
        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            padding: '16px 20px',
            display: 'flex',
            flexDirection: 'column',
            gap: '10px',
            backgroundColor: '#FFFFFF',
          }}
        >
          {filteredHistory.length === 0 ? (
            <div
              style={{
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                padding: '48px 16px',
                textAlign: 'center',
                color: '#94A3B8',
                gap: '10px',
              }}
            >
              <Clock size={36} color="#CBD5E1" />
              <div style={{ fontSize: '0.9rem', fontWeight: 600, color: '#475569' }}>
                {historyFilter ? 'No matching queries found' : 'No queries saved yet'}
              </div>
              <div style={{ fontSize: '0.78rem', color: '#64748B', maxWidth: '280px', lineHeight: 1.5 }}>
                {historyFilter
                  ? `Try clearing your filter "${historyFilter}" to view all queries.`
                  : 'Ask any business question above and your generated insights, SQL query, and charts will appear here for instant 1-click restore.'}
              </div>
            </div>
          ) : (
            filteredHistory.map((item) => {
              const isActive = activeHistoryId === item.id;
              const badgeStyle = getChartBadgeStyle(item.chartType);

              return (
                <div
                  key={item.id}
                  onClick={() => {
                    restoreFromHistory(item);
                    setShowHistoryDrawer(false);
                  }}
                  style={{
                    backgroundColor: isActive ? '#EFF6FF' : '#FFFFFF',
                    border: isActive ? '1px solid #2563EB' : '1px solid #E2E8F0',
                    borderRadius: '8px',
                    padding: '12px 14px',
                    cursor: 'pointer',
                    boxShadow: isActive ? '0 2px 6px rgba(37, 99, 235, 0.12)' : '0 1px 2px rgba(0, 0, 0, 0.04)',
                    transition: 'all 0.15s ease',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '9px',
                  }}
                  onMouseEnter={(e) => {
                    if (!isActive) {
                      e.currentTarget.style.backgroundColor = '#F8FAFC';
                      e.currentTarget.style.borderColor = '#93C5FD';
                    }
                  }}
                  onMouseLeave={(e) => {
                    if (!isActive) {
                      e.currentTarget.style.backgroundColor = '#FFFFFF';
                      e.currentTarget.style.borderColor = '#E2E8F0';
                    }
                  }}
                >
                  {/* Top Question Row */}
                  <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '8px' }}>
                    <span
                      style={{
                        fontSize: '0.86rem',
                        fontWeight: 600,
                        color: '#0F172A',
                        lineHeight: 1.45,
                        flex: 1,
                      }}
                    >
                      {item.question}
                    </span>
                    {isActive && (
                      <span
                        style={{
                          fontSize: '0.68rem',
                          fontWeight: 700,
                          backgroundColor: '#2563EB',
                          color: '#FFFFFF',
                          padding: '1px 6px',
                          borderRadius: '4px',
                          flexShrink: 0,
                          letterSpacing: '0.02em',
                        }}
                      >
                        ACTIVE
                      </span>
                    )}
                  </div>

                  {/* Metadata Badges & Actions */}
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      flexWrap: 'wrap',
                      gap: '6px',
                      paddingTop: '2px',
                    }}
                  >
                    {/* Pills */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                      <span
                        style={{
                          fontSize: '0.7rem',
                          color: '#64748B',
                          backgroundColor: '#F1F5F9',
                          border: '1px solid #E2E8F0',
                          padding: '2px 7px',
                          borderRadius: '4px',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '4px',
                        }}
                      >
                        <Clock size={10} color="#64748B" />
                        {formatRelativeTime(item.timestamp)}
                      </span>

                      <span
                        style={{
                          fontSize: '0.7rem',
                          fontWeight: 600,
                          backgroundColor: '#ECFDF5',
                          color: '#059669',
                          border: '1px solid #A7F3D0',
                          padding: '2px 7px',
                          borderRadius: '4px',
                        }}
                      >
                        {item.rowCount} {item.rowCount === 1 ? 'row' : 'rows'}
                      </span>

                      <span
                        style={{
                          fontSize: '0.7rem',
                          fontWeight: 600,
                          backgroundColor: badgeStyle.bg,
                          color: badgeStyle.color,
                          border: `1px solid ${badgeStyle.border}`,
                          padding: '2px 7px',
                          borderRadius: '4px',
                          textTransform: 'uppercase',
                        }}
                      >
                        {item.chartType || 'BAR'}
                      </span>
                    </div>

                    {/* Quick Action Buttons */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleAsk(item.question);
                          setShowHistoryDrawer(false);
                        }}
                        style={{
                          background: 'transparent',
                          border: 'none',
                          cursor: 'pointer',
                          color: '#2563EB',
                          padding: '4px 6px',
                          borderRadius: '4px',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '3px',
                          fontSize: '0.72rem',
                          fontWeight: 600,
                        }}
                        onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = '#EFF6FF')}
                        onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = 'transparent')}
                        title="Re-run live query and refresh results"
                      >
                        <RotateCw size={12} />
                        <span>Re-run</span>
                      </button>

                      <button
                        type="button"
                        onClick={(e) => deleteHistoryItem(item.id, e)}
                        style={{
                          background: 'transparent',
                          border: 'none',
                          cursor: 'pointer',
                          color: '#94A3B8',
                          padding: '4px',
                          borderRadius: '4px',
                          display: 'flex',
                          alignItems: 'center',
                        }}
                        onMouseEnter={(e) => {
                          e.currentTarget.style.backgroundColor = '#FEE2E2';
                          e.currentTarget.style.color = '#DC2626';
                        }}
                        onMouseLeave={(e) => {
                          e.currentTarget.style.backgroundColor = 'transparent';
                          e.currentTarget.style.color = '#94A3B8';
                        }}
                        title="Remove from history"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Drawer Footer */}
        <div
          style={{
            padding: '12px 20px',
            backgroundColor: '#F8FAFC',
            borderTop: '1px solid #E2E8F0',
            fontSize: '0.74rem',
            color: '#64748B',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
          }}
        >
          <Sparkles size={14} color="#2563EB" style={{ flexShrink: 0 }} />
          <span>Click any query to instantly restore charts, metrics, and SQL with zero latency.</span>
        </div>
      </div>
    </div>
  );
};
