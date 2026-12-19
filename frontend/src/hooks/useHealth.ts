import { useEffect, useState, useCallback } from 'react';
import { apiService } from '../services/api';
import type { HealthResponse } from '../types';

export function useHealth(pollIntervalMs = 30000, enabled = true) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const checkHealth = useCallback(async () => {
    if (!enabled) return;
    try {
      const data = await apiService.getHealth();
      setHealth(data);
      setError(null);
    } catch (err: any) {
      setError(err.message || 'Failed to connect to AURORA backend.');
    } finally {
      setLoading(false);
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled) {
      setLoading(false);
      return;
    }
    checkHealth();
    const interval = setInterval(checkHealth, pollIntervalMs);
    return () => clearInterval(interval);
  }, [checkHealth, pollIntervalMs, enabled]);

  return { health, loading, error, refreshHealth: checkHealth };
}
