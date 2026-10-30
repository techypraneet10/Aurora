import { useState, useEffect, useCallback } from 'react';
import { apiService } from '../services/api';
import type { AnalyticsOverview, DatasetSummaryResponse } from '../types';

export function useAnalytics(dataset = 'sample_orders.csv') {
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [summary, setSummary] = useState<DatasetSummaryResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const fetchAnalytics = useCallback(async () => {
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
  }, [dataset]);

  useEffect(() => {
    fetchAnalytics();
  }, [fetchAnalytics]);

  return { overview, summary, loading, error, refreshAnalytics: fetchAnalytics };
}
