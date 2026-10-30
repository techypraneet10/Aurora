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
} from 'lucide-react';
import { apiService } from '../services/api';
import type {
  DatasetStatusResponse,
  DatasetSummaryResponse,
  FullSchemaResponse,
  TablePreviewResponse,
} from '../types';

interface DatasetExplorerProps {
  summary: DatasetSummaryResponse | null;
}

export const DatasetExplorer: React.FC<DatasetExplorerProps> = () => {
  const [datasetStatus, setDatasetStatus] = useState<DatasetStatusResponse | null>(null);
  const [schemaData, setSchemaData] = useState<FullSchemaResponse | null>(null);
  const [selectedTable, setSelectedTable] = useState<string>('orders');
  const [tablePreview, setTablePreview] = useState<TablePreviewResponse | null>(null);
  const [loadingPreview, setLoadingPreview] = useState<boolean>(false);
  const [ingesting, setIngesting] = useState<boolean>(false);
  const [offset, setOffset] = useState<number>(0);
  const [filterQuery, setFilterQuery] = useState<string>('');
  const limit = 50;

  // 1. Load dataset status and schema on mount
  useEffect(() => {
    async function loadMetadata() {
      try {
        const [status, schema] = await Promise.all([
          apiService.getDatasetStatus(),
          apiService.getDatasetSchema(),
        ]);
        setDatasetStatus(status);
        setSchemaData(schema);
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
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '6px' }}>
              <FileSpreadsheet size={22} color="var(--aurora-cyan)" />
              <h2 style={{ fontSize: '1.45rem' }}>Olist Brazilian E-Commerce Database</h2>
              <span
                style={{
                  fontSize: '0.72rem',
                  padding: '3px 9px',
                  borderRadius: '999px',
                  background: 'rgba(0, 245, 160, 0.15)',
                  color: 'var(--aurora-emerald)',
                  fontWeight: 600,
                }}
              >
                SQLite Ingestion Ready
              </span>
            </div>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.88rem' }}>
              All 9 original Brazilian E-Commerce CSV files loaded into high-performance SQLite.
              Preserves 100% of historical records, date timestamps, and relationship indexes.
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '24px' }}>
            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--aurora-cyan)' }}>
                {datasetStatus ? datasetStatus.total_records.toLocaleString() : '1,550,922'}
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Total Ingested Records
              </div>
            </div>

            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--aurora-blue)' }}>
                {datasetStatus ? datasetStatus.total_tables : 9} / 9
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Relational Tables
              </div>
            </div>

            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--aurora-violet)' }}>
                {datasetStatus ? `${datasetStatus.database_size_mb} MB` : '179 MB'}
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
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
        <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '10px', textTransform: 'uppercase' }}>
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
                  borderRadius: 'var(--radius-md)',
                  fontSize: '0.85rem',
                  fontWeight: isSelected ? 700 : 500,
                  background: isSelected
                    ? 'linear-gradient(90deg, rgba(0, 242, 254, 0.2) 0%, rgba(121, 40, 202, 0.2) 100%)'
                    : 'rgba(255, 255, 255, 0.03)',
                  border: isSelected
                    ? '1px solid rgba(0, 242, 254, 0.5)'
                    : '1px solid var(--border-subtle)',
                  color: isSelected ? 'var(--aurora-cyan)' : 'var(--text-secondary)',
                }}
              >
                <span>{t.table_name}</span>
                <span
                  style={{
                    fontSize: '0.72rem',
                    padding: '2px 6px',
                    borderRadius: '4px',
                    background: 'rgba(255, 255, 255, 0.06)',
                    color: isSelected ? '#fff' : 'var(--text-muted)',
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
              <Layers size={18} color="var(--aurora-blue)" />
              <h3 style={{ fontSize: '1.15rem' }}>
                Schema Architecture: <span style={{ color: 'var(--aurora-cyan)' }}>{selectedTable}</span>
              </h3>
            </div>
            <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
              {currentTableDetail.column_count} Columns • {currentTableDetail.row_count.toLocaleString()} Records
            </span>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '10px' }}>
            {currentTableDetail.columns.map((c) => (
              <div
                key={c.name}
                style={{
                  background: 'rgba(255, 255, 255, 0.02)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-sm)',
                  padding: '10px 12px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  {c.is_primary_key && (
                    <span title="Primary Key" style={{ display: 'inline-flex' }}>
                      <Key size={13} color="var(--aurora-amber)" />
                    </span>
                  )}
                  <span style={{ fontSize: '0.84rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                    {c.name}
                  </span>
                </div>
                <span
                  style={{
                    fontSize: '0.72rem',
                    fontFamily: 'var(--font-mono)',
                    padding: '2px 5px',
                    borderRadius: '4px',
                    background: 'rgba(79, 172, 254, 0.08)',
                    color: 'var(--aurora-blue)',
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
          border: '1px solid rgba(246, 211, 101, 0.3)',
          background: 'rgba(246, 211, 101, 0.03)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '10px' }}>
          <AlertTriangle size={18} color="var(--aurora-amber)" />
          <h3 style={{ fontSize: '1.05rem', color: 'var(--aurora-amber)' }}>
            Entity Relationships & Critical Revenue Calculation Guidance
          </h3>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '16px', fontSize: '0.85rem' }}>
          <div>
            <div style={{ fontWeight: 600, color: 'var(--text-primary)', marginBottom: 4 }}>
              1. Gross Payment Volume (GMV):
            </div>
            <code style={{ display: 'block', padding: '6px 10px', background: 'rgba(0,0,0,0.4)', borderRadius: 4, marginBottom: 4 }}>
              SELECT SUM(payment_value) FROM order_payments
            </code>
            <span style={{ color: 'var(--text-secondary)' }}>
              Represents total cashflow received from customers, including freight and credit installment splits.
            </span>
          </div>

          <div>
            <div style={{ fontWeight: 600, color: 'var(--text-primary)', marginBottom: 4 }}>
              2. Product Merchandise Sales:
            </div>
            <code style={{ display: 'block', padding: '6px 10px', background: 'rgba(0,0,0,0.4)', borderRadius: 4, marginBottom: 4 }}>
              SELECT SUM(price) FROM order_items
            </code>
            <span style={{ color: 'var(--text-secondary)' }}>
              Represents product catalog sales (excluding freight). With freight: <code>SUM(price) + SUM(freight_value)</code>.
            </span>
          </div>

          <div style={{ gridColumn: '1 / -1' }}>
            <div style={{ fontWeight: 600, color: 'var(--aurora-coral)', marginBottom: 4 }}>
              ⚠️ Critical 1:Many Join Caution (Cartesian Inflation):
            </div>
            <p style={{ color: 'var(--text-secondary)', lineHeight: 1.5 }}>
              Orders have a <strong>1-to-many relationship with order_items</strong> (multiple items per order) and a{' '}
              <strong>1-to-many relationship with order_payments</strong> (split payment methods).
              Never directly join <code>order_items</code> and <code>order_payments</code> simultaneously without pre-aggregation,
              as it multiplies payment amounts by item counts.
            </p>
          </div>
        </div>
      </div>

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
            Querying SQLite table '{selectedTable}'...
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
