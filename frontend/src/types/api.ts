export type ProductStatus = 'active' | 'inactive'

export type DatasetStatus = 'uploaded' | 'validated' | 'validation_failed'

export interface Dataset {
  id: string
  filename: string
  file_size: number
  file_type: string
  row_count: number
  columns: string[]
  status: DatasetStatus
  created_at: string
  preview: Record<string, unknown>[]
  auto_mapping: Record<string, string | null>
}

export interface DatasetListResponse {
  items: Dataset[]
  total: number
}

export interface DatasetMapping {
  transaction_date: string
  product_name: string
  quantity: string
  unit_price: string | null
  total_amount: string | null
  category: string | null
}

export interface ValidationResult {
  dataset_id: string
  status: string
  is_valid: boolean
  total_rows: number
  valid_rows: number
  invalid_rows: number
  errors: { row: number | null; column: string; message: string }[]
  warnings: string[]
  mapping: DatasetMapping
}

export interface AnalyticsResult {
  dataset_id: string
  dataset_name: string
  total_revenue: number
  units_sold: number
  transactions: number
  unique_products: number
  date_range: { start: string | null; end: string | null }
  top_products: { product: string; revenue: number; units_sold: number }[]
  sales_trend: { period: string; revenue: number }[]
  calculation_note: string
}

export interface AuthUser {
  id: string
  name: string
  email: string
  workspace_name: string
}

export interface Product {
  id: string
  name: string
  sku: string | null
  category: string | null
  unit_price: number
  cost_price: number
  stock: number
  reorder_level: number
  status: ProductStatus
  is_low_stock: boolean
  created_at: string
  updated_at: string
}

export interface ProductInput {
  name: string
  sku: string | null
  category: string | null
  unit_price: number
  cost_price: number
  stock: number
  reorder_level: number
  status: ProductStatus
}

export interface ProductListResponse {
  items: Product[]
  total: number
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: AuthUser
}

export interface CampaignStrategy {
  title: string
  summary: string
  target_audience: string
  key_message: string
}

export interface CampaignChannelContent {
  channel: string
  headline: string
  body: string
  cta: string
}

export interface CampaignCalendarItem {
  week: string
  focus: string
  action: string
}

export interface CampaignContent {
  strategy: CampaignStrategy
  channels: CampaignChannelContent[]
  content_calendar: CampaignCalendarItem[]
}

export interface CampaignBrief {
  goal: string
  channels: string[]
  total_revenue: number
  units_sold: number
  transactions: number
  unique_products: number
  date_range: { start: string | null; end: string | null }
  top_products: { product: string; revenue: number; units_sold: number; share_percent: number }[]
  best_month: { period: string; revenue: number } | null
  weakest_month: { period: string; revenue: number } | null
}

export interface CampaignVerification {
  status: 'passed' | 'needs_review'
  checked_numbers: number
  unverified_numbers: number[]
  missing_channels: string[]
  empty_fields: string[]
  checks: string[]
  generator_notes: string[]
}

export type CampaignGenerator = 'gemini' | 'fallback' | 'mixed'

export interface CampaignSummary {
  id: string
  dataset_id: string
  dataset_name: string
  goal: string
  channels: string[]
  generator: CampaignGenerator
  created_at: string
}

export interface Campaign extends CampaignSummary {
  brief: CampaignBrief
  content: CampaignContent
  verification: CampaignVerification
}

export interface CampaignListResponse {
  items: CampaignSummary[]
  total: number
}

export interface CampaignCreateRequest {
  dataset_id: string
  goal: string
  channels: string[]
}

export interface DashboardSummary {
  total_revenue: number
  total_transactions: number
  total_products: number
  low_stock_products: number
  pending_approvals: number
}

export interface SaleItem {
  id: string
  code: string
  sale_date: string
  product_id: string
  product_name: string
  quantity: number
  total: number
  status: string
}

export interface SaleListResponse {
  items: SaleItem[]
  total: number
}

export type ApprovalStatus = 'pending' | 'approved' | 'rejected' | 'expired' | 'cancelled'
export type RiskLevel = 'low' | 'medium' | 'high'

export interface Approval {
  id: string
  code: string
  type: string
  title: string
  requested_by: string
  approved_by: string | null
  status: ApprovalStatus
  risk: RiskLevel
  workflow_id: string | null
  payload: Record<string, unknown>
  payload_intact: boolean
  executable: boolean
  executed: boolean
  expires_at: string | null
  created_at: string | null
  decided_at: string | null
}

export interface ExecutionResult {
  status: 'completed'
  approval_id: string
  format: 'json' | 'csv'
  filename: string
  mime_type: string
  content: string
  exported_at: string
  idempotent?: boolean
}

export interface AgentRunView {
  agent: string
  title: string
  status: 'RUNNING' | 'COMPLETED' | 'FAILED'
  started_at: string | null
  ended_at: string | null
  output: Record<string, unknown> | null
  error: { error: string } | null
}

export interface WorkflowPlanStep {
  step: number
  agent: string
  task: string
  depends_on: string[]
}

export interface WorkflowDetail {
  id: string
  correlation_id: string
  objective: string
  channels: string[]
  status: string
  plan: WorkflowPlanStep[]
  error: { error: string } | null
  created_at: string
  finished_at: string | null
  campaign_id: string | null
  approval_id: string | null
  approval_status: string | null
  agent_runs: AgentRunView[]
  tool_calls: { agent: string; tool: string; status: string }[]
  revision_count: number
  messages: AgentMessageView[]
  context: {
    planner?: {
      mode: string
      parallel_groups: string[]
      selected_agents: string[]
    }
  }
}

export interface AgentMessageView {
  sender: string
  recipient: string
  type: string
  payload: Record<string, unknown>
  created_at: string
}

export interface WorkflowSummary {
  id: string
  objective: string
  status: string
  correlation_id: string
  created_at: string
}

export interface AgentSpecView {
  name: string
  title: string
  kind: 'deterministic' | 'llm'
  tools: string[]
  description: string
}

export interface ApprovalListResponse {
  items: Approval[]
  total: number
}

export interface ActivityItem {
  id: string
  actor: string
  action: string
  summary: string
  status: string
  workflow_id: string | null
  correlation_id: string | null
  target_id: string | null
  created_at: string | null
}

export interface ActivityListResponse {
  items: ActivityItem[]
  total: number
}

export interface AgentReply {
  reply: string
  agent: string
  status: string
  generator: 'gemini' | 'local'
  note: string | null
}
