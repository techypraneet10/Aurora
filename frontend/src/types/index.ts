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

export interface SemanticTableEntry {
  table_name: string;
  business_description: string;
  primary_key: string[];
  composite_keys: string[][];
  table_grain: string;
  record_count: number;
  supported_joins: string[];
  access_classification: string;
  data_quality_notes?: string | null;
}

export interface SemanticMetricEntry {
  metric_id: string;
  business_name: string;
  description: string;
  formula: string;
  postgres_formula: string;
  source_tables: string[];
  aggregation_grain: string;
  approved_dimensions: string[];
  required_filters: string[];
  allowed_join_paths: string[];
  unit: string;
  version: string;
  business_assumptions: string;
  null_handling: string;
  denominator_definition?: string | null;
}

export interface SemanticRelationshipEntry {
  relationship_id: string;
  source_table: string;
  destination_table: string;
  join_keys: string[];
  cardinality: string;
  optional: boolean;
  approved_join_direction: string;
  allowed_join_types: string[];
  aggregation_grain: string;
  pre_aggregation_required: boolean;
  notes: string;
}

export interface SemanticGlossaryEntry {
  term: string;
  aliases: string[];
  canonical_metric_id?: string | null;
  definition: string;
  distinction_note: string;
  ambiguous_terms: string[];
}

export interface UnsafePatternRule {
  rule_id: string;
  tables_involved: string[];
  hazard_type: string;
  description: string;
  recommended_pattern: string;
}

export interface SemanticCatalog {
  catalog_version: string;
  generated_at: string;
  dataset: {
    dataset_id: string;
    dataset_name: string;
    dataset_version: string;
    source: string;
    dataset_checksum: string;
    ingestion_timestamp: string;
    historical_date_coverage: string;
    record_count: number;
    data_quality_status: string;
  };
  tables: SemanticTableEntry[];
  relationships: SemanticRelationshipEntry[];
  metrics: SemanticMetricEntry[];
  glossary: SemanticGlossaryEntry[];
  unsafe_patterns: UnsafePatternRule[];
}

export interface SchemaDriftResponse {
  dialect: string;
  catalog_version: string;
  drift_detected: boolean;
  missing_in_db: string[];
  row_count_diffs: Record<string, { catalog_expected: number; live_actual: number }>;
}

export interface InvestigationStageTelemetry {
  stage_number: number;
  stage_name: string;
  status: string;
  duration_ms: number;
  decision_summary: string;
  step_ids: string[];
  retries: number;
  fallback_used: boolean;
}

export interface EvidenceRecordItem {
  evidence_id: string;
  run_id: string;
  step_id: string;
  result_id: string;
  metric_id: string;
  metric_version: string;
  dataset_version: string;
  catalog_version: string;
  source_cell: string;
  source_value: any;
  applied_filters: Record<string, any>;
  time_period?: string | null;
  comparison_period?: string | null;
  calculation_method: string;
  unit: string;
  sql_statement?: string | null;
  executed_at: string;
}

export interface ContributionItem {
  group: string;
  previous_value: number;
  current_value: number;
  absolute_change: number;
  pct_change?: number | null;
  contribution_to_net_change_pct?: number | null;
  current_share_pct?: number | null;
  status: string;
}

export interface ContributionAnalysis {
  dimension: string;
  previous_period: string;
  current_period: string;
  previous_total: number;
  current_total: number;
  overall_change: number;
  overall_pct_change?: number | null;
  sum_of_group_changes: number;
  reconciliation_delta: number;
  reconciled: boolean;
  ranking_rule: string;
  top_contributors: ContributionItem[];
  all_groups: ContributionItem[];
  missing_or_unattributed_count: number;
}

export interface InvestigationReport {
  run_id: string;
  status: string;
  execution_completeness: string;
  original_question: string;
  direct_answer: string;
  executive_summary: string;
  intent: Record<string, any>;
  clarification_questions: { key: string; label: string; options: string[]; recommended?: string | null }[];
  resolved_metrics: Record<string, any>[];
  investigation_scope: {
    dataset_id: string;
    dataset_version: string;
    catalog_version: string;
    dialect: string;
    historical_date_coverage: string;
  };
  comparison_periods: string[];
  plan?: {
    plan_id: string;
    objective: string;
    planner_mode: string;
    steps: {
      step_id: string;
      title: string;
      step_type: string;
      depends_on: string[];
      expected_grain: string;
    }[];
  } | null;
  step_results: Record<string, any>;
  kpi_cards: { label: string; value: string; metric_id: string }[];
  statistical_results: Record<string, any>;
  contribution_analysis?: ContributionAnalysis | null;
  chart_configs: ChartConfig[];
  evidence_records: EvidenceRecordItem[];
  insights?: {
    direct_answer: string;
    executive_summary: string;
    verified_findings: { claim: string; evidence_ids: string[] }[];
    statistical_observations: string[];
    possible_explanations: string[];
    business_recommendations: string[];
    data_limitations: string[];
    follow_up_questions: string[];
    rejected_claims: string[];
  } | null;
  data_quality_warnings: string[];
  follow_up_questions: string[];
  stage_telemetry: InvestigationStageTelemetry[];
  errors: string[];
  export_metadata: Record<string, any>;
  generated_sql?: string;
  records: Record<string, any>[];
  columns: string[];
}

export interface ServerAccessContext {
  user_id: string;
  email: string;
  full_name: string;
  workspace_id: string;
  workspace_slug: string;
  workspace_name: string;
  role: 'admin' | 'analyst' | 'viewer' | string;
  permissions: string[];
  authorized_datasets: string[];
  session_id: string;
  policy_version: string;
}

export interface WorkspaceOption {
  workspace_id: string;
  slug: string;
  name: string;
  role: string;
}

export interface WorkspaceMemberItem {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
}

export interface DatasetPermissionItem {
  dataset_id: string;
  allowed_tables: string[];
  allowed_metrics: string[];
  can_query: boolean;
  can_export: boolean;
}

export interface SecurityAuditEventItem {
  event_id: string;
  timestamp: string | null;
  principal_id: string | null;
  workspace_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  verdict: string;
  denial_reason: string | null;
  run_id: string | null;
  step_id: string | null;
  duration_ms: number | null;
}

export interface MCPStatusResponse {
  mcp_server: string;
  mcp_version: string;
  transport: string;
  tools: string[];
  workspace_id: string;
  policy_version: string;
}

export interface AuthCapabilities {
  google_enabled: boolean;
  apple_enabled: boolean;
  public_registration_enabled: boolean;
  self_service_workspace_enabled: boolean;
  smtp_configured: boolean;
}

export interface LoginResponse {
  access_token?: string;
  context?: ServerAccessContext;
  onboarding_required?: boolean;
  user?: {
    user_id: string;
    email: string;
    full_name: string;
  };
}

export interface OnboardingStatusResponse {
  onboarding_required: boolean;
  user: {
    user_id: string;
    email: string;
    full_name: string;
  };
  allow_self_service_workspace: boolean;
}



