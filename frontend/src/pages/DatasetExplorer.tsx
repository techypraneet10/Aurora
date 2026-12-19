import React, { useEffect, useState } from 'react';
import {
  FileSpreadsheet,
  Layers,
  AlertTriangle,
  RefreshCw,
  Search,
  ChevronLeft,
  ChevronRight,
  Key,
  BookOpen,
  ShieldCheck,
} from 'lucide-react';
import { apiService } from '../services/api';
import type {
  DatasetStatusResponse,
  DatasetSummaryResponse,
  FullSchemaResponse,
  HealthResponse,
  SchemaDriftResponse,
  SemanticCatalog,
  TablePreviewResponse,
} from '../types';

interface DatasetExplorerProps {
  summary: DatasetSummaryResponse | null;
}

export const DatasetExplorer: React.FC<DatasetExplorerProps> = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [datasetStatus, setDatasetStatus] = useState<DatasetStatusResponse | null>(null);
  const [schemaData, setSchemaData] = useState<FullSchemaResponse | null>(null);
  const [catalog, setCatalog] = useState<SemanticCatalog | null>(null);
  const [drift, setDrift] = useState<SchemaDriftResponse | null>(null);
  const [selectedTable, setSelectedTable] = useState<string>('orders');
  const [tablePreview, setTablePreview] = useState<TablePreviewResponse | null>(null);
  const [loadingPreview, setLoadingPreview] = useState<boolean>(false);
  const [ingesting, setIngesting] = useState<boolean>(false);
  const [offset, setOffset] = useState<number>(0);
  const [filterQuery, setFilterQuery] = useState<string>('');
  const [metricSearch, setMetricSearch] = useState<string>('');
  const limit = 50;

  // 1. Load live backend health, dataset status, schema, semantic catalog, and drift on mount
  useEffect(() => {
    async function loadMetadata() {
      try {
        const [h, status, schema, cat, dr] = await Promise.all([
          apiService.getHealth(),
          apiService.getDatasetStatus(),
          apiService.getDatasetSchema(),
          apiService.getSemanticCatalog(),
          apiService.getSchemaDrift(),
        ]);
        setHealth(h);
        setDatasetStatus(status);
        setSchemaData(schema);
        setCatalog(cat);
        setDrift(dr);
      } catch (err) {
        console.error('Failed to load dataset metadata:', err);
      }
    }
    loadMetadata();
  }, []);

  // 2. Load table preview when selectedTable or offset changes
  useEffect(() => {
    async function loadPreview() {
      setLoadingPreview(true);
      try {
        const preview = await apiService.getTablePreview(selectedTable, limit, offset);
        setTablePreview(preview);
      } catch (err) {
        console.error(`Failed to preview table ${selectedTable}:`, err);
      } finally {
        setLoadingPreview(false);
      }
    }
    loadPreview();
  }, [selectedTable, offset]);

  // Handle table switch
  const handleSelectTable = (tblName: string) => {
    setSelectedTable(tblName);
    setOffset(0);
    setFilterQuery('');
  };

  // Re-run ingestion
  const handleIngest = async () => {
    setIngesting(true);
    try {
      await apiService.triggerIngestion(true);
      const [status, schema] = await Promise.all([
        apiService.getDatasetStatus(),
        apiService.getDatasetSchema(),
      ]);
      setDatasetStatus(status);
      setSchemaData(schema);
      const preview = await apiService.getTablePreview(selectedTable, limit, 0);
      setTablePreview(preview);
    } catch (err) {
      console.error('Ingestion failed:', err);
    } finally {
      setIngesting(false);
    }
  };

  const currentTableDetail = schemaData?.tables[selectedTable];
  const currentCatalogTable = catalog?.tables.find((t) => t.table_name === selectedTable);
  const activeEngine = health?.database?.dialect
    ? health.database.dialect === 'postgresql'
      ? 'PostgreSQL'
      : 'SQLite'
    : 'Detecting...';
  const dbConnected = health?.database?.connected ?? false;

  const filteredMetrics = (catalog?.metrics || []).filter((m) => {
    if (!metricSearch.trim()) return true;
    const q = metricSearch.toLowerCase();
    return (
      m.metric_id.toLowerCase().includes(q) ||
      m.business_name.toLowerCase().includes(q) ||
      m.description.toLowerCase().includes(q) ||
      m.approved_dimensions.some((d) => d.toLowerCase().includes(q))
    );
  });

  // Filter records in memory
  const filteredRecords = (tablePreview?.records || []).filter((r) => {
    if (!filterQuery) return true;
    return Object.values(r).some((val) =>
      String(val ?? '').toLowerCase().includes(filterQuery.toLowerCase())
    );
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px' }}>
      {/* Overview Banner */}
      <div className="glass-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '16px' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '6px', flexWrap: 'wrap' }}>
              <FileSpreadsheet size={22} color="#2563EB" />
              <h2 style={{ fontSize: '1.45rem', color: '#0F172A' }}>Olist Brazilian E-Commerce Database</h2>
              <span
                style={{
                  fontSize: '0.72rem',
                  padding: '3px 9px',
                  borderRadius: '999px',
                  background: dbConnected ? '#ECFDF5' : '#FEF2F2',
                  color: dbConnected ? '#047857' : '#B91C1C',
                  border: `1px solid ${dbConnected ? '#A7F3D0' : '#FECACA'}`,
                  fontWeight: 600,
                }}
              >
                {activeEngine} {dbConnected ? 'Connected' : 'Disconnected'}
              </span>
              {catalog && (
                <span
                  style={{
                    fontSize: '0.72rem',
                    padding: '3px 9px',
                    borderRadius: '999px',
                    background: '#EFF6FF',
                    color: '#1D4ED8',
                    border: '1px solid #BFDBFE',
                    fontWeight: 600,
                  }}
                >
                  Catalog v{catalog.catalog_version} • Dataset v{catalog.dataset.dataset_version}
                </span>
              )}
              {drift && (
                <span
                  style={{
                    fontSize: '0.72rem',
                    padding: '3px 9px',
                    borderRadius: '999px',
                    background: drift.drift_detected ? '#FFFBEB' : '#ECFDF5',
                    color: drift.drift_detected ? '#B45309' : '#047857',
                    border: `1px solid ${drift.drift_detected ? '#FDE68A' : '#A7F3D0'}`,
                    fontWeight: 600,
                  }}
                >
                  {drift.drift_detected ? 'Schema Drift Detected' : 'Reconciled (0 Drift)'}
                </span>
              )}
            </div>
            <p style={{ color: '#475569', fontSize: '0.88rem' }}>
              Active Engine: <strong>{activeEngine}</strong>
              {catalog?.dataset.ingestion_timestamp && (
                <> • Snapshot: {new Date(catalog.dataset.ingestion_timestamp).toLocaleDateString()}</>
              )}
              {catalog?.dataset.historical_date_coverage && (
                <> • Coverage: {catalog.dataset.historical_date_coverage}</>
              )}
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '24px' }}>
            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, color: '#2563EB', fontVariantNumeric: 'tabular-nums' }}>
                {datasetStatus ? datasetStatus.total_records.toLocaleString() : '—'}
              </div>
              <div style={{ fontSize: '0.72rem', color: '#64748B', textTransform: 'uppercase', fontWeight: 600 }}>
                Total Ingested Records
              </div>
            </div>

            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, color: '#3B82F6', fontVariantNumeric: 'tabular-nums' }}>
                {datasetStatus ? `${datasetStatus.total_tables} / ${datasetStatus.expected_tables}` : '—'}
              </div>
              <div style={{ fontSize: '0.72rem', color: '#64748B', textTransform: 'uppercase', fontWeight: 600 }}>
                Relational Tables
              </div>
            </div>

            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, color: '#4F46E5', fontVariantNumeric: 'tabular-nums' }}>
                {datasetStatus ? `${datasetStatus.database_size_mb} MB` : '—'}
              </div>
              <div style={{ fontSize: '0.72rem', color: '#64748B', textTransform: 'uppercase', fontWeight: 600 }}>
                Database Footprint
              </div>
            </div>

            <button
              className="btn btn-secondary"
              onClick={handleIngest}
              disabled={ingesting}
              title="Refresh / Re-run CSV Ingestion"
              style={{ padding: '8px 14px', fontSize: '0.82rem' }}
            >
              <RefreshCw size={14} className={ingesting ? 'spinning' : ''} />
              <span>{ingesting ? 'Ingesting...' : 'Re-Ingest'}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Table Selector Pills */}
      <div className="glass-card" style={{ padding: '16px 20px' }}>
        <div style={{ fontSize: '0.82rem', fontWeight: 600, color: '#64748B', marginBottom: '10px', textTransform: 'uppercase' }}>
          Select Database Table ({datasetStatus?.tables?.length || 9} Discovered):
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
          {(datasetStatus?.tables || []).map((t) => {
            const isSelected = selectedTable === t.table_name;
            return (
              <button
                key={t.table_name}
                className="btn"
                onClick={() => handleSelectTable(t.table_name)}
                style={{
                  padding: '8px 14px',
                  borderRadius: '8px',
                  fontSize: '0.85rem',
                  fontWeight: isSelected ? 700 : 500,
                  background: isSelected ? '#EFF6FF' : '#FFFFFF',
                  border: isSelected ? '1px solid #BFDBFE' : '1px solid #E2E8F0',
                  color: isSelected ? '#2563EB' : '#475569',
                  boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
                }}
              >
                <span>{t.table_name}</span>
                <span
                  style={{
                    fontSize: '0.72rem',
                    padding: '2px 6px',
                    borderRadius: '4px',
                    background: isSelected ? '#DBEAFE' : '#F1F5F9',
                    color: isSelected ? '#1E40AF' : '#64748B',
                    fontWeight: 600,
                  }}
                >
                  {t.row_count.toLocaleString()}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Selected Table Schema & Attributes */}
      {currentTableDetail && (
        <div className="glass-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Layers size={18} color="#2563EB" />
              <h3 style={{ fontSize: '1.15rem', color: '#0F172A' }}>
                Schema Architecture: <span style={{ color: '#2563EB' }}>{selectedTable}</span>
              </h3>
            </div>
            <span style={{ fontSize: '0.82rem', color: '#64748B' }}>
              {currentTableDetail.column_count} Columns • {currentTableDetail.row_count.toLocaleString()} Records
              {currentCatalogTable?.table_grain && <> • Grain: <strong>{currentCatalogTable.table_grain}</strong></>}
            </span>
          </div>

          {currentCatalogTable?.data_quality_notes && (
            <div
              style={{
                marginBottom: '12px',
                padding: '8px 12px',
                borderRadius: '6px',
                background: '#FFFBEB',
                border: '1px solid #FDE68A',
                fontSize: '0.8rem',
                color: '#92400E',
              }}
            >
              <strong>Data Quality Note:</strong> {currentCatalogTable.data_quality_notes}
            </div>
          )}

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '10px' }}>
            {currentTableDetail.columns.map((c) => (
              <div
                key={c.name}
                style={{
                  background: '#F8FAFC',
                  border: '1px solid #E2E8F0',
                  borderRadius: '6px',
                  padding: '10px 12px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: '8px',
                  flexWrap: 'wrap',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  {c.is_primary_key && (
                    <span title="Primary Key" style={{ display: 'inline-flex' }}>
                      <Key size={13} color="#D97706" />
                    </span>
                  )}
                  <span style={{ fontSize: '0.84rem', fontWeight: 600, color: '#0F172A' }}>
                    {c.name}
                  </span>
                </div>
                <span
                  style={{
                    fontSize: '0.72rem',
                    fontFamily: 'var(--font-mono)',
                    padding: '2px 6px',
                    borderRadius: '4px',
                    background: '#EFF6FF',
                    color: '#2563EB',
                    fontWeight: 600,
                  }}
                >
                  {c.type}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Crucial Revenue & Relationship Semantics */}
      <div
        className="glass-card"
        style={{
          border: '1px solid #FDE68A',
          background: '#FFFBEB',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '10px' }}>
          <AlertTriangle size={18} color="#D97706" />
          <h3 style={{ fontSize: '1.05rem', color: '#B45309', margin: 0 }}>
            Entity Relationships & Critical Revenue Calculation Guidance
          </h3>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '16px', fontSize: '0.85rem' }}>
          <div>
            <div style={{ fontWeight: 600, color: '#0F172A', marginBottom: 4 }}>
              1. Gross Payment Volume (GMV):
            </div>
            <code style={{ display: 'block', padding: '6px 10px', background: '#FFFFFF', border: '1px solid #E2E8F0', borderRadius: 4, marginBottom: 4, color: '#0F172A' }}>
              SELECT SUM(payment_value) FROM order_payments
            </code>
            <span style={{ color: '#475569' }}>
              Represents total cashflow received from customers, including freight and credit installment splits.
            </span>
          </div>

          <div>
            <div style={{ fontWeight: 600, color: '#0F172A', marginBottom: 4 }}>
              2. Product Merchandise Sales:
            </div>
            <code style={{ display: 'block', padding: '6px 10px', background: '#FFFFFF', border: '1px solid #E2E8F0', borderRadius: 4, marginBottom: 4, color: '#0F172A' }}>
              SELECT SUM(price) FROM order_items
            </code>
            <span style={{ color: '#475569' }}>
              Represents product catalog sales (excluding freight). With freight: <code>SUM(price) + SUM(freight_value)</code>.
            </span>
          </div>

          <div style={{ gridColumn: '1 / -1' }}>
            <div style={{ fontWeight: 600, color: '#E11D48', marginBottom: 4 }}>
              ⚠️ Critical 1:Many Join Caution (Cartesian Inflation Regression):
            </div>
            <p style={{ color: '#475569', lineHeight: 1.5 }}>
              {catalog?.unsafe_patterns?.[0]?.description ||
                'Orders have a 1-to-many relationship with order_items and order_payments. Never directly join them without CTE pre-aggregation.'}
            </p>
          </div>
        </div>
      </div>

      {/* Enterprise Semantic Catalog Section */}
      {catalog && (
        <div className="glass-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '12px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <BookOpen size={19} color="#2563EB" />
              <div>
                <h3 style={{ fontSize: '1.15rem', color: '#0F172A', margin: 0 }}>
                  Enterprise Semantic Catalog (v{catalog.catalog_version})
                </h3>
                <span style={{ fontSize: '0.8rem', color: '#64748B' }}>
                  {catalog.metrics.length} Approved Metrics • {catalog.relationships.length} Governed Relationships • {catalog.glossary.length} Glossary Terms
                </span>
              </div>
            </div>

            <div style={{ position: 'relative', width: '260px' }}>
              <Search
                size={14}
                color="var(--text-muted)"
                style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)' }}
              />
              <input
                type="text"
                placeholder="Search approved metrics..."
                className="input-field"
                value={metricSearch}
                onChange={(e) => setMetricSearch(e.target.value)}
                style={{ paddingLeft: '32px', height: '34px', fontSize: '0.82rem' }}
              />
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(310px, 1fr))', gap: '12px', marginBottom: '18px' }}>
            {filteredMetrics.map((m) => (
              <div
                key={m.metric_id}
                style={{
                  background: '#F8FAFC',
                  border: '1px solid #E2E8F0',
                  borderRadius: '8px',
                  padding: '12px 14px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
                  <span style={{ fontWeight: 700, fontSize: '0.9rem', color: '#0F172A' }}>{m.business_name}</span>
                  <span style={{ fontSize: '0.7rem', padding: '2px 7px', borderRadius: '999px', background: '#EFF6FF', color: '#1D4ED8', fontWeight: 600 }}>
                    {m.unit}
                  </span>
                </div>
                <p style={{ fontSize: '0.8rem', color: '#475569', marginBottom: '6px' }}>{m.description}</p>
                <code style={{ display: 'block', fontSize: '0.74rem', padding: '5px 8px', background: '#FFFFFF', border: '1px solid #E2E8F0', borderRadius: '4px', color: '#0F172A', marginBottom: '6px', overflowX: 'auto' }}>
                  {activeEngine === 'PostgreSQL' ? m.postgres_formula : m.formula}
                </code>
                <div style={{ fontSize: '0.74rem', color: '#64748B' }}>
                  Grain: <strong>{m.aggregation_grain}</strong> • Sources: {m.source_tables.join(', ')}
                </div>
              </div>
            ))}
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '10px' }}>
            {catalog.glossary.map((g) => (
              <div
                key={g.term}
                style={{
                  background: '#FFFFFF',
                  border: '1px solid #E2E8F0',
                  borderRadius: '6px',
                  padding: '10px 12px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '3px' }}>
                  <ShieldCheck size={14} color="#059669" />
                  <strong style={{ fontSize: '0.84rem', color: '#0F172A' }}>{g.term}</strong>
                </div>
                <div style={{ fontSize: '0.78rem', color: '#334155', marginBottom: '3px' }}>{g.definition}</div>
                <div style={{ fontSize: '0.73rem', color: '#64748B' }}>{g.distinction_note}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Interactive Table Browser */}
      <div className="glass-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '12px' }}>
          <div>
            <h3 style={{ fontSize: '1.15rem' }}>
              Live Records Browser: <span style={{ color: 'var(--aurora-cyan)' }}>{selectedTable}</span>
            </h3>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Displaying records {offset + 1} - {Math.min(offset + limit, tablePreview?.total_rows || 0)} of{' '}
              {tablePreview?.total_rows?.toLocaleString() || 0}
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            {/* Search filter in loaded chunk */}
            <div style={{ position: 'relative', width: '240px' }}>
              <Search
                size={14}
                color="var(--text-muted)"
                style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)' }}
              />
              <input
                type="text"
                placeholder="Filter in memory..."
                className="input-field"
                value={filterQuery}
                onChange={(e) => setFilterQuery(e.target.value)}
                style={{ paddingLeft: '32px', height: '34px', fontSize: '0.82rem' }}
              />
            </div>

            {/* Pagination Controls */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <button
                className="btn btn-secondary"
                disabled={offset === 0 || loadingPreview}
                onClick={() => setOffset(Math.max(0, offset - limit))}
                style={{ padding: '6px 10px', fontSize: '0.8rem' }}
              >
                <ChevronLeft size={15} />
                <span>Prev</span>
              </button>
              <button
                className="btn btn-secondary"
                disabled={offset + limit >= (tablePreview?.total_rows || 0) || loadingPreview}
                onClick={() => setOffset(offset + limit)}
                style={{ padding: '6px 10px', fontSize: '0.8rem' }}
              >
                <span>Next</span>
                <ChevronRight size={15} />
              </button>
            </div>
          </div>
        </div>

        {loadingPreview ? (
          <div style={{ color: 'var(--text-muted)', padding: '30px 0', textAlign: 'center' }}>
            Querying {activeEngine} table '{selectedTable}'...
          </div>
        ) : filteredRecords.length === 0 ? (
          <div style={{ color: 'var(--text-muted)', padding: '30px 0', textAlign: 'center' }}>
            No records found.
          </div>
        ) : (
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  {(tablePreview?.columns || []).map((col) => (
                    <th key={col.name}>
                      <div>{col.name}</div>
                      <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)', fontWeight: 400 }}>
                        {col.type}
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filteredRecords.map((row, rIdx) => (
                  <tr key={rIdx}>
                    {(tablePreview?.columns || []).map((col) => {
                      const val = row[col.name];
                      return (
                        <td key={col.name}>
                          {typeof val === 'number'
                            ? val.toLocaleString(undefined, { maximumFractionDigits: 2 })
                            : String(val ?? '-')}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
