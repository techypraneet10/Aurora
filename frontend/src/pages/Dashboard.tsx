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
    'Analyze the correlation between delivery transit days and customer review scores in São Paulo vs Rio.',
    'Identify customer spending segments based on order value and freight ratio using Scikit-Learn KMeans.',
    'Examine product category profit margins and recommend operational logistics optimizations.',
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px' }}>
      {/* Welcome Banner */}
      <div
        className="glass-card"
        style={{
          background: 'linear-gradient(135deg, rgba(0, 242, 254, 0.08) 0%, rgba(121, 40, 202, 0.08) 100%)',
          border: '1px solid rgba(0, 242, 254, 0.2)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '20px',
        }}
      >
        <div style={{ maxWidth: '650px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
            <Sparkles size={18} color="var(--aurora-cyan)" />
            <span style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--aurora-cyan)', textTransform: 'uppercase' }}>
              Autonomous Research Intelligence Active
            </span>
          </div>
          <h2 style={{ fontSize: '1.65rem', marginBottom: '8px' }}>
            Welcome to <span className="gradient-text">AURORA</span>
          </h2>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.92rem', lineHeight: 1.5 }}>
            Research-oriented autonomous business intelligence. Seamlessly combining LangGraph multi-agent orchestration,
            Google Gemini generative reasoning, and deterministic Pandas/Scikit-Learn statistical telemetry on Brazilian E-Commerce operations.
          </p>
        </div>

        <button
          className="btn btn-primary"
          onClick={() => onNavigateToAgents()}
          style={{ padding: '12px 24px', fontSize: '0.95rem' }}
        >
          <span>Launch Agent Research</span>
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
          accentColor="var(--aurora-cyan)"
        />
        <StatCard
          title="Order Ingestion Volume"
          value={overview ? overview.total_orders.toLocaleString() : '0'}
          subtitle={overview ? `${health?.dataset?.record_count || 0} sample records indexed` : 'Loading...'}
          icon={ShoppingCart}
          accentColor="var(--aurora-blue)"
        />
        <StatCard
          title="Average Transit Duration"
          value={overview ? `${overview.average_delivery_days} days` : '0 days'}
          subtitle="Logistics fulfillment latency"
          icon={Truck}
          accentColor="var(--aurora-violet)"
        />
        <StatCard
          title="Customer Satisfaction"
          value={overview ? `${overview.average_review_score} / 5.0` : '0.0 / 5.0'}
          subtitle="Review feedback score"
          icon={Star}
          accentColor="var(--aurora-amber)"
        />
      </div>

      {/* Suggested Autonomous Research Prompts */}
      <div className="glass-card">
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '14px' }}>
          <Sparkles size={16} color="var(--aurora-cyan)" />
          <h3 style={{ fontSize: '1.05rem' }}>Autonomous Research Hypotheses</h3>
        </div>
        <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginBottom: '16px' }}>
          Select a business question below to trigger the 3-node LangGraph autonomous workflow (Planner → Analyst → Reporter):
        </p>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {suggestedQueries.map((query, idx) => (
            <button
              key={idx}
              className="btn btn-secondary"
              onClick={() => onNavigateToAgents(query)}
              style={{
                justifyContent: 'space-between',
                textAlign: 'left',
                padding: '12px 18px',
                fontSize: '0.88rem',
              }}
            >
              <span>{query}</span>
              <ArrowRight size={15} color="var(--aurora-cyan)" />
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
