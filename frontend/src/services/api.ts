import type {
  AgentRunResponse,
  AnalyticsOverview,
  ClusteringResponse,
  DatasetStatusResponse,
  DatasetSummaryResponse,
  FullSchemaResponse,
  HealthResponse,
  InvestigationReport,
  SchemaDriftResponse,
  SemanticCatalog,
  TableInfo,
  TablePreviewResponse,
  SQLAskResponse,
  SuggestedQuestion,
  SQLValidateResponse,
  InsightResponse,
  ServerAccessContext,
  WorkspaceOption,
  WorkspaceMemberItem,
  DatasetPermissionItem,
  SecurityAuditEventItem,
  MCPStatusResponse,
  AuthCapabilities,
  LoginResponse,
  OnboardingStatusResponse,
} from '../types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

// In-memory short-lived token (never stored in localStorage); paired with HttpOnly cookie
let _inMemoryToken: string | null = null;
let _onUnauthorized: (() => void) | null = null;

export function setUnauthorizedHandler(cb: () => void) {
  _onUnauthorized = cb;
}

async function apiFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers || {});
  if (_inMemoryToken && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${_inMemoryToken}`);
  }
  const res = await fetch(input, {
    ...init,
    headers,
    credentials: 'include',
  });
  if (
    res.status === 401 &&
    !input.includes('/auth/login') &&
    !input.includes('/auth/onboarding/status') &&
    _onUnauthorized
  ) {
    _inMemoryToken = null;
    _onUnauthorized();
  }
  return res;
}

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
    const res = await apiFetch(`${API_BASE_URL}/health`);
    return handleResponse<HealthResponse>(res);
  },

  /**
   * Fetches high-level executive business intelligence KPIs.
   */
  async getAnalyticsOverview(dataset = 'sample_orders.csv'): Promise<AnalyticsOverview> {
    const res = await apiFetch(`${API_BASE_URL}/analytics/overview?dataset=${encodeURIComponent(dataset)}`);
    return handleResponse<AnalyticsOverview>(res);
  },

  /**
   * Fetches exploratory data analysis profile and correlations.
   */
  async getDatasetSummary(dataset = 'sample_orders.csv'): Promise<DatasetSummaryResponse> {
    const res = await apiFetch(`${API_BASE_URL}/analytics/summary?dataset=${encodeURIComponent(dataset)}`);
    return handleResponse<DatasetSummaryResponse>(res);
  },

  /**
   * Fetches preview rows from the dataset.
   */
  async getOrders(dataset = 'sample_orders.csv', limit = 50, offset = 0) {
    const res = await apiFetch(
      `${API_BASE_URL}/analytics/orders?dataset=${encodeURIComponent(dataset)}&limit=${limit}&offset=${offset}`
    );
    return handleResponse<{ total: number; limit: number; offset: number; records: Record<string, any>[] }>(res);
  },

  /**
   * Fetches Scikit-Learn KMeans clustering segments.
   */
  async getClustering(dataset = 'sample_orders.csv', clusters = 3): Promise<ClusteringResponse> {
    const res = await apiFetch(
      `${API_BASE_URL}/analytics/clustering?dataset=${encodeURIComponent(dataset)}&clusters=${clusters}`
    );
    return handleResponse<ClusteringResponse>(res);
  },

  /**
   * Triggers the multi-agent LangGraph autonomous workflow (/api/v1/agents/run).
   * Executes the full pipeline: Planner -> SQL Agent -> Analyst -> Insight Generator -> Visualization -> Reporter.
   */
  async runAgentWorkflow(query: string, dataset = 'sample_orders.csv', maxRows = 500): Promise<AgentRunResponse> {
    const res = await apiFetch(`${API_BASE_URL}/agents/run`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ query, dataset_name: dataset, max_rows: maxRows }),
    });
    return handleResponse<AgentRunResponse>(res);
  },

  /**
   * Fetches historical research sessions.
   */
  async getSessions(limit = 20) {
    const res = await apiFetch(`${API_BASE_URL}/agents/sessions?limit=${limit}`);
    return handleResponse<any[]>(res);
  },

  /**
   * Fetches full historical research session details.
   */
  async getSession(sessionId: string) {
    const res = await apiFetch(`${API_BASE_URL}/agents/sessions/${encodeURIComponent(sessionId)}`);
    return handleResponse<any>(res);
  },

  /**
   * Fetches real-time status of all 9 Olist tables in SQLite.
   */
  async getDatasetStatus(): Promise<DatasetStatusResponse> {
    const res = await apiFetch(`${API_BASE_URL}/dataset/status`);
    return handleResponse<DatasetStatusResponse>(res);
  },

  /**
   * Lists all discovered database tables with row and column counts.
   */
  async getDatasetTables(): Promise<TableInfo[]> {
    const res = await apiFetch(`${API_BASE_URL}/dataset/tables`);
    return handleResponse<TableInfo[]>(res);
  },

  /**
   * Fetches full database schema, entity relationships, and revenue semantics.
   */
  async getDatasetSchema(): Promise<FullSchemaResponse> {
    const res = await apiFetch(`${API_BASE_URL}/dataset/schema`);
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
    const res = await apiFetch(url);
    return handleResponse<TablePreviewResponse>(res);
  },

  /**
   * Re-triggers or executes ingestion of all 9 Olist CSV files into SQLite.
   */
  async triggerIngestion(force = false) {
    const res = await apiFetch(`${API_BASE_URL}/dataset/ingest?force=${force}`, {
      method: 'POST',
    });
    return handleResponse<any>(res);
  },

  /**
   * Translates natural language question to verified SQLite SQL, validates via SQLGlot,
   * executes on read-only SQLite database, and returns results.
   */
  async askSql(question: string, maxRows = 500): Promise<SQLAskResponse> {
    const res = await apiFetch(`${API_BASE_URL}/sql/ask`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ question, max_rows: maxRows }),
    });
    return handleResponse<SQLAskResponse>(res);
  },

  /**
   * Fetches curated domain business questions for Olist analytics.
   */
  async getSuggestedQuestions(): Promise<SuggestedQuestion[]> {
    const res = await apiFetch(`${API_BASE_URL}/sql/suggested-questions`);
    return handleResponse<SuggestedQuestion[]>(res);
  },

  /**
   * Validates an SQL query against SQLGlot security policies.
   */
  async validateSql(sql: string): Promise<SQLValidateResponse> {
    const res = await apiFetch(`${API_BASE_URL}/sql/validate`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ sql }),
    });
    return handleResponse<SQLValidateResponse>(res);
  },

  /**
   * Executes query, calculates statistical summary with Pandas, and generates AI business insights via Gemini.
   */
  async getInsights(question: string, maxRows = 500): Promise<InsightResponse> {
    const res = await apiFetch(`${API_BASE_URL}/analysis/insights`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ question, max_rows: maxRows }),
    });
    return handleResponse<InsightResponse>(res);
  },

  /**
   * Downloads query results as a CSV file.
   */
  async downloadCsv(data: Partial<InsightResponse>, filename = 'aurora_query_results.csv'): Promise<void> {
    const res = await apiFetch(`${API_BASE_URL}/analysis/export/csv`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        question: data.question || '',
        generated_sql: data.generated_sql || '',
        direct_answer: data.direct_answer || '',
        key_insights: data.key_insights || [],
        business_implications: data.business_implications || [],
        records: data.records || [],
        columns: data.columns || [],
      }),
    });
    if (!res.ok) throw new Error('Failed to generate CSV download.');
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
  },

  /**
   * Downloads publication-ready executive PDF report.
   */
  async downloadPdfReport(data: Partial<InsightResponse>, filename = 'aurora_business_report.pdf'): Promise<void> {
    const res = await apiFetch(`${API_BASE_URL}/analysis/export/pdf`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        question: data.question || '',
        generated_sql: data.generated_sql || '',
        direct_answer: data.direct_answer || '',
        key_insights: data.key_insights || [],
        business_implications: data.business_implications || [],
        trends_and_patterns: data.trends_and_patterns || '',
        anomalies: data.anomalies || [],
        suggested_questions: data.suggested_questions || [],
        records: data.records || [],
        columns: data.columns || [],
      }),
    });
    if (!res.ok) throw new Error('Failed to generate PDF report.');
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
  },

  /**
   * Fetches the versioned Enterprise Semantic Catalog.
   */
  async getSemanticCatalog(): Promise<SemanticCatalog> {
    const res = await apiFetch(`${API_BASE_URL}/dataset/catalog`);
    return handleResponse<SemanticCatalog>(res);
  },

  /**
   * Fetches live schema drift and reconciliation status against the Semantic Catalog.
   */
  async getSchemaDrift(): Promise<SchemaDriftResponse> {
    const res = await apiFetch(`${API_BASE_URL}/dataset/drift`);
    return handleResponse<SchemaDriftResponse>(res);
  },

  async createInvestigation(
    question: string,
    clarificationAnswers: Record<string, any> = {},
    background = false
  ): Promise<InvestigationReport> {
    const res = await apiFetch(`${API_BASE_URL}/investigations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, clarification_answers: clarificationAnswers, background }),
    });
    return handleResponse<InvestigationReport>(res);
  },

  async getInvestigationStatus(runId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE_URL}/investigations/${runId}`);
    return handleResponse<any>(res);
  },

  async getInvestigationResult(runId: string): Promise<InvestigationReport> {
    const res = await apiFetch(`${API_BASE_URL}/investigations/${runId}/result`);
    return handleResponse<InvestigationReport>(res);
  },

  async clarifyInvestigation(runId: string, clarificationAnswers: Record<string, any>): Promise<InvestigationReport> {
    const res = await apiFetch(`${API_BASE_URL}/investigations/${runId}/clarify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ clarification_answers: clarificationAnswers }),
    });
    return handleResponse<InvestigationReport>(res);
  },

  async cancelInvestigation(runId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE_URL}/investigations/${runId}/cancel`, { method: 'POST' });
    return handleResponse<any>(res);
  },

  async listInvestigations(limit = 10): Promise<any[]> {
    const res = await apiFetch(`${API_BASE_URL}/investigations?limit=${limit}`);
    return handleResponse<any[]>(res);
  },

  async exportInvestigation(runId: string, fmt: 'csv' | 'pdf'): Promise<void> {
    const res = await apiFetch(`${API_BASE_URL}/investigations/${runId}/export/${fmt}`, { method: 'POST' });
    if (!res.ok) throw new Error(`Failed to export investigation ${fmt.toUpperCase()}.`);
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `aurora_investigation_${runId}.${fmt}`;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
  },

  // Phase 3: Authentication & Governance Endpoints
  async login(email: string, password: string, workspaceSlug?: string): Promise<LoginResponse> {
    const res = await apiFetch(`${API_BASE_URL}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, workspace_slug: workspaceSlug || undefined }),
    });
    const data = await handleResponse<LoginResponse>(res);
    if (data.access_token) {
      _inMemoryToken = data.access_token;
    }
    return data;
  },

  async getAuthCapabilities(): Promise<AuthCapabilities> {
    const res = await apiFetch(`${API_BASE_URL}/auth/capabilities`);
    return handleResponse<AuthCapabilities>(res);
  },

  async registerAccount(fullName: string, email: string, password: string): Promise<{ status: string; email: string; email_delivered: boolean; delivery_reason?: string; message: string }> {
    const res = await apiFetch(`${API_BASE_URL}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ full_name: fullName, email, password }),
    });
    return handleResponse(res);
  },

  async verifyEmail(token: string): Promise<{ status: string; email_verified: boolean; message: string }> {
    const res = await apiFetch(`${API_BASE_URL}/auth/verify-email`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token }),
    });
    return handleResponse(res);
  },

  async resendVerification(email: string): Promise<{ status: string; message: string }> {
    const res = await apiFetch(`${API_BASE_URL}/auth/resend-verification`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email }),
    });
    return handleResponse(res);
  },

  async forgotPassword(email: string): Promise<{ status: string; message: string }> {
    const res = await apiFetch(`${API_BASE_URL}/auth/forgot-password`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email }),
    });
    return handleResponse(res);
  },

  async resetPassword(token: string, newPassword: string): Promise<{ status: string; message: string }> {
    const res = await apiFetch(`${API_BASE_URL}/auth/reset-password`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token, new_password: newPassword }),
    });
    return handleResponse(res);
  },

  async getOnboardingStatus(): Promise<OnboardingStatusResponse> {
    const res = await apiFetch(`${API_BASE_URL}/auth/onboarding/status`);
    return handleResponse<OnboardingStatusResponse>(res);
  },

  async createOnboardingWorkspace(name: string, slug?: string): Promise<{ access_token: string; context: ServerAccessContext }> {
    const res = await apiFetch(`${API_BASE_URL}/auth/onboarding/create-workspace`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, slug: slug || undefined }),
    });
    const data = await handleResponse<{ access_token: string; context: ServerAccessContext }>(res);
    _inMemoryToken = data.access_token;
    return data;
  },

  async acceptOnboardingInvite(token: string): Promise<{ access_token: string; context: ServerAccessContext }> {
    const res = await apiFetch(`${API_BASE_URL}/auth/onboarding/accept-invite`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token }),
    });
    const data = await handleResponse<{ access_token: string; context: ServerAccessContext }>(res);
    _inMemoryToken = data.access_token;
    return data;
  },

  async onboardingLogout(): Promise<void> {
    try {
      await apiFetch(`${API_BASE_URL}/auth/onboarding/logout`, { method: 'POST' });
    } finally {
      _inMemoryToken = null;
    }
  },

  getGoogleOAuthStartUrl(): string {
    return `${API_BASE_URL}/auth/oauth/google/start`;
  },

  getAppleOAuthStartUrl(): string {
    return `${API_BASE_URL}/auth/oauth/apple/start`;
  },

  async logout(): Promise<void> {
    try {
      await apiFetch(`${API_BASE_URL}/auth/logout`, { method: 'POST' });
    } finally {
      _inMemoryToken = null;
    }
  },

  async getMe(): Promise<{ context: ServerAccessContext; workspaces: WorkspaceOption[] }> {
    const res = await apiFetch(`${API_BASE_URL}/auth/me`);
    return handleResponse<{ context: ServerAccessContext; workspaces: WorkspaceOption[] }>(res);
  },

  async switchWorkspace(workspaceId: string): Promise<{ access_token: string; context: ServerAccessContext }> {
    const res = await apiFetch(`${API_BASE_URL}/auth/switch-workspace`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ workspace_id: workspaceId }),
    });
    const data = await handleResponse<{ access_token: string; context: ServerAccessContext }>(res);
    _inMemoryToken = data.access_token;
    return data;
  },

  async getGovernanceMembers(): Promise<WorkspaceMemberItem[]> {
    const res = await apiFetch(`${API_BASE_URL}/governance/members`);
    return handleResponse<WorkspaceMemberItem[]>(res);
  },

  async upsertGovernanceMember(email: string, role: string): Promise<any> {
    const res = await apiFetch(`${API_BASE_URL}/governance/members`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, role }),
    });
    return handleResponse<any>(res);
  },

  async getDatasetPermissions(): Promise<DatasetPermissionItem[]> {
    const res = await apiFetch(`${API_BASE_URL}/governance/dataset-permissions`);
    return handleResponse<DatasetPermissionItem[]>(res);
  },

  async upsertDatasetPermission(payload: DatasetPermissionItem): Promise<any> {
    const res = await apiFetch(`${API_BASE_URL}/governance/dataset-permissions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<any>(res);
  },

  async getSecurityAuditEvents(limit = 50): Promise<SecurityAuditEventItem[]> {
    const res = await apiFetch(`${API_BASE_URL}/governance/audit-events?limit=${limit}`);
    return handleResponse<SecurityAuditEventItem[]>(res);
  },

  async getMcpStatus(): Promise<MCPStatusResponse> {
    const res = await apiFetch(`${API_BASE_URL}/governance/mcp-status`);
    return handleResponse<MCPStatusResponse>(res);
  },

  // Phase 4: LLMOps & Benchmark Evaluation Endpoints
  async getLlmopsOverview(): Promise<any> {
    const res = await apiFetch(`${API_BASE_URL}/llmops/overview`);
    return handleResponse<any>(res);
  },

  async getLlmopsTraces(limit = 30): Promise<any[]> {
    const res = await apiFetch(`${API_BASE_URL}/llmops/traces?limit=${limit}`);
    return handleResponse<any[]>(res);
  },

  async getLlmopsBenchmarks(): Promise<any[]> {
    const res = await apiFetch(`${API_BASE_URL}/llmops/benchmarks`);
    return handleResponse<any[]>(res);
  },

  async getLlmopsBenchmarkCases(benchmarkRunId: string): Promise<any[]> {
    const res = await apiFetch(`${API_BASE_URL}/llmops/benchmarks/${benchmarkRunId}/cases`);
    return handleResponse<any[]>(res);
  },
};
