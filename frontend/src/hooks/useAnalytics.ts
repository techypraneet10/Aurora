import { useState, useEffect, useCallback } from 'react';
import { apiService } from '../services/api';
import type { AnalyticsOverview, DatasetSummaryResponse } from '../types';

export function useAnalytics(dataset = 'sample_orders.csv', enabled = true) {
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [summary, setSummary] = useState<DatasetSummaryResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const fetchAnalytics = useCallback(async () => {
    if (!enabled) return;
    setLoading(true);
    setError(null);
    try {
      const [overviewData, summaryData] = await Promise.all([
        apiService.getAnalyticsOverview(dataset),
        apiService.getDatasetSummary(dataset),
      ]);
      setOverview(overviewData);
      setSummary(summaryData);
    } catch (err: any) {
      setError(err.message || 'Failed to load analytics.');
    } finally {
      setLoading(false);
    }
  }, [dataset, enabled]);

  useEffect(() => {
    if (!enabled) {
      setOverview(null);
      setSummary(null);
      setLoading(false);
      return;
    }
    fetchAnalytics();
  }, [fetchAnalytics, enabled]);

  return { overview, summary, loading, error, refreshAnalytics: fetchAnalytics };
}
