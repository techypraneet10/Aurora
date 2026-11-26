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

  // Integrated insight & visual analysis payload from LangGraph workflow
  question?: string;
  generated_sql?: string;
  direct_answer?: string;
  key_insights?: string[];
  business_implications?: string[];
  trends_and_patterns?: string;
  anomalies?: AnomalyItem[];
  suggested_questions?: string[];
  statistical_summary?: Record<string, any>;
  chart_config?: ChartConfig | null;
  records?: Record<string, any>[];
  columns?: string[];
  row_count?: number;
  execution_time_ms?: number;
  generation_time_ms?: number;
  analysis_time_ms?: number;
  total_time_ms?: number;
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

export interface TableInfo {
  table_name: string;
  row_count: number;
  column_count: number;
  columns: string[];
  primary_key?: string[] | null;
}

export interface DatasetStatusResponse {
  status: 'ready' | 'partial' | 'uninitialized';
  total_tables: number;
  expected_tables: number;
  total_records: number;
  database_size_mb: number;
  tables: TableInfo[];
}

export interface ColumnMetadata {
  name: string;
  type: string;
  nullable: boolean;
  is_primary_key: boolean;
}

export interface ForeignKeyRelation {
  column: string;
  referred_table: string;
  referred_column: string;
}

export interface TableSchemaDetail {
  table_name: string;
  row_count: number;
  column_count: number;
  columns: ColumnMetadata[];
  foreign_keys: ForeignKeyRelation[];
  sample_records: Record<string, any>[];
}

export interface SchemaRelationship {
  parent_table: string;
  parent_column: string;
  child_table: string;
  child_column: string;
  type: string;
  description: string;
}

export interface FullSchemaResponse {
  tables: Record<string, TableSchemaDetail>;
  relationships: SchemaRelationship[];
  revenue_semantics: Record<string, any>;
}

export interface TablePreviewResponse {
  table_name: string;
  total_rows: number;
  limit: number;
  offset: number;
  columns: { name: string; type: string }[];
  records: Record<string, any>[];
}

export interface SQLAskResponse {
  question: string;
  sql: string;
  status: 'success' | 'error';
  columns: string[];
  records: Record<string, any>[];
  row_count: number;
  execution_time_ms: number;
  generation_time_ms: number;
  total_time_ms: number;
  attempts: number;
  correction_history?: Record<string, any>[];
  error?: string | null;
}

export interface SuggestedQuestion {
  id: string;
  category: string;
  question: string;
  description: string;
  badge?: string | null;
}

export interface SQLValidateResponse {
  sql: string;
  is_valid: boolean;
  error?: string | null;
  statement_type?: string | null;
  referenced_tables: string[];
}

export interface AnomalyItem {
  column?: string;
  value?: any;
  label?: string;
  type?: string;
  description: string;
}

export interface ChartSeries {
  key: string;
  name: string;
  color?: string;
}

export interface ChartConfig {
  chart_type: 'bar' | 'line' | 'area' | 'pie' | 'kpi' | 'none';
  title: string;
  x_axis?: string | null;
  y_axis?: string | null;
  labels: string[];
  series: ChartSeries[];
  data: Record<string, any>[];
  available_chart_types: string[];
  summary_kpi?: {
    label: string;
    value: number | string;
  } | null;
}

export interface InsightResponse {
  question: string;
  generated_sql: string;
  direct_answer: string;
  key_insights: string[];
  business_implications: string[];
  trends_and_patterns: string;
  anomalies: AnomalyItem[];
  suggested_questions: string[];
  statistical_summary: Record<string, any>;
  chart_config?: ChartConfig | null;
  records: Record<string, any>[];
  columns: string[];
  row_count: number;
  execution_time_ms: number;
  generation_time_ms: number;
  analysis_time_ms: number;
  total_time_ms: number;
  status: 'success' | 'error';
  error?: string | null;
}

export interface HistoryEntry {
  id: string;
  question: string;
  timestamp: string;
  chartType: string;
  rowCount: number;
  response: AgentRunResponse;
}

