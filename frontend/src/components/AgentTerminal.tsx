import React from 'react';
import { CheckCircle2, Clock, Terminal, Bot } from 'lucide-react';
import type { TraceStep } from '../types';

interface AgentTerminalProps {
  currentStep: number;
  traces: TraceStep[];
  isRunning: boolean;
  totalTimeMs?: number;
}

export const AgentTerminal: React.FC<AgentTerminalProps> = ({
  currentStep,
  traces,
  isRunning,
  totalTimeMs,
}) => {
  const steps = [
    { num: 1, role: 'planner', label: '1. Research Planner' },
    { num: 2, role: 'analyst', label: '2. Statistical Analyst' },
    { num: 3, role: 'reporter', label: '3. Intelligence Reporter' },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {/* Visual Stepper */}
      <div className="workflow-stepper">
        {steps.map((s) => {
          const isDone = traces.some((t) => t.agent_role === s.role);
          const isCurrent = isRunning && currentStep === s.num;

          return (
            <div key={s.num} className="step-node">
              <div
                className={`step-circle ${
                  isDone ? 'completed' : isCurrent ? 'active' : ''
                }`}
              >
                {isDone ? (
                  <CheckCircle2 size={18} color="#0d9488" />
                ) : isCurrent ? (
                  <Bot size={18} color="#2563eb" className="pulsing" />
                ) : (
                  s.num
                )}
              </div>
              <span
                className="step-label"
                style={{
                  color: isDone
                    ? 'var(--aurora-emerald)'
                    : isCurrent
                    ? 'var(--aurora-cyan)'
                    : 'var(--text-muted)',
                }}
              >
                {s.label}
              </span>
            </div>
          );
        })}
      </div>

      {/* Terminal Trace Viewer */}
      <div className="terminal-console">
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: '16px',
            paddingBottom: '10px',
            borderBottom: '1px solid #e2e8f0',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#1e293b' }}>
            <Terminal size={16} color="var(--aurora-cyan)" />
            <span style={{ fontWeight: 600, fontSize: '0.9rem' }}>LangGraph Execution Audit Log</span>
          </div>
          {totalTimeMs !== undefined && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              <Clock size={13} />
              <span>{totalTimeMs} ms</span>
            </div>
          )}
        </div>

        {traces.length === 0 ? (
          <div style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '30px 0' }}>
            {isRunning ? (
              <span className="gradient-text">Orchestrating agents across StateGraph nodes...</span>
            ) : (
              'Agent trace stream idle. Enter a query to trigger autonomous research.'
            )}
          </div>
        ) : (
          traces.map((trace, idx) => (
            <div key={idx} className="trace-item">
              <div className="trace-meta">
                <span className={`trace-role ${trace.agent_role}`}>
                  {trace.agent_role}
                </span>
                <span style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>
                  Step {trace.step_number} • {trace.execution_time_ms ? `${trace.execution_time_ms}ms` : '0ms'}
                </span>
              </div>
              {trace.thought_process && (
                <div className="trace-thought">
                  <span style={{ color: 'var(--text-muted)' }}>Thought: </span>
                  {trace.thought_process}
                </div>
              )}
              {trace.action_taken && (
                <div style={{ color: 'var(--aurora-cyan)', fontSize: '0.82rem', marginBottom: '6px' }}>
                  → Action: {trace.action_taken}
                </div>
              )}
              {trace.observation_data && (
                <div className="trace-obs">
                  <strong>Telemetry:</strong> {trace.observation_data}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};
