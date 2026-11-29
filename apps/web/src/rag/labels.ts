import type { MessageKey } from '../i18n/messages'

const STAGE_KEYS: Record<string, MessageKey> = {
  dataset: 'rag.stage.dataset',
  dossier_rollup: 'rag.stage.dossierRollup',
}

const PIPELINE_KEYS: Record<string, MessageKey> = {
  dataset: 'rag.pipeline.dataset',
  dossier: 'rag.pipeline.dossier',
}

const STEP_KEYS: Record<string, MessageKey> = {
  dataset: 'rag.stage.dataset',
  dossier_rollup: 'rag.stage.dossierRollup',
}

const JOB_KEYS: Record<string, MessageKey> = {
  dataset: 'rag.stage.dataset',
  dossier_rollup: 'rag.stage.dossierRollup',
}

const EVENT_KEYS: Record<string, MessageKey> = {
  'job.claimed': 'rag.event.jobClaimed',
  'job.succeeded': 'rag.event.jobSucceeded',
  'job.partial': 'rag.event.jobPartial',
  'job.failed': 'rag.event.jobFailed',
  'job.cancelled': 'rag.event.jobCancelled',
  'job.cancel_requested': 'rag.event.jobCancelRequested',
  'job.retrying': 'rag.event.jobRetrying',
  'job.requeued': 'rag.event.jobRequeued',
  'job.attempt_abandoned': 'rag.event.jobAttemptAbandoned',
  'step.cancelled': 'rag.event.stepCancelled',
}

const LEVEL_KEYS: Record<string, MessageKey> = {
  info: 'rag.level.info',
  warning: 'rag.level.warning',
  error: 'rag.level.error',
  debug: 'rag.level.debug',
}

const ACTION_KEYS: Record<string, MessageKey> = {
  ACTIVE_RUN: 'rag.action.activeRun',
  WORKER_UNAVAILABLE: 'rag.action.workerUnavailable',
  NO_RUN: 'rag.action.noRun',
  LAST_RUN_FAILED: 'rag.action.lastRunFailed',
  CANCEL_RUN: 'rag.action.cancelRun',
  WAIT: 'rag.action.wait',
  VIEW_RUN: 'rag.action.viewRun',
  RUN_DOSSIER_ROLLUP: 'rag.action.runDossierRollup',
  RETRY_DOSSIER_ROLLUP: 'rag.action.retryDossierRollup',
}

export function ragStageKey(value: string): MessageKey {
  return STAGE_KEYS[value] ?? 'rag.stage.unknown'
}

export function ragPipelineKey(value: string): MessageKey {
  return PIPELINE_KEYS[value] ?? 'rag.pipeline.unknown'
}

export function ragStepKey(value: string): MessageKey {
  return STEP_KEYS[value] ?? 'rag.step.unknown'
}

export function ragJobKey(value: string): MessageKey {
  return JOB_KEYS[value] ?? 'rag.job.unknown'
}

export function ragEventKey(value: string): MessageKey {
  return EVENT_KEYS[value] ?? 'rag.event.unknown'
}

export function ragLevelKey(value: string): MessageKey {
  return LEVEL_KEYS[value] ?? 'rag.level.unknown'
}

export function ragActionKey(value: string): MessageKey {
  return ACTION_KEYS[value] ?? 'rag.action.unknown'
}
