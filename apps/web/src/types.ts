/* Domain types for the Personal AI Workbench API (P1.M1 contract). */

import type { MessageKey } from './i18n/messages'

export interface HealthResponse {
  status: string
  database: string
}

export interface KnowledgeStats {
  raw_contents: number
  drafts: number
  assets: number
  dossiers: number
  pages: number
  artifacts: number
}

export interface CapturePayload {
  input_type: 'text'
  content: string
  intent: string
  metadata?: Record<string, unknown>
}

export interface CaptureResponse {
  capture_id: string
  raw_content_id: string
  status: string
  message: string
  source_type: string
}

export interface RawContent {
  id: string
  source_type: string
  title: string
  preview: string
  created_at: string
}

export interface Draft {
  id: string
  raw_content_id: string
  title: string
  summary: string
  conclusion: string
  body_markdown: string
  category: string
  tags: string[]
  provider: string
  model: string
  prompt_version: string
  processing_mode: string
  is_mock: boolean | null
  status: 'draft' | string
  version: number
  created_at: string
  updated_at: string
}

export interface ArtifactRef {
  id: string
  status: string
  url: string
  width: number
  height: number
  provider?: string
  processing_mode?: string
  is_mock?: boolean | null
}

export interface Asset {
  id: string
  draft_id: string
  raw_content_id: string
  title: string
  summary: string
  conclusion: string
  body_markdown: string
  category: string
  tags: string[]
  status: string
  version: number
  published_at: string
  archived: boolean
  artifact: ArtifactRef | null
  dossier_ids: string[]
  /* Not guaranteed by the P1.M1 list contract, but exposed by some detail payloads. */
  provider?: string
  model?: string
  prompt_version?: string
  processing_mode?: string
  is_mock?: boolean | null
  created_at?: string
  updated_at?: string
}

export interface PublishResponse {
  asset: Asset
  artifact: ArtifactRef | null
  publish_record: Record<string, unknown>
}

export interface DossierSummary {
  id: string
  name: string
  description: string
  card_count: number
  page_id: string | null
  updated_at: string
  created_at?: string
}

export interface DossierEdge {
  source: string
  target: string
  reason: string
}

export interface DossierResource {
  id: string
  resource_kind: 'card' | 'page' | 'raw_content' | 'artifact' | string
  resource_id: string
  title: string | null
  status: string | null
  role: string | null
  position: number
  added_at: string
}

export interface DossierDetailData {
  dossier: DossierSummary
  cards: Asset[]
  edges: DossierEdge[]
  resources?: DossierResource[]
}

export interface DossierAssetResponse {
  dossier: DossierSummary
  cards: Asset[]
  edges: DossierEdge[]
}

export interface PageSummary {
  id: string
  dossier_id: string | null
  title: string
  version: number
  current_version_id?: string | null
  status: string
  deleted_at?: string | null
  updated_at: string
  cover_asset_id: string | null
}

export interface PageSection {
  heading: string
  body: string
  cards?: Asset[]
}

export interface PageContent {
  title?: string
  subtitle?: string
  sections?: PageSection[]
}

export interface PageVersion {
  id: string
  version: number
  content_json: PageContent | string
  source_asset_ids: string[]
  renderer: string
  model: string
  origin?: 'generated' | 'manual' | 'mixed' | string
  origin_dossier_id?: string | null
  created_by?: string | null
  note?: string | null
  base_version_id?: string | null
  created_at: string
}

export interface PageDetailData {
  page: PageSummary
  current: PageVersion
  versions: PageVersion[]
}

export interface ConversationSummary {
  id: string
  title: string
  updated_at: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant' | string
  content: string
  created_at: string
}

export interface ConversationDetail {
  conversation: ConversationSummary
  messages: ChatMessage[]
}

export interface MessageExchange {
  user: ChatMessage
  reply: ChatMessage
}

export interface SuggestionAction {
  type: string
  payload?: Record<string, unknown>
}

export interface ChatSuggestion {
  id: string
  kind: string
  title: string
  description: string
  action: SuggestionAction
  related_id: string | null
}

export interface AssetPatch {
  category?: string
  tags?: string[]
  archived?: boolean
  dossier_id?: string | null
}

/* Infrastructure Control types */

export type InfrastructureOverall =
  | 'running'
  | 'stopped'
  | 'starting'
  | 'stopping'
  | 'degraded'
  | 'failed'
  | 'blocked'
  | 'unknown'

export type InfrastructureAction = 'start' | 'stop' | 'restart'

export interface InfrastructureOperation {
  id: string
  action: InfrastructureAction
  state: string
  stage: string
  message: string
  error: string | null
  started_at: string
  updated_at: string
  completed_at: string | null
  stage_history: Array<{ stage: string; at: string }>
}

export interface InfrastructureColima {
  profile: string
  available: boolean
  running: boolean
  state: string
  cpus: number | null
  memory_bytes: number | null
  memory_gib: number | null
  disk_bytes: number | null
  disk_gib: number | null
  error: string | null
}

export interface InfrastructureDocker {
  available: boolean
  context: string | null
  socket: string
  server_version: string | null
  error: string | null
}

export interface InfrastructureContainer {
  name: string
  project: string | null
  service: string | null
  running: boolean
  status: string
  health: string
  expected: boolean
}

export interface InfrastructureCompose {
  project: string
  running: boolean
  container_count: number
  all_expected_running: boolean
  all_expected_healthy: boolean
  containers: InfrastructureContainer[]
}

export interface InfrastructureHealth {
  url: string
  status: 'healthy' | 'unhealthy' | 'unreachable'
  http_status: number | null
  version: string | null
  error: string | null
}

export interface InfrastructureStatus {
  checked_at: string
  overall: InfrastructureOverall
  operation: InfrastructureOperation | null
  colima: InfrastructureColima
  docker: InfrastructureDocker
  compose: InfrastructureCompose
  langfuse: InfrastructureHealth
  other_workloads: InfrastructureContainer[]
  stop_blocked: boolean
  stop_block_reason: string | null
  expected_containers: string[]
}

/* UI routing types */

export type ViewKind =
  | 'home'
  | 'capture'
  | 'cards'
  | 'card'
  | 'dossiers'
  | 'dossier'
  | 'pages'
  | 'page'
  | 'draft'
  | 'rag-datasets'
  | 'rag-dataset'
  | 'rag-dossiers'
  | 'rag-dossier'
  | 'rag-run'
  | 'project-replay'
  | 'arsenal'
  | 'infrastructure'
  | 'infrastructure-capabilities'
  | 'infrastructure-domain'
  | 'infrastructure-ecosystem'
  | 'infrastructure-detail'
  | 'local-infrastructure'

export const VIEW_KINDS: ReadonlySet<ViewKind> = new Set<ViewKind>([
  'home',
  'capture',
  'cards',
  'card',
  'dossiers',
  'dossier',
  'pages',
  'page',
  'draft',
  'rag-datasets',
  'rag-dataset',
  'rag-dossiers',
  'rag-dossier',
  'rag-run',
  'project-replay',
  'arsenal',
  'infrastructure',
  'infrastructure-capabilities',
  'infrastructure-domain',
  'infrastructure-ecosystem',
  'infrastructure-detail',
  'local-infrastructure',
])

export interface ViewParams {
  id?: string
  title?: string
}

/**
 * A single visible view. Fixed views are not tabs; Work Sessions live in
 * WorkspaceSnapshot.workSessions and are rendered through their own view.
 */
export interface ViewState {
  kind: ViewKind
  params?: ViewParams
  title?: string
}

export type WorkSessionKind = 'page'

export interface WorkSession {
  id: string
  kind: WorkSessionKind
  pageId: string
  baseVersionId?: string
  sourceDossierId?: string
  title: string
}

export type ActiveView =
  | { surface: 'fixed'; view: ViewState }
  | { surface: 'work-session'; session: WorkSession }

export interface WorkspaceSnapshot {
  version: 3
  fixedView: ViewState
  workSessions: WorkSession[]
  activeWorkSessionId: string | null
}

export type WorkSessionCloseAction =
  | 'save_and_close'
  | 'discard_and_close'
  | 'close'
  | 'cancel'

export type WorkSessionCloseDecision =
  | { status: 'allow' }
  | {
      status: 'confirm'
      actions: WorkSessionCloseAction[]
      messageKey: MessageKey
    }
  | { status: 'blocked'; reasonKey: MessageKey }

export type WorkSessionClosePolicy = (
  session: WorkSession,
) => WorkSessionCloseDecision

export type OpenView = (kind: ViewKind, params?: ViewParams, title?: string) => void

export type OpenPageSession = (
  pageId: string,
  sourceDossierId?: string,
  title?: string,
) => void

export interface ToastMessage {
  id: number
  tone: 'info' | 'success' | 'danger'
  text: string
}
