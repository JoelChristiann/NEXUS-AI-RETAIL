import type {
  ActivityListResponse,
  AgentReply,
  AgentSpecView,
  ExecutionResult,
  WorkflowDetail,
  WorkflowSummary,
  AnalyticsResult,
  Approval,
  ApprovalListResponse,
  ApprovalStatus,
  AuthResponse,
  AuthUser,
  Campaign,
  CampaignCreateRequest,
  CampaignListResponse,
  Dataset,
  DatasetListResponse,
  DatasetMapping,
  DashboardSummary,
  Product,
  ProductInput,
  ProductListResponse,
  RiskLevel,
  SaleListResponse,
  ValidationResult,
} from '../types/api'

const RAW_API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1').trim().replace(/\/+$/, '')
const API_BASE_URL = RAW_API_URL.endsWith('/api/v1') ? RAW_API_URL : `${RAW_API_URL}/api/v1`
const API_ROOT_URL = API_BASE_URL.replace(/\/api\/v1\/?$/, '')
const TOKEN_KEY = 'nexus-ai-token'

export const SESSION_EXPIRED_EVENT = 'nexus:session-expired'

export const tokenStore = {
  get(): string | null {
    try {
      return window.localStorage.getItem(TOKEN_KEY)
    } catch {
      return null
    }
  },
  set(token: string) {
    try {
      window.localStorage.setItem(TOKEN_KEY, token)
    } catch {
      // Penyimpanan browser tidak tersedia; sesi hanya berlaku sampai halaman ditutup.
    }
  },
  clear() {
    try {
      window.localStorage.removeItem(TOKEN_KEY)
    } catch {
      // Abaikan jika penyimpanan browser tidak tersedia.
    }
  },
}

interface RequestOptions extends RequestInit {
  auth?: boolean
}

async function request<T>(path: string, { auth = true, headers, ...init }: RequestOptions = {}): Promise<T> {
  const requestHeaders = new Headers(headers)
  const token = tokenStore.get()
  if (auth && token) requestHeaders.set('Authorization', `Bearer ${token}`)

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers: requestHeaders })
  } catch {
    const isLocal = API_ROOT_URL.includes('localhost') || API_ROOT_URL.includes('127.0.0.1')
    throw new Error(
      isLocal
        ? 'Tidak dapat terhubung ke backend. Pastikan FastAPI berjalan di http://localhost:8000.'
        : 'Tidak dapat terhubung ke server backend. Jika baru dibuka setelah idle, tunggu sekitar 30–50 detik hingga server aktif lalu coba lagi.'
    )
  }

  if (!response.ok) {
    if (response.status === 401 && auth) {
      tokenStore.clear()
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
    }
    let message = `Request gagal (${response.status}).`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') message = body.detail
    } catch {
      // Pertahankan pesan default jika respons bukan JSON.
    }
    throw new Error(message)
  }

  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

function jsonBody(method: 'POST' | 'PATCH', body: unknown): RequestInit {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }
}

export interface HealthStatus {
  status: 'ok' | 'degraded'
  service: string
  version: string
  database: 'connected' | 'unavailable'
  database_engine: string
}

export const api = {
  health: async (): Promise<HealthStatus> => {
    const response = await fetch(`${API_ROOT_URL}/health`)
    if (!response.ok) throw new Error('Backend tidak tersedia')
    return response.json() as Promise<HealthStatus>
  },

  register: (name: string, email: string, password: string) =>
    request<AuthResponse>('/auth/register', { ...jsonBody('POST', { name, email, password }), auth: false }),
  login: (email: string, password: string) =>
    request<AuthResponse>('/auth/login', { ...jsonBody('POST', { email, password }), auth: false }),
  me: () => request<AuthUser>('/me'),
  updateProfile: (payload: { name?: string; workspace_name?: string }) =>
    request<AuthUser>('/me', jsonBody('PATCH', payload)),
  changePassword: (current_password: string, new_password: string) =>
    request<{ status: string }>('/me/password', jsonBody('POST', { current_password, new_password })),

  listDatasets: () => request<DatasetListResponse>('/datasets'),
  uploadDataset: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Dataset>('/datasets/upload', { method: 'POST', body: form })
  },
  getDataset: (id: string) => request<Dataset>(`/datasets/${id}`),
  renameDataset: (id: string, filename: string) =>
    request<Dataset>(`/datasets/${id}`, jsonBody('PATCH', { filename })),
  deleteDataset: (id: string) => request<void>(`/datasets/${id}`, { method: 'DELETE' }),
  validateDataset: (id: string, mapping: DatasetMapping) =>
    request<ValidationResult>(`/datasets/${id}/validate`, jsonBody('POST', { mapping })),
  analyzeDataset: (id: string) =>
    request<AnalyticsResult>(`/datasets/${id}/analytics`, { method: 'POST' }),

  listProducts: (q = '') =>
    request<ProductListResponse>(`/products${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`),
  createProduct: (payload: ProductInput) => request<Product>('/products', jsonBody('POST', payload)),
  updateProduct: (id: string, payload: Partial<ProductInput>) =>
    request<Product>(`/products/${id}`, jsonBody('PATCH', payload)),
  deleteProduct: (id: string) => request<void>(`/products/${id}`, { method: 'DELETE' }),

  createCampaign: (payload: CampaignCreateRequest) =>
    request<Campaign>('/campaigns', jsonBody('POST', payload)),
  listCampaigns: () => request<CampaignListResponse>('/campaigns'),
  getCampaign: (id: string) => request<Campaign>(`/campaigns/${id}`),
  deleteCampaign: (id: string) => request<void>(`/campaigns/${id}`, { method: 'DELETE' }),

  dashboard: () => request<DashboardSummary>('/dashboard'),
  listSales: () => request<SaleListResponse>('/sales'),
  listApprovals: (status?: ApprovalStatus) =>
    request<ApprovalListResponse>(`/approvals${status ? `?status=${status}` : ''}`),
  createApproval: (payload: { type: string; title: string; risk: RiskLevel }) =>
    request<Approval>('/approvals', jsonBody('POST', payload)),
  approveApproval: (id: string) => request<Approval>(`/approvals/${id}/approve`, { method: 'POST' }),
  rejectApproval: (id: string) => request<Approval>(`/approvals/${id}/reject`, { method: 'POST' }),
  listActivity: () => request<ActivityListResponse>('/activity'),
  chat: (message: string) => request<AgentReply>('/agent/chat', jsonBody('POST', { message })),
  listWorkflows: () => request<{ items: WorkflowSummary[]; total: number }>('/workflows'),
  getWorkflow: (id: string) => request<WorkflowDetail>(`/workflows/${id}`),
  createWorkflow: (payload: { dataset_id: string; goal: string; channels: string[] }) =>
    request<WorkflowDetail>('/workflows', jsonBody('POST', payload)),
  cancelWorkflow: (id: string) => request<WorkflowDetail>(`/workflows/${id}/cancel`, { method: 'POST' }),
  listAgents: () => request<{ items: AgentSpecView[] }>('/agents'),
  executeApproval: (id: string) => request<ExecutionResult>(`/approvals/${id}/execute`, { method: 'POST' }),
  seedDemo: () => request<{ message: string; products: number; sales: number; approvals: number }>('/demo/seed', { method: 'POST' }),
  seedDemoYear: () => request<{ message: string; sales: number; months: number }>('/demo/seed-year', { method: 'POST' }),
  filteredSummary: (startDate: string, endDate: string) =>
    request<{ summary: { transactions: number; units_sold: number; total_revenue: number; top_products: { product: string; revenue: number; units_sold: number }[] } }>(`/monitoring/filtered-summary?start_date=${startDate}&end_date=${endDate}`),
  dailySnapshot: (snapshotDate: string) =>
    request<{ id: string; date: string; metrics: { transactions: number; units_sold: number; total_revenue: number; estimated_profit: number; profit_margin_percent: number; top_products: { product: string; revenue: number; units_sold: number }[] } }>('/monitoring/daily-snapshot?' + new URLSearchParams({ snapshot_date: snapshotDate }).toString(), { method: 'POST' }),
  monthlyEvaluation: (year: number, month: number) =>
    request<{ id: string; year: number; month: number; evaluation: { transactions: number; units_sold: number; total_revenue: number; top_products: { product: string; revenue: number; units_sold: number }[] } }>(`/monitoring/monthly-evaluation?year=${year}&month=${month}`, { method: 'POST' }),
}

export function formatCurrency(value: number): string {
  return new Intl.NumberFormat('id-ID', {
    style: 'currency', currency: 'IDR', maximumFractionDigits: 0,
  }).format(value)
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat('id-ID', { maximumFractionDigits: 0 }).format(value)
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
