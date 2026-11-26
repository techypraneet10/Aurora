import React from 'react';
import { DollarSign, ShoppingCart, Truck, Star, Sparkles, ArrowRight } from 'lucide-react';
import { StatCard } from '../components/StatCard';
import {
  CategoryRevenueChart,
  PaymentDistributionChart,
  StateDistributionChart,
} from '../components/InteractiveChart';
import type { AnalyticsOverview, HealthResponse } from '../types';

interface DashboardProps {
  overview: AnalyticsOverview | null;
  health: HealthResponse | null;
  onNavigateToAgents: (sampleQuery?: string) => void;
}

export const Dashboard: React.FC<DashboardProps> = ({
  overview,
  health,
  onNavigateToAgents,
}) => {
  const suggestedQueries = [
    'Which product categories generate the most revenue?',
    'Which customer states generate the highest sales?',
    'What is the average customer review score?',
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Welcome Banner */}
      <div
        className="glass-card"
        style={{
          background: 'linear-gradient(135deg, #EFF6FF 0%, #FFFFFF 100%)',
          border: '1px solid #BFDBFE',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '20px',
        }}
      >
        <div style={{ maxWidth: '650px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
            <Sparkles size={16} color="#2563EB" />
            <span
              style={{
                fontSize: '0.78rem',
                fontWeight: 600,
                color: '#2563EB',
                textTransform: 'uppercase',
                letterSpacing: '0.04em',
                background: '#DBEAFE',
                padding: '3px 8px',
                borderRadius: '6px',
              }}
            >
              Autonomous Analytics Intelligence Active
            </span>
          </div>
          <h2 style={{ fontSize: '1.6rem', marginBottom: '8px', fontWeight: 700, color: '#0F172A' }}>
            Welcome to <span className="gradient-text">AURORA</span>
          </h2>
          <p style={{ color: '#475569', fontSize: '0.9rem', lineHeight: 1.55 }}>
            Agentic AI Data Analyst powered by LangGraph, SQLite, Google Gemini, and deterministic statistical analytics on Brazilian E-Commerce operations.
          </p>
        </div>

        <button
          className="btn btn-primary"
          onClick={() => onNavigateToAgents()}
          style={{ padding: '11px 22px', fontSize: '0.9rem' }}
        >
          <span>Ask AURORA</span>
          <ArrowRight size={16} />
        </button>
      </div>

      {/* KPI Stats Cards */}
      <div className="stats-grid">
        <StatCard
          title="Total Gross Merchandise Value"
          value={overview ? `R$ ${overview.total_revenue.toLocaleString()}` : 'R$ 0.00'}
          subtitle={overview ? `Avg Order: R$ ${overview.average_order_value.toFixed(2)}` : 'Loading...'}
          icon={DollarSign}
          accentColor="#2563EB"
        />
        <StatCard
          title="Order Ingestion Volume"
          value={overview ? overview.total_orders.toLocaleString() : '0'}
          subtitle={overview ? `${health?.dataset?.record_count || 0} sample records indexed` : 'Loading...'}
          icon={ShoppingCart}
          accentColor="#3B82F6"
        />
        <StatCard
          title="Average Transit Duration"
          value={overview ? `${overview.average_delivery_days} days` : '0 days'}
          subtitle="Logistics fulfillment latency"
          icon={Truck}
          accentColor="#0D9488"
        />
        <StatCard
          title="Customer Satisfaction"
          value={overview ? `${overview.average_review_score} / 5.0` : '0.0 / 5.0'}
          subtitle="Review feedback score"
          icon={Star}
          accentColor="#D97706"
        />
      </div>

      {/* Suggested Inquiries */}
      <div className="glass-card">
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '10px' }}>
          <Sparkles size={16} color="var(--aurora-cyan)" />
          <h3 style={{ fontSize: '1.02rem', fontWeight: 600 }}>Suggested Business Inquiries</h3>
        </div>
        <p style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', marginBottom: '14px' }}>
          Select a business question below to trigger the 6-node LangGraph multi-agent workflow (Planner → SQL Agent → Analyst → Insight Generator → Visualization → Reporter):
        </p>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {suggestedQueries.map((query, idx) => (
            <button
              key={idx}
              className="btn btn-secondary"
              onClick={() => onNavigateToAgents(query)}
              style={{
                justifyContent: 'space-between',
                textAlign: 'left',
                padding: '11px 16px',
                fontSize: '0.86rem',
              }}
            >
              <span>{query}</span>
              <ArrowRight size={14} color="var(--aurora-cyan)" />
            </button>
          ))}
        </div>
      </div>

      {/* Visual Analytics Grid */}
      <div className="charts-grid">
        {/* Category Revenue Performance */}
        <div className="glass-card">
          <div style={{ marginBottom: '18px' }}>
            <h3 style={{ fontSize: '1.1rem' }}>Top Product Categories by GMV</h3>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Revenue contribution & transaction volume
            </span>
          </div>
          <CategoryRevenueChart items={overview?.top_categories || []} />
        </div>

        {/* Payment Methods */}
        <div className="glass-card">
          <div style={{ marginBottom: '18px' }}>
            <h3 style={{ fontSize: '1.1rem' }}>Transaction Payment Breakdown</h3>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Credit card, Boleto, Debit, and Voucher distribution
            </span>
          </div>
          <PaymentDistributionChart items={overview?.payment_distribution || []} />

          <div style={{ marginTop: '28px' }}>
            <div style={{ marginBottom: '14px' }}>
              <h3 style={{ fontSize: '1.05rem' }}>Geographic Density by State</h3>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                Order concentration across Brazilian territories
              </span>
            </div>
            <StateDistributionChart items={overview?.state_distribution || []} />
          </div>
        </div>
      </div>
    </div>
  );
};
