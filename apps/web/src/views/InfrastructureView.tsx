import { useState, type ReactNode } from 'react'
import { api } from '../api'
import { Icon } from '../components/Icon'
import { Modal } from '../components/Modal'
import { useToast } from '../components/Toast'
import { ErrorBanner, Spinner, Tag, ViewHeader } from '../components/ui'
import { useInfrastructureContext } from '../contexts/InfrastructureContext'
import { LANGFUSE_WEB_URL } from '../infrastructure/constants'
import { actionAvailability, langfuseWebAvailable } from '../infrastructure/viewRules'
import { useI18n } from '../i18n'
import type { MessageKey } from '../i18n/messages'
import type {
  InfrastructureAction,
  InfrastructureOperation,
  InfrastructureOverall,
} from '../types'

const START_STAGES = [
  'STARTING_COLIMA',
  'WAITING_DOCKER',
  'STARTING_LANGFUSE',
  'WAITING_HEALTH',
  'RUNNING',
]
const STOP_STAGES = ['STOPPING_LANGFUSE', 'STOPPING_COLIMA', 'VERIFYING_STOPPED', 'STOPPED']
const RESTART_STAGES = STOP_STAGES.slice(0, -1).concat(START_STAGES)

const STAGE_KEYS: Record<string, MessageKey> = {
  STARTING_COLIMA: 'infrastructure.stage.STARTING_COLIMA',
  WAITING_DOCKER: 'infrastructure.stage.WAITING_DOCKER',
  STARTING_LANGFUSE: 'infrastructure.stage.STARTING_LANGFUSE',
  WAITING_HEALTH: 'infrastructure.stage.WAITING_HEALTH',
  RUNNING: 'infrastructure.stage.RUNNING',
  STOPPING_LANGFUSE: 'infrastructure.stage.STOPPING_LANGFUSE',
  STOPPING_COLIMA: 'infrastructure.stage.STOPPING_COLIMA',
  VERIFYING_STOPPED: 'infrastructure.stage.VERIFYING_STOPPED',
  STOPPED: 'infrastructure.stage.STOPPED',
}

const OVERALL_KEYS: Record<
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

type ConfirmAction = 'stop' | 'restart' | null

function stageOrder(operation: InfrastructureOperation | null): string[] {
  if (!operation) return START_STAGES
  if (operation.action === 'stop') return STOP_STAGES
  if (operation.action === 'restart') return RESTART_STAGES
  return START_STAGES
}

function stageState(
  operation: InfrastructureOperation,
  index: number,
  currentIndex: number,
): 'done' | 'active' | 'pending' | 'failed' {
  if (operation.state === 'failed' || operation.state === 'blocked') {
    if (index < currentIndex) return 'done'
    if (index === currentIndex) return 'failed'
    return 'pending'
  }
  if (operation.state === 'running' || operation.state === 'stopped') {
    return index <= currentIndex ? 'done' : 'pending'
  }
  if (index < currentIndex) return 'done'
  if (index === currentIndex) return 'active'
  return 'pending'
}

export function InfrastructureView() {
  const { t } = useI18n()
  const { notify } = useToast()
  const { data, loading, error, reload } = useInfrastructureContext()
  const [confirmAction, setConfirmAction] = useState<ConfirmAction>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionPending, setActionPending] = useState(false)

  const operation = data?.operation ?? null
  const busy =
    actionPending ||
    operation?.state === 'starting' ||
    operation?.state === 'stopping'
  const availability = actionAvailability(data, actionPending)
  const langfuseAvailable = langfuseWebAvailable(data)
  const overall = data?.overall ?? 'unknown'
  const overallCopy = OVERALL_KEYS[overall]
  const runStage = operation ? stageOrder(operation) : []
  const currentStageIndex = operation ? runStage.indexOf(operation.stage) : -1

  const start = async (action: InfrastructureAction) => {
    if (busy) return
    setActionError(null)
    setActionPending(true)
    try {
      await api.infrastructureAction(action)
      setConfirmAction(null)
      notify(t('infrastructure.operation'), 'info')
      reload()
    } catch (caught) {
      setActionError(caught instanceof Error ? caught.message : String(caught))
    } finally {
      setActionPending(false)
    }
  }

  return (
    <div className="view-scroll">
      <div className="view-inner infra-page">
        <ViewHeader
          eyebrow={t('infrastructure.eyebrow')}
          title={t('infrastructure.title')}
          description={t('infrastructure.description')}
          actions={
            <button type="button" className="button ghost" onClick={reload} disabled={loading}>
              <Icon name="refresh" size={13} /> {t('infrastructure.refresh')}
            </button>
          }
        />

        {error && <ErrorBanner message={`${t('infrastructure.errorRead')} ${error}`} onRetry={reload} />}
        {actionError && <ErrorBanner message={`${t('infrastructure.errorAction')} ${actionError}`} />}

        <section className="infra-hero" aria-label={t('infrastructure.title')}>
          <div className="infra-hero-main">
            <span
              className={`infra-status-light infra-hero-light infra-status-${overall}`}
              aria-hidden="true"
            />
            <div className="infra-hero-copy">
              <div className="micro-label">{t('infrastructure.eyebrow')}</div>
              <h2>{t(overallCopy.label)}</h2>
              <p>{t(overallCopy.description)}</p>
            </div>
          </div>
          <div className="infra-actions">
            {langfuseAvailable ? (
              <a
                className="button ghost infra-open-link"
                href={LANGFUSE_WEB_URL}
                target="_blank"
                rel="noopener noreferrer"
              >
                <Icon name="link" size={13} /> {t('infrastructure.openLangfuse')}
              </a>
            ) : (
              <button
                type="button"
                className="button ghost"
                disabled
                title={t('infrastructure.langfuseUnavailable')}
              >
                <Icon name="link" size={13} /> {t('infrastructure.openLangfuse')}
              </button>
            )}
            <button
              type="button"
              className="button primary"
              onClick={() => void start('start')}
              disabled={!availability.start}
            >
              <Icon name="bolt" size={13} /> {t('infrastructure.start')}
            </button>
            <button
              type="button"
              className="button danger"
              onClick={() => setConfirmAction('stop')}
              disabled={!availability.stop}
            >
              <Icon name="archive" size={13} /> {t('infrastructure.stop')}
            </button>
            <button
              type="button"
              className="button ghost"
              onClick={() => setConfirmAction('restart')}
              disabled={!availability.restart}
            >
              <Icon name="refresh" size={13} /> {t('infrastructure.restart')}
            </button>
          </div>
        </section>

        {data?.stop_blocked && (
          <div className="infra-warning" role="alert">
            <strong>{t('infrastructure.stopBlocked')}</strong>
            {data.stop_block_reason && <div>{data.stop_block_reason}</div>}
          </div>
        )}

        {operation && (
          <section className="infra-section" aria-label={t('infrastructure.operation')}>
            <div className="infra-section-head">
              <h3>{t('infrastructure.operation')}</h3>
              <Tag tone={operation.state === 'failed' || operation.state === 'blocked' ? 'danger' : 'muted'}>
                {operation.stage && STAGE_KEYS[operation.stage]
                  ? t(STAGE_KEYS[operation.stage])
                  : operation.stage}
              </Tag>
            </div>
            <div className="infra-section-body">
              <div className="infra-stage-list">
                {runStage.map((stage, index) => {
                  const state = stageState(operation, index, currentStageIndex)
                  const key = STAGE_KEYS[stage]
                  return (
                    <div className={`infra-stage infra-stage-${state}`} key={`${operation.id}-${stage}`}>
                      <span className="infra-stage-mark">
                        {state === 'done' ? '✓' : state === 'active' ? '•' : state === 'failed' ? '!' : ' '}
                      </span>
                      <span>{key ? t(key) : stage}</span>
                    </div>
                  )
                })}
              </div>
              {operation.error && (
                <div className="infra-error">
                  <strong>{t('infrastructure.failedReason')}: </strong>
                  {operation.error}
                </div>
              )}
              {(operation.state === 'failed' || operation.state === 'blocked') && (
                <button
                  type="button"
                  className="button button-warning small"
                  onClick={() => void start(operation.action)}
                  disabled={busy}
                >
                  <Icon name="refresh" size={12} /> {t('infrastructure.retry')}
                </button>
              )}
            </div>
          </section>
        )}

        <section className="infra-status-grid" aria-label={t('infrastructure.status')}>
          <StatusCard
            title={t('infrastructure.colima')}
            state={
              !data
                ? 'unknown'
                : !data.colima.available
                  ? 'unavailable'
                  : data.colima.running
                    ? 'running'
                    : data.colima.state === 'Stopped'
                      ? 'stopped'
                      : 'unknown'
            }
            stateLabel={
              !data
                ? t('infrastructure.checking')
                : !data.colima.available
                  ? t('infrastructure.unavailable')
                  : data.colima.running
                    ? t('infrastructure.running')
                    : data.colima.state === 'Stopped'
                      ? t('infrastructure.stopped')
                      : t('infrastructure.unknown')
            }
          >
            <Kv label={t('infrastructure.profile')} value={data?.colima.profile ?? '—'} />
            <Kv label={t('infrastructure.cpus')} value={data?.colima.cpus ?? '—'} />
            <Kv
              label={t('infrastructure.memory')}
              value={data?.colima.memory_gib != null ? `${data.colima.memory_gib} GiB` : '—'}
            />
            <Kv
              label={t('infrastructure.disk')}
              value={data?.colima.disk_gib != null ? `${data.colima.disk_gib} GiB` : '—'}
            />
          </StatusCard>

          <StatusCard
            title={t('infrastructure.docker')}
            state={!data ? 'unknown' : data.docker.available ? 'running' : 'unavailable'}
            stateLabel={
              !data
                ? t('infrastructure.checking')
                : data.docker.available
                  ? t('infrastructure.running')
                  : t('infrastructure.unavailable')
            }
          >
            <Kv label={t('infrastructure.context')} value={data?.docker.context ?? '—'} />
            <Kv label={t('infrastructure.server')} value={data?.docker.server_version ?? '—'} />
            <Kv label={t('infrastructure.socket')} value={data?.docker.socket ?? '—'} />
          </StatusCard>

          <StatusCard
            title={t('infrastructure.compose')}
            state={
              !data
                ? 'unknown'
                : data.compose.all_expected_healthy
                  ? 'running'
                  : data.compose.running
                    ? 'degraded'
                    : 'stopped'
            }
            stateLabel={
              !data
                ? t('infrastructure.checking')
                : data.compose.all_expected_healthy
                  ? t('infrastructure.running')
                  : data.compose.running
                    ? t('infrastructure.degraded')
                    : t('infrastructure.stopped')
            }
          >
            <Kv label={t('infrastructure.project')} value={data?.compose.project ?? '—'} />
            <Kv
              label={t('infrastructure.containers')}
              value={
                data
                  ? t('infrastructure.containerCount', {
                      running: data.compose.containers.filter((item) => item.running).length,
                      total: data.compose.container_count,
                    })
                  : '—'
              }
            />
            <Kv
              label={t('infrastructure.healthCol')}
              value={
                data
                  ? t('infrastructure.healthyCount', {
                      healthy: data.compose.containers.filter((item) => item.health === 'healthy').length,
                      total: data.compose.container_count,
                    })
                  : '—'
              }
            />
          </StatusCard>

          <StatusCard
            title={t('infrastructure.health')}
            state={!data ? 'unknown' : data.langfuse.status}
            stateLabel={!data ? t('infrastructure.checking') : data.langfuse.status}
          >
            <Kv label="HTTP" value={data?.langfuse.http_status ?? '—'} />
            <Kv label="Version" value={data?.langfuse.version ?? '—'} />
            <Kv label="URL" value={data?.langfuse.url ?? '—'} />
          </StatusCard>
        </section>

        <section className="infra-section">
          <div className="infra-section-head">
            <h3>{t('infrastructure.containersTitle')}</h3>
            <span className="infra-note">{t('infrastructure.dataProtected')}</span>
          </div>
          <div className="infra-section-body">
            {data?.compose.containers.length ? (
              <table className="infra-container-table">
                <thead>
                  <tr>
                    <th>{t('infrastructure.container')}</th>
                    <th>{t('infrastructure.service')}</th>
                    <th>{t('infrastructure.status')}</th>
                    <th>{t('infrastructure.healthCol')}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.compose.containers.map((container) => (
                    <tr key={container.name}>
                      <td className="infra-container-name">{container.name}</td>
                      <td>{container.service ?? '—'}</td>
                      <td>{container.status}</td>
                      <td>
                        <span className={`infra-health infra-health-${container.health}`}>
                          {container.health}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="infra-empty">{loading ? <Spinner /> : t('infrastructure.noOperation')}</div>
            )}
          </div>
        </section>

        <p className="infra-note">{t('infrastructure.workspaceUnaffected')}</p>
      </div>

      {confirmAction && (
        <Modal
          title={t(
            confirmAction === 'stop'
              ? 'infrastructure.confirmStopTitle'
              : 'infrastructure.confirmRestartTitle',
          )}
          eyebrow={t('infrastructure.eyebrow')}
          onClose={() => setConfirmAction(null)}
          footer={
            <>
              <button type="button" className="button ghost" onClick={() => setConfirmAction(null)}>
                {t('infrastructure.cancel')}
              </button>
              <button
                type="button"
                className="button danger"
                onClick={() => void start(confirmAction)}
                disabled={
                  busy ||
                  (confirmAction === 'stop' ? !availability.stop : !availability.restart)
                }
              >
                {t('infrastructure.confirmAction')}
              </button>
            </>
          }
        >
          <div className="infra-confirm-copy">
            <p>
              {t(
                confirmAction === 'stop'
                  ? 'infrastructure.confirmStopBody'
                  : 'infrastructure.confirmRestartBody',
              )}
            </p>
            <p>
              <strong>{t('infrastructure.confirmStopData')}</strong>
            </p>
          </div>
        </Modal>
      )}

      {loading && !data && <div className="infra-note">{t('infrastructure.checking')}</div>}
      {overall === 'unknown' && !loading && (
        <button type="button" className="button ghost" onClick={reload}>
          {t('infrastructure.retry')}
        </button>
      )}
    </div>
  )
}

function StatusCard({
  title,
  state,
  stateLabel,
  children,
}: {
  title: string
  state: string
  stateLabel: string
  children: ReactNode
}) {
  return (
    <article className="infra-card">
      <div className="infra-card-head">
        <h3>{title}</h3>
        <span className={`infra-state infra-state-${state}`}>{stateLabel}</span>
      </div>
      <dl className="infra-kv">{children}</dl>
    </article>
  )
}

function Kv({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="infra-kv-row">
      <dt>{label}</dt>
      <dd title={String(value)}>{value}</dd>
    </div>
  )
}
