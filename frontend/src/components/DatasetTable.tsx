import React, { useState } from 'react';
import { Search } from 'lucide-react';

interface DatasetTableProps {
  records: Record<string, any>[];
  totalCount: number;
}

export const DatasetTable: React.FC<DatasetTableProps> = ({ records, totalCount }) => {
  const [filterText, setFilterText] = useState('');

  if (!records || records.length === 0) {
    return <div style={{ color: 'var(--text-muted)' }}>No records loaded.</div>;
  }

  const columns = Object.keys(records[0]);

  const filteredRecords = records.filter((r) => {
    if (!filterText) return true;
    return Object.values(r).some((val) =>
      String(val).toLowerCase().includes(filterText.toLowerCase())
    );
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', width: '320px' }}>
          <div style={{ position: 'relative', width: '100%' }}>
            <Search
              size={15}
              color="var(--text-muted)"
              style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)' }}
            />
            <input
              type="text"
              placeholder="Search records in memory..."
              className="input-field"
              value={filterText}
              onChange={(e) => setFilterText(e.target.value)}
              style={{ paddingLeft: '36px', height: '38px', fontSize: '0.85rem' }}
            />
          </div>
        </div>

        <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
          Showing {filteredRecords.length} of {totalCount} records
        </div>
      </div>

      <div className="data-table-container">
        <table className="data-table">
          <thead>
            <tr>
              {columns.map((col) => (
                <th key={col}>{col.replace(/_/g, ' ')}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filteredRecords.slice(0, 50).map((row, rowIdx) => (
              <tr key={rowIdx}>
                {columns.map((col) => {
                  const val = row[col];
                  return (
                    <td key={col}>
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
    </div>
  );
};
