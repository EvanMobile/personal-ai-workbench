import { useEffect, useState, type ReactNode } from 'react'
import type { OpenView, ViewKind, ViewState } from '../types'
import { useInfrastructureStatus } from '../hooks/useInfrastructureStatus'
import { ENGINEERING_DOMAINS } from '../infrastructure/engineeringCapabilities'
import { INFRASTRUCTURE_OVERALL_COPY } from '../infrastructure/status'
import { cx } from '../utils'
import { Icon, type IconName } from './Icon'
import { MicroLabel } from './ui'
import { useI18n } from '../i18n'

interface ContextTreeProps {
  activeView: ViewState | null
  openView: OpenView
  apiStatus: 'checking' | 'online' | 'offline'
}

function activeClass(activeView: ViewState | null, kind: ViewKind): string {
  return activeView?.kind === kind ? 'tree-row tree-row-active' : 'tree-row'
}

export function ContextTree({ activeView, openView, apiStatus }: ContextTreeProps) {
  const { locale, t } = useI18n()
  const isInfrastructureView =
    activeView?.kind === 'infrastructure' ||
    activeView?.kind === 'infrastructure-capabilities' ||
    activeView?.kind === 'infrastructure-domain' ||
    activeView?.kind === 'infrastructure-ecosystem' ||
    activeView?.kind === 'infrastructure-detail' ||
    activeView?.kind === 'local-infrastructure'
  const isCapabilitiesView =
    activeView?.kind === 'infrastructure-capabilities' ||
    activeView?.kind === 'infrastructure-domain'
  const isEcosystemView =
    activeView?.kind === 'infrastructure-ecosystem' ||
    activeView?.kind === 'infrastructure-detail'
  const isEcosystemDetailView =
    activeView?.kind === 'infrastructure-detail'
  const [replayOpen, setReplayOpen] = useState(false)
  const [arsenalOpen, setArsenalOpen] = useState(false)
  const [ragOpen, setRagOpen] = useState(true)
  const [wikiOpen, setWikiOpen] = useState(true)
  const [infraOpen, setInfraOpen] = useState(isInfrastructureView)
  const [capabilitiesOpen, setCapabilitiesOpen] = useState(isCapabilitiesView)
  const [ecosystemOpen, setEcosystemOpen] = useState(isEcosystemView)
  const infrastructureStatus = useInfrastructureStatus(infraOpen ? 30000 : null)
  const infrastructureOverall = infrastructureStatus.data?.overall
  const infrastructureStatusLabel = infrastructureOverall
    ? t(INFRASTRUCTURE_OVERALL_COPY[infrastructureOverall].label)
    : t('infrastructure.checking')

  // The URL-backed active view is the source of truth for what must be
  // visible. The infrastructure parent expands on any infrastructure route
  // and collapses when leaving the area. The capabilities group expands when
  // a capabilities/domain page requires it; the ecosystem group only expands
  // when a detail child requires it. Ordinary route changes never collapse a
  // group the user opened, and a manual collapse is preserved unless the
  // current URL cannot be located without expanding its parent.
  useEffect(() => {
    setInfraOpen(isInfrastructureView)
    if (isCapabilitiesView) setCapabilitiesOpen(true)
    if (isEcosystemDetailView) setEcosystemOpen(true)
  }, [
    activeView?.kind,
    activeView?.params?.id,
    isInfrastructureView,
    isCapabilitiesView,
    isEcosystemDetailView,
  ])

  const isDomainDetail = (id: string) =>
    activeView?.kind === 'infrastructure-domain' &&
    activeView.params?.id === id

  const isEcosystemDetail = (id: string) =>
    activeView?.kind === 'infrastructure-detail' &&
    activeView.params?.id === id

  const openProduct = (kind: 'project-replay' | 'arsenal', title: string) => {
    openView(kind, undefined, title)
  }

  const openWikiRoot = () => {
    setWikiOpen(true)
    openView('dossiers', undefined, t('nav.dossiers'))
  }

  return (
    <aside className="context-panel" aria-label={t('nav.contextDirectory')}>
      <div className="panel-head">
        <MicroLabel>{t('nav.contextDirectory')}</MicroLabel>
        <span className="panel-head-mark">CTX</span>
      </div>

      <div className="tree-root">
        <button
          type="button"
          className={cx('tree-row', 'tree-row-root', activeView?.kind === 'home' && 'tree-row-active')}
          onClick={() => openView('home')}
        >
          <span className="tree-chevron">
            <Icon name="chevron-down" size={11} />
          </span>
          <span className="tree-icon tree-icon-accent">
            <Icon name="workbench" size={15} />
          </span>
          <span className="tree-label">{t('nav.workbench')}</span>
          <span className="tree-root-badge">{t('nav.root')}</span>
        </button>

        <div className="tree-children">
          <button type="button" className="tree-row tree-row-sub" onClick={() => openView('home')}>
            <span className="tree-indent" />
            <span className="tree-icon">
              <Icon name="grid" size={13} />
            </span>
            <span className="tree-label">{t('nav.overview')}</span>
          </button>

          <div className="tree-group">
            <div className="tree-row tree-row-product">
              <button
                type="button"
                className="tree-chevron-button"
                aria-label={ragOpen ? t('nav.collapseRag') : t('nav.expandRag')}
                aria-expanded={ragOpen}
                onClick={() => setRagOpen((value) => !value)}
              >
                <Icon name={ragOpen ? 'chevron-down' : 'chevron-right'} size={11} />
              </button>
              <button
                type="button"
                className={cx(
                  'tree-product-label',
                  activeView?.kind.startsWith('rag-') && 'active',
                )}
                onClick={() => {
                  setRagOpen(true)
                  openView('rag-dossiers', undefined, t('nav.ragLab'))
                }}
                title={t('nav.openRag')}
              >
                <span className="tree-icon">
                  <Icon name="database" size={13} />
                </span>
                <span className="tree-label">{t('nav.ragLab')}</span>
              </button>
            </div>
            {ragOpen && (
              <div className="tree-subtree">
                <TreeLeaf
                  icon="database"
                  label={t('nav.ragDatasets')}
                  active={activeView?.kind === 'rag-datasets' || activeView?.kind === 'rag-dataset'}
                  onClick={() => openView('rag-datasets')}
                />
                <TreeLeaf
                  icon="folder"
                  label={t('nav.ragDossiers')}
                  active={activeView?.kind === 'rag-dossiers' || activeView?.kind === 'rag-dossier' || activeView?.kind === 'rag-run'}
                  onClick={() => openView('rag-dossiers')}
                />
              </div>
            )}
          </div>

          <div className="tree-group">
            <div className="tree-row tree-row-product">
              <button
                type="button"
                className="tree-chevron-button"
                aria-label={replayOpen ? t('nav.collapseReplay') : t('nav.expandReplay')}
                aria-expanded={replayOpen}
                onClick={() => setReplayOpen((value) => !value)}
              >
                <Icon name={replayOpen ? 'chevron-down' : 'chevron-right'} size={11} />
              </button>
              <button
                type="button"
                className={cx('tree-product-label', activeView?.kind === 'project-replay' && 'active')}
                onClick={() => {
                  setReplayOpen(true)
                  openProduct('project-replay', t('nav.projectReplay'))
                }}
              >
                <span className="tree-icon">
                  <Icon name="terminal" size={13} />
                </span>
                <span className="tree-label">{t('nav.projectReplay')}</span>
                <span className="tree-count">0</span>
              </button>
            </div>
            {replayOpen && (
              <div className="tree-empty-row">
                <span className="tree-branch">└</span>
                <span>{t('nav.noProjects')}</span>
              </div>
            )}
          </div>

          <div className="tree-group">
            <div className="tree-row tree-row-product">
              <button
                type="button"
                className="tree-chevron-button"
                aria-label={arsenalOpen ? t('nav.collapseArsenal') : t('nav.expandArsenal')}
                aria-expanded={arsenalOpen}
                onClick={() => setArsenalOpen((value) => !value)}
              >
                <Icon name={arsenalOpen ? 'chevron-down' : 'chevron-right'} size={11} />
              </button>
              <button
                type="button"
                className={cx('tree-product-label', activeView?.kind === 'arsenal' && 'active')}
                onClick={() => {
                  setArsenalOpen(true)
                  openProduct('arsenal', t('nav.personalArsenal'))
                }}
              >
                <span className="tree-icon">
                  <Icon name="layers" size={13} />
                </span>
                <span className="tree-label">{t('nav.personalArsenal')}</span>
                <span className="tree-count">0</span>
              </button>
            </div>
            {arsenalOpen && (
              <div className="tree-empty-row">
                <span className="tree-branch">└</span>
                <span>{t('nav.noTools')}</span>
              </div>
            )}
          </div>

          <div className="tree-group">
            <div className="tree-row tree-row-product">
              <button
                type="button"
                className="tree-chevron-button"
                aria-label={wikiOpen ? t('nav.collapseWiki') : t('nav.expandWiki')}
                aria-expanded={wikiOpen}
                onClick={() => setWikiOpen((value) => !value)}
              >
                <Icon name={wikiOpen ? 'chevron-down' : 'chevron-right'} size={11} />
              </button>
              <button
                type="button"
                className="tree-product-label"
                onClick={openWikiRoot}
                title={t('nav.openWiki')}
              >
                <span className="tree-icon">
                  <Icon name="book" size={13} />
                </span>
                <span className="tree-label">{t('nav.personalWiki')}</span>
              </button>
            </div>

            {wikiOpen && (
              <div className="tree-subtree">
                <TreeLeaf
                  icon="folder"
                  label={t('nav.dossiers')}
                  active={activeView?.kind === 'dossiers' || activeView?.kind === 'dossier'}
                  onClick={() => openView('dossiers')}
                />
                <TreeLeaf
                  icon="layers"
                  label={t('nav.cards')}
                  active={activeView?.kind === 'cards' || activeView?.kind === 'card'}
                  onClick={() => openView('cards')}
                />
                <TreeLeaf
                  icon="page"
                  label={t('nav.pages')}
                  active={activeView?.kind === 'pages' || activeView?.kind === 'page'}
                  onClick={() => openView('pages')}
                />
              </div>
            )}
          </div>

          <div className="tree-divider" />

          <button
            type="button"
            className={cx(activeClass(activeView, 'capture'), 'tree-capture')}
            onClick={() => openView('capture')}
          >
            <span className="tree-indent" />
            <span className="tree-icon tree-icon-capture">
              <Icon name="bolt" size={13} />
            </span>
            <span className="tree-label">{t('nav.capture')}</span>
            <span className="shortcut-hint">⌘N</span>
          </button>
        </div>
      </div>

      <div className="infra-nav">
        <div className="tree-row tree-row-product infra-nav-head">
          <button
            type="button"
            className="tree-chevron-button"
            aria-label={
              infraOpen
                ? t('nav.collapseInfrastructure')
                : t('nav.expandInfrastructure')
            }
            aria-expanded={infraOpen}
            onClick={() => setInfraOpen((value) => !value)}
          >
            <Icon name={infraOpen ? 'chevron-down' : 'chevron-right'} size={11} />
          </button>
          <button
            type="button"
            className={cx('tree-product-label', isInfrastructureView && 'active')}
            onClick={() => {
              setInfraOpen(true)
              openView(
                'infrastructure',
                undefined,
                t('nav.architectureOverview'),
              )
            }}
          >
            <span className="tree-icon">
              <Icon name="workbench" size={13} />
            </span>
            <span className="tree-label">{t('nav.infrastructure')}</span>
          </button>
        </div>
        {infraOpen && (
          <div className="tree-subtree">
            <InfraLeaf
              icon="grid"
              label={t('nav.architectureOverview')}
              active={activeView?.kind === 'infrastructure'}
              onClick={() =>
                openView(
                  'infrastructure',
                  undefined,
                  t('nav.architectureOverview'),
                )
              }
            />
            <div className="tree-group infra-group">
              <div className="tree-row tree-row-product infra-group-head">
                <button
                  type="button"
                  className="tree-chevron-button"
                  aria-label={
                    capabilitiesOpen
                      ? t('nav.collapseCoreCapabilities')
                      : t('nav.expandCoreCapabilities')
                  }
                  aria-expanded={capabilitiesOpen}
                  onClick={() => setCapabilitiesOpen((value) => !value)}
                >
                  <Icon
                    name={capabilitiesOpen ? 'chevron-down' : 'chevron-right'}
                    size={11}
                  />
                </button>
                <button
                  type="button"
                  className={cx(
                    'tree-product-label',
                    isCapabilitiesView && 'active',
                  )}
                  onClick={() => {
                    setCapabilitiesOpen(true)
                    openView(
                      'infrastructure-capabilities',
                      undefined,
                      t('nav.coreCapabilities'),
                    )
                  }}
                >
                  <span className="tree-icon">
                    <Icon name="tool" size={13} />
                  </span>
                  <span className="tree-label">{t('nav.coreCapabilities')}</span>
                </button>
              </div>

              {capabilitiesOpen && (
                <div className="tree-subtree infra-subtree-nested">
                  {ENGINEERING_DOMAINS.map((domain) => (
                    <InfraLeaf
                      nested
                      icon={domain.icon}
                      key={domain.id}
                      label={
                        locale === 'zh-CN'
                          ? t(domain.nameZhKey)
                          : t(domain.nameEnKey)
                      }
                      active={isDomainDetail(domain.id)}
                      onClick={() => {
                        setCapabilitiesOpen(true)
                        openView(
                          'infrastructure-domain',
                          { id: domain.id },
                          t(domain.nameEnKey),
                        )
                      }}
                    />
                  ))}
                </div>
              )}
            </div>

            <div className="tree-group infra-group">
              <div className="tree-row tree-row-product infra-group-head">
                <button
                  type="button"
                  className="tree-chevron-button"
                  aria-label={
                    ecosystemOpen
                      ? t('nav.collapseEcosystem')
                      : t('nav.expandEcosystem')
                  }
                  aria-expanded={ecosystemOpen}
                  onClick={() => setEcosystemOpen((value) => !value)}
                >
                  <Icon
                    name={ecosystemOpen ? 'chevron-down' : 'chevron-right'}
                    size={11}
                  />
                </button>
                <button
                  type="button"
                  className={cx('tree-product-label', isEcosystemView && 'active')}
                  onClick={() => {
                    setEcosystemOpen(true)
                    openView(
                      'infrastructure-ecosystem',
                      undefined,
                      t('nav.ecosystemInfrastructure'),
                    )
                  }}
                >
                  <span className="tree-icon">
                    <Icon name="layers" size={13} />
                  </span>
                  <span className="tree-label">
                    {t('nav.ecosystemInfrastructure')}
                  </span>
                </button>
              </div>

              {ecosystemOpen && (
                <div className="tree-subtree infra-subtree-nested">
                  <div className="infra-nav-group-label">
                    {t('nav.thirdPartyPlatforms')}
                  </div>
                  <InfraLeaf
                    nested
                    icon="compose"
                    label={t('nav.langchain')}
                    active={isEcosystemDetail('langchain')}
                    onClick={() =>
                      openView(
                        'infrastructure-detail',
                        { id: 'langchain' },
                        t('nav.langchain'),
                      )
                    }
                  />
                  <InfraLeaf
                    nested
                    icon="agent"
                    label={t('nav.langgraph')}
                    active={isEcosystemDetail('langgraph')}
                    onClick={() =>
                      openView(
                        'infrastructure-detail',
                        { id: 'langgraph' },
                        t('nav.langgraph'),
                      )
                    }
                  />
                  <InfraLeaf
                    nested
                    icon="langfuse"
                    label={t('nav.langfuse')}
                    active={isEcosystemDetail('langfuse')}
                    onClick={() =>
                      openView(
                        'infrastructure-detail',
                        { id: 'langfuse' },
                        t('nav.langfuse'),
                      )
                    }
                  />

                  <div className="infra-nav-group-label">
                    {t('nav.agentProtocols')}
                  </div>
                  <InfraLeaf
                    nested
                    icon="link"
                    label={t('nav.mcpAdapters')}
                    active={isEcosystemDetail('mcp-adapters')}
                    onClick={() =>
                      openView(
                        'infrastructure-detail',
                        { id: 'mcp-adapters' },
                        t('nav.mcpAdapters'),
                      )
                    }
                  />
                  <InfraLeaf
                    nested
                    icon="network"
                    label={t('nav.a2a')}
                    active={isEcosystemDetail('a2a')}
                    onClick={() =>
                      openView(
                        'infrastructure-detail',
                        { id: 'a2a' },
                        t('nav.a2a'),
                      )
                    }
                  />
                </div>
              )}
            </div>

            <InfraLeaf
              icon="server"
              label={t('nav.localInfrastructure')}
              active={activeView?.kind === 'local-infrastructure'}
              onClick={() =>
                openView(
                  'local-infrastructure',
                  undefined,
                  t('nav.localInfrastructure'),
                )
              }
              status={
                <span
                  className={cx(
                    'infra-status-light',
                    infrastructureOverall &&
                      `infra-status-${infrastructureOverall}`,
                  )}
                  title={infrastructureStatusLabel}
                  aria-label={infrastructureStatusLabel}
                  role="img"
                />
              }
            />
          </div>
        )}
      </div>

      <div className="context-footer">
        <div className="context-footer-row">
          <span className="micro-label">{t('nav.session')}</span>
          <span className="session-id">{t('nav.local')}</span>
        </div>
        <div className="context-footer-row">
          <span className={cx('api-dot', `api-dot-${apiStatus}`)} />
          <span className="context-status">
            {apiStatus === 'online' ? t('nav.apiConnected') : apiStatus === 'offline' ? t('nav.apiOffline') : t('nav.apiChecking')}
          </span>
          <Icon name="database" size={12} className="context-db-icon" />
        </div>
        <div className="context-footer-meta">{t('nav.phase')}</div>
      </div>
    </aside>
  )
}

function TreeLeaf({
  icon,
  label,
  active,
  onClick,
}: {
  icon: IconName
  label: string
  active: boolean
  onClick: () => void
}) {
  return (
    <button
      type="button"
      className={cx('tree-row', 'tree-row-leaf', active && 'tree-row-active')}
      onClick={onClick}
    >
      <span className="tree-branch">├</span>
      <span className="tree-icon">
        <Icon name={icon} size={12} />
      </span>
      <span className="tree-label">{label}</span>
    </button>
  )
}

function InfraLeaf({
  icon,
  label,
  active,
  onClick,
  nested = false,
  status,
}: {
  icon: IconName
  label: string
  active: boolean
  onClick: () => void
  nested?: boolean
  status?: ReactNode
}) {
  return (
    <button
      type="button"
      className={cx(
        'tree-row',
        'tree-row-leaf',
        nested && 'tree-row-leaf-nested',
        active && 'tree-row-active',
      )}
      onClick={onClick}
    >
      <span className="tree-branch">{nested ? '·' : '├'}</span>
      <span className="tree-icon">
        <Icon name={icon} size={12} />
      </span>
      <span className="tree-label">{label}</span>
      {status}
    </button>
  )
}
