import React, { useState } from 'react';
import { Copy, Check, FileText } from 'lucide-react';

interface ReportViewerProps {
  markdown: string;
  geminiUsed: boolean;
  totalTimeMs?: number;
}

export const ReportViewer: React.FC<ReportViewerProps> = ({
  markdown,
  geminiUsed,
  totalTimeMs,
}) => {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(markdown);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  // Basic markdown rendering to HTML lines
  const renderFormattedMarkdown = (text: string) => {
    const lines = text.split('\n');
    return lines.map((line, idx) => {
      if (line.startsWith('# ')) {
        return <h1 key={idx}>{line.replace('# ', '')}</h1>;
      }
      if (line.startsWith('## ')) {
        return <h2 key={idx}>{line.replace('## ', '')}</h2>;
      }
      if (line.startsWith('### ')) {
        return <h3 key={idx}>{line.replace('### ', '')}</h3>;
      }
      if (line.startsWith('> ')) {
        return <blockquote key={idx}>{line.replace('> ', '')}</blockquote>;
      }
      if (line.startsWith('- ')) {
        return (
          <li key={idx} style={{ marginLeft: '20px', listStyleType: 'disc' }}>
            {line.replace('- ', '')}
          </li>
        );
      }
      if (line.trim() === '') {
        return <div key={idx} style={{ height: '8px' }} />;
      }
      return <p key={idx}>{line}</p>;
    });
  };

  return (
    <div className="glass-card" style={{ marginTop: '24px' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: '20px',
          paddingBottom: '14px',
          borderBottom: '1px solid var(--border-subtle)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <FileText size={18} color="var(--aurora-cyan)" />
          <h2 style={{ fontSize: '1.15rem' }}>Synthesized Intelligence Report</h2>
          {totalTimeMs !== undefined && (
            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
              ({totalTimeMs} ms)
            </span>
          )}
          <span
            style={{
              fontSize: '0.74rem',
              padding: '4px 10px',
              borderRadius: '999px',
              background: geminiUsed ? '#eff6ff' : '#fffbeb',
              border: `1px solid ${geminiUsed ? '#bfdbfe' : '#fde68a'}`,
              color: geminiUsed ? '#1d4ed8' : '#b45309',
              fontWeight: 600,
            }}
          >
            {geminiUsed ? 'Gemini Generative Synthesis' : 'Empirical Statistical Synthesis'}
          </span>
        </div>

        <button
          className="btn btn-secondary"
          onClick={handleCopy}
          style={{ padding: '6px 12px', fontSize: '0.8rem' }}
        >
          {copied ? <Check size={14} color="var(--aurora-emerald)" /> : <Copy size={14} />}
          <span>{copied ? 'Copied' : 'Copy Report'}</span>
        </button>
      </div>

      <div className="markdown-container">
        {renderFormattedMarkdown(markdown)}
      </div>
    </div>
  );
};
