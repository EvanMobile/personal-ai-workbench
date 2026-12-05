import type { MessageKey } from '../i18n/messages'
import type { InfrastructureOverall } from '../types'

/**
 * Shared copy for the real local-runtime status. Used by both the Local Ops
 * page and the navigation status light so the two surfaces cannot drift.
 */
export const INFRASTRUCTURE_OVERALL_COPY: Record<
  InfrastructureOverall,
  { label: MessageKey; description: MessageKey }
> = {
  running: {
    label: 'infrastructure.running',
    description: 'infrastructure.overallHealthy',
  },
  stopped: {
    label: 'infrastructure.stopped',
    description: 'infrastructure.overallStopped',
  },
  starting: {
    label: 'infrastructure.starting',
    description: 'infrastructure.overallBusy',
  },
  stopping: {
    label: 'infrastructure.stopping',
    description: 'infrastructure.overallBusy',
  },
  degraded: {
    label: 'infrastructure.degraded',
    description: 'infrastructure.overallDegraded',
  },
  failed: {
    label: 'infrastructure.failed',
    description: 'infrastructure.overallDegraded',
  },
  blocked: {
    label: 'infrastructure.blocked',
    description: 'infrastructure.overallDegraded',
  },
  unknown: {
    label: 'infrastructure.unknown',
    description: 'infrastructure.overallUnknown',
  },
}
