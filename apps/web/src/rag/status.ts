import type { MessageKey } from '../i18n/messages'
const STATUS_KEYS: Record<string, MessageKey> = {
  not_started: 'rag.status.not_started',
  active: 'rag.status.active',
  pending: 'rag.status.pending',
  queued: 'rag.status.queued',
  running: 'rag.status.running',
  succeeded: 'rag.status.succeeded',
  partial: 'rag.status.partial',
  failed: 'rag.status.failed',
  cancelled: 'rag.status.cancelled',
  skipped: 'rag.status.skipped',
  abandoned: 'rag.status.abandoned',
  draft: 'rag.status.draft',
  ingesting: 'rag.status.ingesting',
  ready: 'rag.status.ready',
  stored: 'rag.status.stored',
  uploaded: 'rag.status.uploaded',
  rejected: 'rag.status.rejected',
  unknown: 'rag.status.unknown',
}

export type RagStatusTone = 'default' | 'accent' | 'success' | 'danger' | 'muted'

export function ragStatusKey(status: string): MessageKey {
  return STATUS_KEYS[status] ?? 'rag.status.unknown'
}

export function ragStatusTone(status: string): RagStatusTone {
  if (status === 'succeeded') return 'success'
  if (status === 'failed' || status === 'abandoned') return 'danger'
  if (status === 'running' || status === 'active') return 'accent'
  if (status === 'partial') return 'accent'
  return 'muted'
}
