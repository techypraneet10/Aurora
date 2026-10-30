import React, { useState } from 'react';
import { Send, Sparkles, AlertCircle, CheckCircle2, Terminal } from 'lucide-react';
import { AgentTerminal } from '../components/AgentTerminal';
import { ReportViewer } from '../components/ReportViewer';
import { apiService } from '../services/api';
import type { AgentRunResponse, HealthResponse } from '../types';

interface AgentWorkflowProps {
  health: HealthResponse | null;
  initialQuery?: string;
}

export const AgentWorkflow: React.FC<AgentWorkflowProps> = ({ health, initialQuery = '' }) => {
  const [query, setQuery] = useState(
    initialQuery ||
      'How does logistics transit duration affect customer review score across different states?'
  );
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AgentRunResponse | null>(null);

  const isGeminiReady = health?.gemini?.configured;

  const handleRunWorkflow = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!query.trim() || isRunning) return;

    setIsRunning(true);
    setError(null);

    try {
      const data = await apiService.runAgentWorkflow(query, 'sample_orders.csv');
      setResult(data);
    } catch (err: any) {
      setError(err.message || 'Workflow execution failed.');
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Informational Banner */}
      {!isGeminiReady && (
        <div
          className="glass-card"
          style={{
            borderColor: 'rgba(246, 211, 101, 0.3)',
            background: 'rgba(246, 211, 101, 0.05)',
            display: 'flex',
            alignItems: 'center',
            gap: '14px',
          }}
        >
          <AlertCircle size={22} color="var(--aurora-amber)" />
          <div>
            <div style={{ fontWeight: 600, color: 'var(--aurora-amber)', marginBottom: 2 }}>
              Deterministic Empirical Analysis Mode Active
            </div>
            <div style={{ fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
              GEMINI_API_KEY is not yet configured in <code>backend/.env</code>. The multi-agent workflow
              will execute full empirical calculations using Pandas and Scikit-Learn.
              To activate live Google Gemini generative reasoning, provide your key in <code>backend/.env</code>.
            </div>
          </div>
        </div>
      )}

      {/* Query Formulation Input Box */}
      <div className="glass-card">
        <form onSubmit={handleRunWorkflow} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Terminal size={17} color="var(--aurora-cyan)" />
              <label style={{ fontWeight: 600, fontSize: '0.95rem' }}>
                Formulate Business Intelligence Research Question
              </label>
            </div>
            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
              Target Dataset: <code>sample_orders.csv</code>
            </span>
          </div>

          <div style={{ display: 'flex', gap: '12px' }}>
            <input
              type="text"
              className="input-field"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. What is the impact of freight cost on order value and customer review rating?"
              disabled={isRunning}
            />
            <button
              type="submit"
              className="btn btn-primary"
              disabled={isRunning || !query.trim()}
              style={{ padding: '0 24px', flexShrink: 0 }}
            >
              {isRunning ? (
                <>
                  <Sparkles size={16} className="spinning" />
                  <span>Executing...</span>
                </>
              ) : (
                <>
                  <Send size={15} />
                  <span>Execute Research</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>

      {/* Error Notice */}
      {error && (
        <div
          className="glass-card"
          style={{
            borderColor: 'rgba(255, 88, 88, 0.4)',
            background: 'rgba(255, 88, 88, 0.08)',
            color: 'var(--aurora-coral)',
            display: 'flex',
            alignItems: 'center',
            gap: '12px',
          }}
        >
          <AlertCircle size={20} />
          <span>{error}</span>
        </div>
      )}

      {/* Execution Monitor and Traces */}
      <div className="glass-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
          <div>
            <h3 style={{ fontSize: '1.1rem' }}>LangGraph StateGraph Execution Monitor</h3>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Orchestrated nodes: Planner → Analyst → Reporter
            </span>
          </div>
          {result && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: 'var(--aurora-emerald)', fontSize: '0.85rem' }}>
              <CheckCircle2 size={16} />
              <span>Execution Complete ({result.total_execution_time_ms} ms)</span>
            </div>
          )}
        </div>

        <AgentTerminal
          currentStep={isRunning ? 2 : result ? 3 : 0}
          traces={result?.traces || []}
          isRunning={isRunning}
          totalTimeMs={result?.total_execution_time_ms}
        />
      </div>

      {/* Executive Report Display */}
      {result?.report_markdown && (
        <ReportViewer
          markdown={result.report_markdown}
          geminiUsed={result.gemini_used}
          totalTimeMs={result.total_execution_time_ms}
        />
      )}
    </div>
  );
};
