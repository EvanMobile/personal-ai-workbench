import { useState, type ReactNode } from 'react'
import { api } from '../api'
import { Icon } from '../components/Icon'
import { Modal } from '../components/Modal'
import { useToast } from '../components/Toast'
import { ErrorBanner, MicroLabel, Spinner, Tag, ViewHeader } from '../components/ui'
import {
  InfrastructureStatusProvider,
  useInfrastructureContext,
} from '../contexts/InfrastructureContext'
import { LANGFUSE_WEB_URL } from '../infrastructure/constants'
import { INFRASTRUCTURE_OVERALL_COPY as OVERALL_KEYS } from '../infrastructure/status'
import { actionAvailability, langfuseWebAvailable } from '../infrastructure/viewRules'
import { useI18n } from '../i18n'
import type { MessageKey } from '../i18n/messages'
import type {
  InfrastructureAction,
  InfrastructureHealth,
  InfrastructureOperation,
  InfrastructureOverall,
  OpenView,
} from '../types'

const START_STAGES = [
  'STARTING_COLIMA',
  'WAITING_DOCKER',
  'STARTING_LANGFUSE',
  'WAITING_HEALTH',
  'RUNNING',
]
const STOP_STAGES = [
  'STOPPING_LANGFUSE',
  'STOPPING_COLIMA',
  'VERIFYING_STOPPED',
  'STOPPED',
]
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

/** Uppercase system tokens shown next to the localized runtime label. */
const STATUS_CODES: Record<InfrastructureOverall, string> = {
  running: 'RUNNING',
  stopped: 'STOPPED',
  starting: 'STARTING',
  stopping: 'STOPPING',
  degraded: 'DEGRADED',
  failed: 'FAILED',
  blocked: 'BLOCKED',
  unknown: 'UNKNOWN',
}

const STATUS_ICONS: Record<
  InfrastructureOverall,
  'check' | 'stop' | 'refresh' | 'alert' | 'server'
> = {
  running: 'check',
  stopped: 'stop',
  starting: 'refresh',
  stopping: 'refresh',
  degraded: 'alert',
  failed: 'alert',
  blocked: 'alert',
  unknown: 'server',
}

const HEALTH_KEYS: Record<InfrastructureHealth['status'], MessageKey> = {
  healthy: 'infrastructure.healthHealthy',
  unhealthy: 'infrastructure.healthUnhealthy',
  unreachable: 'infrastructure.healthUnreachable',
}

const CONFIRM_KEYS: Record<
  InfrastructureAction,
  { title: MessageKey; body: MessageKey }
> = {
  start: {
    title: 'infrastructure.confirmStartTitle',
    body: 'infrastructure.confirmStartBody',
  },
  stop: {
    title: 'infrastructure.confirmStopTitle',
    body: 'infrastructure.confirmStopBody',
  },
  restart: {
    title: 'infrastructure.confirmRestartTitle',
    body: 'infrastructure.confirmRestartBody',
  },
}

type Tone = 'success' | 'warning' | 'danger' | 'muted'

function overallTone(overall: InfrastructureOverall): Tone {
  switch (overall) {
    case 'running':
      return 'success'
    case 'starting':
    case 'stopping':
    case 'degraded':
      return 'warning'
    case 'failed':
    case 'blocked':
      return 'danger'
    default:
      return 'muted'
  }
}

function healthTone(status: InfrastructureHealth['status']): Tone {
  return status === 'healthy' ? 'success' : 'danger'
}

/**
 * The live indicator is a binary health signal: green when running, red when
 * stopped or failed, amber while busy, and neutral before data arrives or when
 * the runtime reports an unknown state.
 */
function indicatorTone(overall: InfrastructureOverall): Tone {
  switch (overall) {
    case 'running':
      return 'success'
    case 'starting':
    case 'stopping':
    case 'degraded':
      return 'warning'
    case 'stopped':
    case 'failed':
    case 'blocked':
      return 'danger'
    default:
      return 'muted'
  }
}

/** Fall back to the raw status if the API reports a value the UI has not
 * been taught to label yet, rather than rendering an empty badge. */
function healthLabel(
  status: string,
  t: (key: MessageKey) => string,
): string {
  const key = HEALTH_KEYS[status as InfrastructureHealth['status']]
  return key ? t(key) : status
}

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

/**
 * Local Ops mounts the infrastructure status provider locally, so the
 * status API is only polled while this view is visible. The capability
 * registry stays static and never polls.
 */
export function LocalInfrastructureView({ openView }: { openView: OpenView }) {
  return (
    <InfrastructureStatusProvider>
      <LocalOpsBody openView={openView} />
    </InfrastructureStatusProvider>
  )
}

function LocalOpsBody({ openView }: { openView: OpenView }) {
  const { t } = useI18n()
  const { notify } = useToast()
  const { data, loading, error, reload } = useInfrastructureContext()
  const [confirmAction, setConfirmAction] = useState<InfrastructureAction | null>(
    null,
  )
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
  const overallCopy = OVERALL_KEYS[overall] ?? OVERALL_KEYS.unknown
  const runStage = operation ? stageOrder(operation) : []
  const currentStageIndex = operation ? runStage.indexOf(operation.stage) : -1

  const runAction = async (action: InfrastructureAction) => {
    if (busy) return
    setActionError(null)
    setActionPending(true)
    try {
      await api.infrastructureAction(action)
      setConfirmAction(null)
      notify(t('infrastructure.localOps.requestAccepted'), 'success')
      reload()
    } catch (caught) {
      // Close the dialog so the error banner is visible and the user can
      // retry from the page rather than a partially hidden dialog.
      setConfirmAction(null)
      setActionError(caught instanceof Error ? caught.message : String(caught))
    } finally {
      setActionPending(false)
    }
  }

  return (
    <div className="view-scroll">
      <div className="view-inner local-ops-page">
        <ViewHeader
          eyebrow={t('infrastructure.localOps.eyebrow')}
          title={t('infrastructure.localOps.title')}
          description={t('infrastructure.localOps.description')}
          actions={
            <>
              <button
                type="button"
                className="button ghost"
                onClick={() =>
                  openView(
                    'infrastructure-capabilities',
                    undefined,
                    t('nav.coreCapabilities'),
                  )
                }
              >
                <Icon name="grid" size={13} />{' '}
                {t('infrastructure.localOps.openRegistry')}
              </button>
              <button
                type="button"
                className="button ghost"
                onClick={reload}
                disabled={loading}
              >
                <Icon name="refresh" size={13} /> {t('infrastructure.refresh')}
              </button>
            </>
          }
        />

        <div className="local-ops-live">
          <span
            className={`local-ops-dot local-ops-dot-${indicatorTone(overall)}`}
            aria-hidden="true"
          />
          <MicroLabel>{t('infrastructure.localOps.liveIndicator')}</MicroLabel>
          <span className="local-ops-registry-hint">
            {t('infrastructure.localOps.registryHint')}
          </span>
        </div>

        {error && (
          <ErrorBanner
            message={`${t('infrastructure.errorRead')} ${error}`}
            onRetry={reload}
          />
        )}
        {actionError && (
          <ErrorBanner
            message={`${t('infrastructure.errorAction')} ${actionError}`}
          />
        )}

        <section
          className={`local-ops-hero local-ops-hero-${overallTone(overall)}`}
          aria-label={t('infrastructure.localOps.title')}
        >
          <div className="local-ops-hero-status">
            <span className="local-ops-hero-icon" aria-hidden="true">
              <Icon name={STATUS_ICONS[overall]} size={20} />
            </span>
            <div className="local-ops-hero-copy">
              <div className="local-ops-hero-title-row">
                <h2>{t(overallCopy.label)}</h2>
                <span className="local-ops-hero-code">
                  {STATUS_CODES[overall]}
                </span>
              </div>
              <p>{t(overallCopy.description)}</p>
            </div>
          </div>
          <div className="local-ops-actions">
            {langfuseAvailable ? (
              <a
                className="button ghost"
                href={LANGFUSE_WEB_URL}
                target="_blank"
                rel="noopener noreferrer"
              >
                <Icon name="link" size={13} />{' '}
                {t('infrastructure.openLangfuse')}
              </a>
            ) : (
              <button
                type="button"
                className="button ghost"
                disabled
                title={t('infrastructure.langfuseUnavailable')}
              >
                <Icon name="link" size={13} />{' '}
                {t('infrastructure.openLangfuse')}
              </button>
            )}
            <button
              type="button"
              className="button primary local-ops-action local-ops-action-start"
              onClick={() => setConfirmAction('start')}
              disabled={!availability.start}
            >
              <Icon name="play" size={13} /> {t('infrastructure.start')}
            </button>
            <button
              type="button"
              className="button danger local-ops-action local-ops-action-stop"
              onClick={() => setConfirmAction('stop')}
              disabled={!availability.stop}
            >
              <Icon name="stop" size={13} /> {t('infrastructure.stop')}
            </button>
            <button
              type="button"
              className="button ghost local-ops-action local-ops-action-restart"
              onClick={() => setConfirmAction('restart')}
              disabled={!availability.restart}
            >
              <Icon name="restart" size={13} /> {t('infrastructure.restart')}
            </button>
          </div>
        </section>

        {data?.stop_blocked && (
          <div className="local-ops-warning" role="alert">
            <strong>{t('infrastructure.stopBlocked')}</strong>
            {data.stop_block_reason && <div>{data.stop_block_reason}</div>}
          </div>
        )}

        {operation && (
          <section
            className="local-ops-section"
            aria-label={t('infrastructure.operation')}
          >
            <div className="local-ops-section-head">
              <h3>{t('infrastructure.operation')}</h3>
              <Tag
                tone={
                  operation.state === 'failed' || operation.state === 'blocked'
                    ? 'danger'
                    : 'muted'
                }
              >
                {operation.stage && STAGE_KEYS[operation.stage]
                  ? t(STAGE_KEYS[operation.stage])
                  : operation.stage}
              </Tag>
            </div>
            <div className="local-ops-section-body">
              <div className="local-ops-stage-list">
                {runStage.map((stage, index) => {
                  const state = stageState(operation, index, currentStageIndex)
                  const key = STAGE_KEYS[stage]
                  return (
                    <div
                      className={`local-ops-stage local-ops-stage-${state}`}
                      key={`${operation.id}-${stage}`}
                    >
                      <span className="local-ops-stage-mark">
                        {state === 'done' ? (
                          <Icon name="check" size={9} />
                        ) : state === 'active' ? (
                          <span className="local-ops-stage-dot" />
                        ) : state === 'failed' ? (
                          <Icon name="alert" size={9} />
                        ) : null}
                      </span>
                      <span>{key ? t(key) : stage}</span>
                    </div>
                  )
                })}
              </div>
              {operation.error && (
                <div className="local-ops-error">
                  <strong>{t('infrastructure.failedReason')}: </strong>
                  {operation.error}
                </div>
              )}
              {(operation.state === 'failed' || operation.state === 'blocked') && (
                <button
                  type="button"
                  className="button button-warning small"
                  onClick={() => setConfirmAction(operation.action)}
                  disabled={busy}
                >
                  <Icon name="refresh" size={12} /> {t('infrastructure.retry')}
                </button>
              )}
            </div>
          </section>
        )}

        <section
          className="local-ops-status-grid"
          aria-label={t('infrastructure.status')}
        >
          <StatusCard
            icon="server"
            title={t('infrastructure.colima')}
            tone={
              !data
                ? 'muted'
                : !data.colima.available
                  ? 'danger'
                  : data.colima.running
                    ? 'success'
                    : data.colima.state === 'Stopped'
                      ? 'muted'
                      : 'warning'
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
              value={
                data?.colima.memory_gib != null
                  ? `${data.colima.memory_gib} GiB`
                  : '—'
              }
            />
            <Kv
              label={t('infrastructure.disk')}
              value={
                data?.colima.disk_gib != null
                  ? `${data.colima.disk_gib} GiB`
                  : '—'
              }
            />
          </StatusCard>

          <StatusCard
            icon="container"
            title={t('infrastructure.docker')}
            tone={!data ? 'muted' : data.docker.available ? 'success' : 'danger'}
            stateLabel={
              !data
                ? t('infrastructure.checking')
                : data.docker.available
                  ? t('infrastructure.running')
                  : t('infrastructure.unavailable')
            }
          >
            <Kv label={t('infrastructure.context')} value={data?.docker.context ?? '—'} />
            <Kv
              label={t('infrastructure.server')}
              value={data?.docker.server_version ?? '—'}
            />
            <Kv label={t('infrastructure.socket')} value={data?.docker.socket ?? '—'} />
          </StatusCard>

          <StatusCard
            icon="layers"
            title={t('infrastructure.compose')}
            tone={
              !data
                ? 'muted'
                : data.compose.all_expected_healthy
                  ? 'success'
                  : data.compose.running
                    ? 'warning'
                    : 'muted'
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
                      running: data.compose.containers.filter(
                        (item) => item.running,
                      ).length,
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
                      healthy: data.compose.containers.filter(
                        (item) => item.health === 'healthy',
                      ).length,
                      total: data.compose.container_count,
                    })
                  : '—'
              }
            />
          </StatusCard>

          <StatusCard
            icon="activity"
            title={t('infrastructure.health')}
            tone={!data ? 'muted' : healthTone(data.langfuse.status)}
            stateLabel={
              !data
                ? t('infrastructure.checking')
                : healthLabel(data.langfuse.status, t)
            }
          >
            <Kv label="HTTP" value={data?.langfuse.http_status ?? '—'} />
            <Kv label="Version" value={data?.langfuse.version ?? '—'} />
            <Kv label="URL" value={data?.langfuse.url ?? '—'} />
          </StatusCard>
        </section>

        <section className="local-ops-section">
          <div className="local-ops-section-head">
            <h3>{t('infrastructure.containersTitle')}</h3>
            <span className="local-ops-note">
              {t('infrastructure.dataProtected')}
            </span>
          </div>
          <div className="local-ops-section-body">
            {data?.compose.containers.length ? (
              <table className="local-ops-table">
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
                      <td className="local-ops-container-name">{container.name}</td>
                      <td>{container.service ?? '—'}</td>
                      <td>{container.status}</td>
                      <td>
                        <span
                          className={`local-ops-health local-ops-health-${container.health}`}
                        >
                          {container.health}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="local-ops-empty">
                {loading ? <Spinner /> : t('infrastructure.localOps.noContainers')}
              </div>
            )}
          </div>
        </section>

        <section className="local-ops-section">
          <div className="local-ops-section-head">
            <h3>
              <Icon name="deployment" size={12} />{' '}
              {t('infrastructure.localOps.deploymentTitle')}
            </h3>
            <span className="local-ops-note">
              {t('infrastructure.localOps.deploymentNote')}
            </span>
          </div>
          <div className="local-ops-section-body">
            <ul className="local-ops-runtime-list">
              <li>{t('infrastructure.localOps.runtimeStack')}</li>
              <li>{t('infrastructure.localOps.runtimeDockerHost')}</li>
              <li>{t('infrastructure.localOps.runtimeData')}</li>
              <li>{t('infrastructure.localOps.runtimeBoundary')}</li>
            </ul>
          </div>
        </section>

        <p className="local-ops-note">
          {t('infrastructure.workspaceUnaffected')}
        </p>

        {loading && !data && (
          <div className="local-ops-note">
            <Spinner /> {t('infrastructure.checking')}
          </div>
        )}
        {overall === 'unknown' && !loading && (
          <button type="button" className="button ghost" onClick={reload}>
            {t('infrastructure.retry')}
          </button>
        )}
      </div>

      {confirmAction && (
        <Modal
          title={t(CONFIRM_KEYS[confirmAction].title)}
          eyebrow={t('infrastructure.localOps.eyebrow')}
          onClose={() => setConfirmAction(null)}
          footer={
            <>
              <button
                type="button"
                className="button ghost"
                onClick={() => setConfirmAction(null)}
              >
                {t('infrastructure.cancel')}
              </button>
              <button
                type="button"
                className={
                  confirmAction === 'start'
                    ? 'button primary'
                    : 'button danger'
                }
                onClick={() => void runAction(confirmAction)}
                disabled={
                  busy ||
                  (confirmAction === 'start'
                    ? !availability.start
                    : confirmAction === 'stop'
                      ? !availability.stop
                      : !availability.restart)
                }
              >
                {t('infrastructure.confirmAction')}
              </button>
            </>
          }
        >
          <div className="local-ops-confirm-copy">
            <p>{t(CONFIRM_KEYS[confirmAction].body)}</p>
            {confirmAction !== 'start' && (
              <p>
                <strong>{t('infrastructure.confirmStopData')}</strong>
              </p>
            )}
          </div>
        </Modal>
      )}
    </div>
  )
}

function StatusCard({
  icon,
  title,
  tone,
  stateLabel,
  children,
}: {
  icon: 'server' | 'container' | 'layers' | 'activity'
  title: string
  tone: Tone
  stateLabel: string
  children: ReactNode
}) {
  return (
    <article className="local-ops-card">
      <div className="local-ops-card-head">
        <h3 className="local-ops-card-title">
          <Icon name={icon} size={12} />
          {title}
        </h3>
        <span className={`local-ops-state local-ops-state-${tone}`}>
          {stateLabel}
        </span>
      </div>
      <dl className="local-ops-kv">{children}</dl>
    </article>
  )
}

function Kv({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="local-ops-kv-row">
      <dt>{label}</dt>
      <dd title={String(value)}>{value}</dd>
    </div>
  )
}
