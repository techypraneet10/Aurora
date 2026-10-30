export interface GeminiConfigStatus {
  configured: boolean;
  model: string;
  status_message: string;
}

export interface DatabaseStatus {
  connected: boolean;
  dialect: string;
  error?: string | null;
}

export interface DatasetStatus {
  available: boolean;
  data_dir: string;
  sample_orders_found: boolean;
  record_count: number;
}

export interface HealthResponse {
  status: 'healthy' | 'degraded';
  project: string;
  version: string;
  timestamp: string;
  environment: string;
  database: DatabaseStatus;
  gemini: GeminiConfigStatus;
  dataset: DatasetStatus;
  system: {
    python_version?: string;
    os_platform?: string;
    debug_mode?: boolean;
  };
}

export interface ColumnSummary {
  name: string;
  dtype: string;
  non_null_count: number;
  unique_count: number;
  sample_values: (string | number | null)[];
}

export interface NumericSummary {
  mean: number;
  std: number;
  min: number;
  q25: number;
  median: number;
  q75: number;
  max: number;
}

export interface DatasetSummaryResponse {
  dataset_name: string;
  total_rows: number;
  total_columns: number;
  columns: ColumnSummary[];
  numeric_summaries: Record<string, NumericSummary>;
  category_counts: Record<string, Record<string, number>>;
  correlations: Record<string, Record<string, number>>;
  sample_records: Record<string, any>[];
}

export interface AnalyticsOverview {
  total_orders: number;
  total_revenue: number;
  average_order_value: number;
  average_delivery_days: number;
  average_review_score: number;
  top_categories: { category: string; orders: number; revenue: number }[];
  state_distribution: { state: string; count: number }[];
  payment_distribution: { type: string; count: number }[];
}

export interface TraceStep {
  step_number: number;
  agent_role: 'planner' | 'analyst' | 'reporter' | string;
  thought_process?: string | null;
  action_taken?: string | null;
  observation_data?: string | null;
  execution_time_ms?: number | null;
}

export interface AgentRunResponse {
  session_id: string;
  status: string;
  query: string;
  dataset_name: string;
  plan: string[];
  findings: Record<string, any>[];
  report_markdown?: string | null;
  traces: TraceStep[];
  total_execution_time_ms: number;
  gemini_used: boolean;
  error?: string | null;
}

export interface ClusterSegment {
  cluster_id: number;
  size: number;
  avg_payment_value: number;
  avg_delivery_days: number;
}

export interface ClusteringResponse {
  status: string;
  clusters_count: number;
  segments: ClusterSegment[];
}
