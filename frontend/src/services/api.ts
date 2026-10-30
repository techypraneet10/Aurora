import type {
  AgentRunResponse,
  AnalyticsOverview,
  ClusteringResponse,
  DatasetStatusResponse,
  DatasetSummaryResponse,
  FullSchemaResponse,
  HealthResponse,
  TableInfo,
  TablePreviewResponse,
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

  /**
   * Fetches real-time status of all 9 Olist tables in SQLite.
   */
  async getDatasetStatus(): Promise<DatasetStatusResponse> {
    const res = await fetch(`${API_BASE_URL}/dataset/status`);
    return handleResponse<DatasetStatusResponse>(res);
  },

  /**
   * Lists all discovered database tables with row and column counts.
   */
  async getDatasetTables(): Promise<TableInfo[]> {
    const res = await fetch(`${API_BASE_URL}/dataset/tables`);
    return handleResponse<TableInfo[]>(res);
  },

  /**
   * Fetches full database schema, entity relationships, and revenue semantics.
   */
  async getDatasetSchema(): Promise<FullSchemaResponse> {
    const res = await fetch(`${API_BASE_URL}/dataset/schema`);
    return handleResponse<FullSchemaResponse>(res);
  },

  /**
   * Previews records from any of the 9 Olist tables.
   */
  async getTablePreview(
    tableName: string,
    limit = 50,
    offset = 0,
    search?: string
  ): Promise<TablePreviewResponse> {
    let url = `${API_BASE_URL}/dataset/preview/${encodeURIComponent(tableName)}?limit=${limit}&offset=${offset}`;
    if (search) {
      url += `&search=${encodeURIComponent(search)}`;
    }
    const res = await fetch(url);
    return handleResponse<TablePreviewResponse>(res);
  },

  /**
   * Re-triggers or executes ingestion of all 9 Olist CSV files into SQLite.
   */
  async triggerIngestion(force = false) {
    const res = await fetch(`${API_BASE_URL}/dataset/ingest?force=${force}`, {
      method: 'POST',
    });
    return handleResponse<any>(res);
  },
};
