import type {
  AgentRunResponse,
  AnalyticsOverview,
  ClusteringResponse,
  DatasetSummaryResponse,
  HealthResponse,
} from '../types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const errorText = await res.text();
    let detail = errorText;
    try {
      const parsed = JSON.parse(errorText);
      detail = parsed.detail || errorText;
    } catch {
      // Keep raw text
    }
    throw new Error(detail || `HTTP error ${res.status}: ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const apiService = {
  /**
   * Fetches health and environment status of the AURORA backend.
   */
  async getHealth(): Promise<HealthResponse> {
    const res = await fetch(`${API_BASE_URL}/health`);
    return handleResponse<HealthResponse>(res);
  },

  /**
   * Fetches high-level executive business intelligence KPIs.
   */
  async getAnalyticsOverview(dataset = 'sample_orders.csv'): Promise<AnalyticsOverview> {
    const res = await fetch(`${API_BASE_URL}/analytics/overview?dataset=${encodeURIComponent(dataset)}`);
    return handleResponse<AnalyticsOverview>(res);
  },

  /**
   * Fetches exploratory data analysis profile and correlations.
   */
  async getDatasetSummary(dataset = 'sample_orders.csv'): Promise<DatasetSummaryResponse> {
    const res = await fetch(`${API_BASE_URL}/analytics/summary?dataset=${encodeURIComponent(dataset)}`);
    return handleResponse<DatasetSummaryResponse>(res);
  },

  /**
   * Fetches preview rows from the dataset.
   */
  async getOrders(dataset = 'sample_orders.csv', limit = 50, offset = 0) {
    const res = await fetch(
      `${API_BASE_URL}/analytics/orders?dataset=${encodeURIComponent(dataset)}&limit=${limit}&offset=${offset}`
    );
    return handleResponse<{ total: number; limit: number; offset: number; records: Record<string, any>[] }>(res);
  },

  /**
   * Fetches Scikit-Learn KMeans clustering segments.
   */
  async getClustering(dataset = 'sample_orders.csv', clusters = 3): Promise<ClusteringResponse> {
    const res = await fetch(
      `${API_BASE_URL}/analytics/clustering?dataset=${encodeURIComponent(dataset)}&clusters=${clusters}`
    );
    return handleResponse<ClusteringResponse>(res);
  },

  /**
   * Triggers the multi-agent LangGraph autonomous research workflow.
   */
  async runAgentWorkflow(query: string, dataset = 'sample_orders.csv'): Promise<AgentRunResponse> {
    const res = await fetch(`${API_BASE_URL}/agents/run`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ query, dataset_name: dataset }),
    });
    return handleResponse<AgentRunResponse>(res);
  },

  /**
   * Fetches historical research sessions.
   */
  async getSessions(limit = 10) {
    const res = await fetch(`${API_BASE_URL}/agents/sessions?limit=${limit}`);
    return handleResponse<any[]>(res);
  },
};
