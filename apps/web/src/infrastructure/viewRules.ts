import type { InfrastructureStatus } from '../types'

export interface ActionAvailability {
  start: boolean
  stop: boolean
  restart: boolean
}

export const LANGFUSE_WEB_CONTAINER = 'paw-langfuse-web'

/** Web UI availability is based on the Web container, not HTTP health. */
export function langfuseWebAvailable(status: InfrastructureStatus | null): boolean {
  return Boolean(
    status?.compose.containers.some(
      (container) => container.name === LANGFUSE_WEB_CONTAINER && container.running,
    ),
  )
}

const NONE: ActionAvailability = { start: false, stop: false, restart: false }

/**
 * UI-only affordance rules. Backend still owns concurrency and stop safety.
 * Runtime states are based on the latest status response, never local success.
 */
export function actionAvailability(
  status: InfrastructureStatus | null,
  actionPending: boolean,
): ActionAvailability {
  if (!status || actionPending) return NONE

  switch (status.overall) {
    case 'running':
      return { start: false, stop: true, restart: true }
    case 'stopped':
      return { start: true, stop: false, restart: false }
    case 'starting':
    case 'stopping':
    case 'unknown':
      return NONE
    case 'degraded':
      return { start: false, stop: true, restart: true }
    case 'failed':
    case 'blocked': {
      if (!status.colima.available) return NONE
      if (status.colima.running) {
        return { start: false, stop: true, restart: true }
      }
      if (status.colima.state === 'Stopped') {
        return { start: true, stop: false, restart: false }
      }
      return NONE
    }
    default:
      return NONE
  }
}
