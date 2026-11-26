import React, { useState } from 'react';
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  AreaChart,
  Area,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import {
  BarChart3,
  AlignLeft,
  LineChart as LineIcon,
  PieChart as PieIcon,
  Activity,
} from 'lucide-react';
import type { ChartConfig } from '../types';
import { formatEntityLabel } from '../utils/entityFormatter';

interface AuroraChartViewerProps {
  config: ChartConfig | null | undefined;
}

const EXECUTIVE_PALETTE = [
  '#2563EB', // Royal Blue
  '#3B82F6', // Blue
  '#0D9488', // Teal
  '#4F46E5', // Indigo
  '#0284C7', // Sky
  '#6366F1', // Violet
  '#0EA5E9', // Cyan
  '#64748B', // Slate
];

export const AuroraChartViewer: React.FC<AuroraChartViewerProps> = ({ config }) => {
  if (!config || config.chart_type === 'none' || !config.data || config.data.length === 0) {
    return null;
  }

  const [activeType, setActiveType] = useState<string>(config.chart_type);

  // 1. KPI Card View
  if (config.chart_type === 'kpi' || activeType === 'kpi') {
    const kpi =
      config.summary_kpi || {
        label: config.title,
        value: config.data[0] ? Object.values(config.data[0])[0] : 0,
      };
    return (
      <div
        className="glass-card"
        style={{
          padding: '28px 24px',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          background: '#EFF6FF',
          borderColor: '#BFDBFE',
          textAlign: 'center',
        }}
      >
        <div
          style={{
            fontSize: '0.82rem',
            color: '#475569',
            textTransform: 'uppercase',
            letterSpacing: '0.05em',
            fontWeight: 600,
          }}
        >
          {kpi.label}
        </div>
        <div
          style={{
            fontSize: '2.4rem',
            fontWeight: 800,
            color: '#2563EB',
            margin: '8px 0',
            fontVariantNumeric: 'tabular-nums',
          }}
        >
          {typeof kpi.value === 'number'
            ? kpi.value.toLocaleString(undefined, {
                minimumFractionDigits: Number.isInteger(kpi.value) ? 0 : 2,
                maximumFractionDigits: 2,
              })
            : String(kpi.value)}
        </div>
        <div style={{ fontSize: '0.8rem', color: '#64748B' }}>{config.title}</div>
      </div>
    );
  }

  const xAxisKey = config.x_axis || Object.keys(config.data[0] || {})[0];
  const yAxisKey = config.y_axis || Object.keys(config.data[0] || {})[1];

  const formatTooltipValue = (value: any) => {
    if (typeof value === 'number') {
      return value.toLocaleString(undefined, {
        minimumFractionDigits: Number.isInteger(value) ? 0 : 2,
        maximumFractionDigits: 2,
      });
    }
    return String(value);
  };

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      const p = payload[0];
      const rawLabel = label !== undefined && label !== null && label !== '' ? label : p.name;
      const displayLabel = formatEntityLabel(rawLabel, xAxisKey);
      const metricName = p.name !== rawLabel ? formatEntityLabel(p.name) : (config.y_axis || 'Value').replace(/_/g, ' ');

      return (
        <div
          style={{
            background: '#FFFFFF',
            border: '1px solid #E2E8F0',
            borderRadius: '8px',
            padding: '10px 14px',
            boxShadow: '0 4px 14px rgba(15, 23, 42, 0.08)',
          }}
        >
          <div style={{ fontSize: '0.82rem', color: '#64748B', marginBottom: 4, fontWeight: 600 }}>
            {displayLabel}
          </div>
          <div style={{ fontSize: '0.94rem', fontWeight: 700, color: '#2563EB', fontVariantNumeric: 'tabular-nums' }}>
            {metricName}: {formatTooltipValue(p.value)}
          </div>
        </div>
      );
    }
    return null;
  };

  // Calculate total sum for center of donut & legend %
  const totalSum = config.data.reduce((acc, curr) => acc + (Number(curr[yAxisKey]) || 0), 0);
  const formattedTotal =
    totalSum >= 1000000
      ? `R$ ${(totalSum / 1000000).toFixed(2)}M`
      : totalSum >= 1000
      ? `R$ ${(totalSum / 1000).toFixed(1)}k`
      : `R$ ${totalSum.toLocaleString(undefined, { maximumFractionDigits: 0 })}`;

  return (
    <div className="glass-card" style={{ padding: '20px 24px' }}>
      {/* Chart Header & Type Switcher */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: '18px',
          flexWrap: 'wrap',
          gap: '10px',
        }}
      >
        <div>
          <h3 style={{ fontSize: '0.98rem', fontWeight: 700, margin: 0, color: '#0F172A' }}>
            {config.title}
          </h3>
          <span style={{ fontSize: '0.78rem', color: '#64748B' }}>
            Showing top {config.data.length} observations
          </span>
        </div>

        {/* Chart View Switches: Vertical Bar, Horizontal Bar, Line, Area, Donut */}
        <div
          style={{
            display: 'flex',
            gap: '4px',
            background: '#F1F5F9',
            padding: '3px',
            borderRadius: '8px',
            border: '1px solid #E2E8F0',
          }}
        >
          <button
            onClick={() => setActiveType('bar')}
            className={`btn ${activeType === 'bar' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ padding: '4px 9px', fontSize: '0.74rem' }}
            title="Vertical Bar Chart"
          >
            <BarChart3 size={13} />
            <span>Vertical</span>
          </button>

          <button
            onClick={() => setActiveType('horizontal-bar')}
            className={`btn ${activeType === 'horizontal-bar' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ padding: '4px 9px', fontSize: '0.74rem' }}
            title="Horizontal Bar Chart"
          >
            <AlignLeft size={13} />
            <span>Horizontal</span>
          </button>

          <button
            onClick={() => setActiveType('line')}
            className={`btn ${activeType === 'line' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ padding: '4px 9px', fontSize: '0.74rem' }}
            title="Line Chart"
          >
            <LineIcon size={13} />
            <span>Line</span>
          </button>

          <button
            onClick={() => setActiveType('area')}
            className={`btn ${activeType === 'area' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ padding: '4px 9px', fontSize: '0.74rem' }}
            title="Area Chart"
          >
            <Activity size={13} />
            <span>Area</span>
          </button>

          <button
            onClick={() => setActiveType('pie')}
            className={`btn ${activeType === 'pie' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ padding: '4px 9px', fontSize: '0.74rem' }}
            title="Donut Chart with Center Total & Legend"
          >
            <PieIcon size={13} />
            <span>Donut</span>
          </button>
        </div>
      </div>

      {/* Chart Canvas */}
      <div style={{ width: '100%', minHeight: 320 }}>
        {activeType === 'pie' ? (
          /* Donut Chart with Center Total Sum & Structured Side Legend */
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '24px',
              flexWrap: 'wrap',
              minHeight: 300,
            }}
          >
            {/* Donut ring with center text */}
            <div
              style={{
                position: 'relative',
                width: 280,
                height: 280,
                flexShrink: 0,
                margin: '0 auto',
              }}
            >
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Tooltip content={<CustomTooltip />} />
                  <Pie
                    data={config.data}
                    dataKey={yAxisKey}
                    nameKey={xAxisKey}
                    cx="50%"
                    cy="50%"
                    innerRadius={72}
                    outerRadius={112}
                    paddingAngle={3}
                  >
                    {config.data.map((_, index) => (
                      <Cell
                        key={`cell-${index}`}
                        fill={EXECUTIVE_PALETTE[index % EXECUTIVE_PALETTE.length]}
                        stroke="#FFFFFF"
                        strokeWidth={2}
                      />
                    ))}
                  </Pie>
                </PieChart>
              </ResponsiveContainer>
              {/* Centered Total Ring Display */}
              <div
                style={{
                  position: 'absolute',
                  top: '50%',
                  left: '50%',
                  transform: 'translate(-50%, -50%)',
                  textAlign: 'center',
                  pointerEvents: 'none',
                }}
              >
                <div
                  style={{
                    fontSize: '0.72rem',
                    color: '#64748B',
                    fontWeight: 600,
                    textTransform: 'uppercase',
                    letterSpacing: '0.04em',
                  }}
                >
                  Total Volume
                </div>
                <div
                  style={{
                    fontSize: '1.15rem',
                    fontWeight: 700,
                    color: '#0F172A',
                    fontVariantNumeric: 'tabular-nums',
                    marginTop: '2px',
                  }}
                >
                  {formattedTotal}
                </div>
              </div>
            </div>

            {/* Structured Side Legend */}
            <div
              style={{
                flex: 1,
                minWidth: '260px',
                maxHeight: '280px',
                overflowY: 'auto',
                display: 'flex',
                flexDirection: 'column',
                gap: '8px',
                padding: '4px 6px',
              }}
            >
              {config.data.map((item, idx) => {
                const val = Number(item[yAxisKey]) || 0;
                const pct = totalSum > 0 ? ((val / totalSum) * 100).toFixed(1) : '0';
                const color = EXECUTIVE_PALETTE[idx % EXECUTIVE_PALETTE.length];
                const name = formatEntityLabel(item[xAxisKey], xAxisKey);

                return (
                  <div
                    key={idx}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '7px 12px',
                      borderRadius: '6px',
                      backgroundColor: '#F8FAFC',
                      border: '1px solid #E2E8F0',
                      fontSize: '0.8rem',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '8px',
                        minWidth: 0,
                        flex: 1,
                      }}
                    >
                      <span
                        style={{
                          width: 10,
                          height: 10,
                          borderRadius: '50%',
                          backgroundColor: color,
                          flexShrink: 0,
                        }}
                      />
                      <span
                        style={{
                          color: '#0F172A',
                          fontWeight: 500,
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                          textTransform: 'capitalize',
                        }}
                        title={name}
                      >
                        {name}
                      </span>
                    </div>
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '8px',
                        flexShrink: 0,
                        marginLeft: '12px',
                      }}
                    >
                      <span
                        style={{
                          color: '#475569',
                          fontWeight: 600,
                          fontVariantNumeric: 'tabular-nums',
                        }}
                      >
                        {val.toLocaleString()}
                      </span>
                      <span
                        style={{
                          backgroundColor: '#EFF6FF',
                          color: '#2563EB',
                          padding: '2px 6px',
                          borderRadius: '4px',
                          fontSize: '0.72rem',
                          fontWeight: 700,
                        }}
                      >
                        {pct}%
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ) : activeType === 'horizontal-bar' ? (
          /* Horizontal Bar Chart */
          <ResponsiveContainer width="100%" height={320}>
            <BarChart
              layout="vertical"
              data={config.data}
              margin={{ top: 10, right: 30, left: 100, bottom: 10 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" horizontal={false} />
              <XAxis
                type="number"
                stroke="#64748B"
                fontSize={11}
                tickLine={false}
                tickFormatter={(v) => (v >= 1000 ? `${(v / 1000).toFixed(0)}k` : v)}
              />
              <YAxis
                type="category"
                dataKey={xAxisKey}
                stroke="#64748B"
                fontSize={11}
                tickLine={false}
                width={115}
                tickFormatter={(v) => {
                  const formatted = formatEntityLabel(v, xAxisKey);
                  return formatted.length > 18 ? `${formatted.substring(0, 16)}...` : formatted;
                }}
              />
              <Tooltip cursor={{ fill: 'rgba(241, 245, 249, 0.7)' }} content={<CustomTooltip />} />
              <Bar
                dataKey={yAxisKey}
                name={yAxisKey.replace(/_/g, ' ')}
                fill="#2563EB"
                radius={[0, 4, 4, 0]}
              >
                {config.data.map((_, index) => (
                  <Cell
                    key={`hbar-${index}`}
                    fill={EXECUTIVE_PALETTE[index % EXECUTIVE_PALETTE.length]}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        ) : activeType === 'line' ? (
          /* Line Chart */
          <ResponsiveContainer width="100%" height={320}>
            <LineChart
              data={config.data}
              margin={{ top: 10, right: 20, left: 20, bottom: 25 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
              <XAxis
                dataKey={xAxisKey}
                stroke="#64748B"
                fontSize={11}
                tickLine={false}
                tickFormatter={(v) => formatEntityLabel(v, xAxisKey)}
              />
              <YAxis
                stroke="#64748B"
                fontSize={11}
                tickLine={false}
                tickFormatter={(v) => (v >= 1000 ? `${(v / 1000).toFixed(0)}k` : v)}
              />
              <Tooltip content={<CustomTooltip />} />
              <Line
                type="monotone"
                dataKey={yAxisKey}
                name={yAxisKey.replace(/_/g, ' ')}
                stroke="#2563EB"
                strokeWidth={3}
                dot={{ r: 4, fill: '#2563EB', strokeWidth: 2, stroke: '#FFFFFF' }}
                activeDot={{ r: 7, fill: '#3B82F6' }}
              />
            </LineChart>
          </ResponsiveContainer>
        ) : activeType === 'area' ? (
          /* Area Chart */
          <ResponsiveContainer width="100%" height={320}>
            <AreaChart
              data={config.data}
              margin={{ top: 10, right: 20, left: 20, bottom: 25 }}
            >
              <defs>
                <linearGradient id="auroraAreaGradLight" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#2563EB" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#2563EB" stopOpacity={0.0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
              <XAxis
                dataKey={xAxisKey}
                stroke="#64748B"
                fontSize={11}
                tickLine={false}
                tickFormatter={(v) => formatEntityLabel(v, xAxisKey)}
              />
              <YAxis
                stroke="#64748B"
                fontSize={11}
                tickLine={false}
                tickFormatter={(v) => (v >= 1000 ? `${(v / 1000).toFixed(0)}k` : v)}
              />
              <Tooltip content={<CustomTooltip />} />
              <Area
                type="monotone"
                dataKey={yAxisKey}
                name={yAxisKey.replace(/_/g, ' ')}
                stroke="#2563EB"
                strokeWidth={2.5}
                fillOpacity={1}
                fill="url(#auroraAreaGradLight)"
              />
            </AreaChart>
          </ResponsiveContainer>
        ) : (
          /* Default: Vertical Bar Chart */
          <ResponsiveContainer width="100%" height={320}>
            <BarChart
              data={config.data}
              margin={{ top: 10, right: 20, left: 20, bottom: 35 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
              <XAxis
                dataKey={xAxisKey}
                stroke="#64748B"
                fontSize={11}
                tickLine={false}
                interval={0}
                angle={-25}
                textAnchor="end"
                height={55}
                tickFormatter={(v) => {
                  const formatted = formatEntityLabel(v, xAxisKey);
                  return formatted.length > 16 ? `${formatted.substring(0, 14)}...` : formatted;
                }}
              />
              <YAxis
                stroke="#64748B"
                fontSize={11}
                tickLine={false}
                tickFormatter={(v) => (v >= 1000 ? `${(v / 1000).toFixed(0)}k` : v)}
              />
              <Tooltip cursor={{ fill: 'rgba(241, 245, 249, 0.7)' }} content={<CustomTooltip />} />
              <Bar
                dataKey={yAxisKey}
                name={yAxisKey.replace(/_/g, ' ')}
                radius={[4, 4, 0, 0]}
              >
                {config.data.map((_, index) => (
                  <Cell
                    key={`bar-${index}`}
                    fill={EXECUTIVE_PALETTE[index % EXECUTIVE_PALETTE.length]}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
};
