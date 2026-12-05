import {
  useCallback,
  useEffect,
  useState,
  type CSSProperties,
  type KeyboardEvent as ReactKeyboardEvent,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from 'react'
import { api } from './api'
import { ChatPanel } from './components/ChatPanel'
import { ContextTree } from './components/ContextTree'
import { Icon } from './components/Icon'
import { LanguageSwitcher } from './components/LanguageSwitcher'
import { Modal } from './components/Modal'
import { TabStrip } from './components/TabStrip'
import { ThemeSwitcher } from './components/ThemeSwitcher'
import { useToast } from './components/Toast'
import { useI18n } from './i18n'
import type { MessageKey } from './i18n/messages'
import {
  getEngineeringDomain,
  legacyDomainTarget,
} from './infrastructure/engineeringCapabilities'
import { infrastructureDetailTitleKey } from './infrastructure/registry'
import type {
  OpenPageSession,
  OpenView,
  ViewKind,
  ViewParams,
  ViewState,
  WorkSession,
  WorkspaceSnapshot,
} from './types'
import { clamp, cx } from './utils'
import { getPageDraft } from './pageDrafts'
import {
  HOME_VIEW,
  LEGACY_ACTIVE_STORAGE_KEY,
  LEGACY_TABS_STORAGE_KEY,
  LEGACY_V2_WORKSPACE_KEY,
  WORKSPACE_STORAGE_KEY,
  decideWorkSessionClose,
  migrateLegacyWorkspace,
  readWorkspaceSnapshot,
  workSessionView,
} from './workSessions'
import { CardDetailView } from './views/CardDetailView'
import { CardsView } from './views/CardsView'
import { CaptureView } from './views/CaptureView'
import { DossierDetailView } from './views/DossierDetailView'
import { DossiersView } from './views/DossiersView'
import { DraftView } from './views/DraftView'
import { HomeView } from './views/HomeView'
import { InfrastructureCapabilitiesView } from './views/InfrastructureCapabilitiesView'
import { InfrastructureDetailView } from './views/InfrastructureDetailView'
import { InfrastructureDomainView } from './views/InfrastructureDomainView'
import { InfrastructureEcosystemView } from './views/InfrastructureEcosystemView'
import { InfrastructureView } from './views/InfrastructureView'
import { LocalInfrastructureView } from './views/LocalInfrastructureView'
import { PageReaderView } from './views/PageReaderView'
import { PagesView } from './views/PagesView'
import { PlaceholderView } from './views/PlaceholderView'
import { RagDatasetView } from './views/rag/RagDatasetView'
import { RagDatasetsView } from './views/rag/RagDatasetsView'
import { RagDossiersView } from './views/rag/RagDossiersView'
import { RagDossierView } from './views/rag/RagDossierView'
import { RagRunView } from './views/rag/RagRunView'

const LAYOUT_STORAGE_KEY = 'paw.workspace.layout.v1'

type ApiStatus = 'checking' | 'online' | 'offline'

interface LayoutState {
  leftWidth: number
  rightWidth: number
  rightCollapsed: boolean
}

const DEFAULT_LAYOUT: LayoutState = {
  leftWidth: 272,
  rightWidth: 360,
  rightCollapsed: false,
}

function defaultTitle(
  kind: ViewKind,
  params: ViewParams | undefined,
  t: (key: MessageKey) => string,
): string {
  if (params?.title) return params.title
  switch (kind) {
    case 'home':
      return t('tabs.workbench')
    case 'capture':
      return t('tabs.capture')
    case 'cards':
      return t('tabs.cards')
    case 'card':
      return t('tabs.card')
    case 'dossiers':
      return t('tabs.dossiers')
    case 'dossier':
      return t('tabs.dossier')
    case 'pages':
      return t('tabs.pages')
    case 'page':
      return params?.title ? `${t('tabs.page')} · ${params.title}` : t('tabs.page')
    case 'draft':
      return t('tabs.draft')
    case 'rag-datasets':
      return t('tabs.ragDatasets')
    case 'rag-dataset':
      return t('tabs.ragDataset')
    case 'rag-dossiers':
      return t('tabs.ragDossiers')
    case 'rag-dossier':
      return t('tabs.ragDossier')
    case 'rag-run':
      return t('tabs.ragRun')
    case 'project-replay':
      return t('tabs.projectReplay')
    case 'arsenal':
      return t('tabs.arsenal')
    case 'infrastructure':
      return t('nav.architectureOverview')
    case 'infrastructure-capabilities':
      return t('nav.coreCapabilities')
    case 'infrastructure-domain': {
      const domain = getEngineeringDomain(params?.id)
      return domain ? t(domain.nameEnKey) : t('engcap.ui.title')
    }
    case 'infrastructure-ecosystem':
      return t('nav.ecosystemInfrastructure')
    case 'infrastructure-detail':
      if (params?.id === 'deployment') return t('nav.localInfrastructure')
      return t(infrastructureDetailTitleKey(params?.id))
    case 'local-infrastructure':
      return t('nav.localInfrastructure')
    default:
      return t('tabs.untitled')
  }
}

interface RouteState {
  kind: ViewKind
  params?: ViewParams
}

interface PawHistoryState {
  paw?: boolean
  title?: string
}

function decodeRouteId(value: string): string {
  try {
    return decodeURIComponent(value)
  } catch {
    return value
  }
}

function routeFromLocation(): RouteState | null {
  const path = window.location.hash.replace(/^#/, '').split('?')[0]
  const parts = path.split('/').filter(Boolean)
  if (parts.length === 0) return { kind: 'home' }
  if (parts.length === 1) {
    switch (parts[0]) {
      case 'capture':
        return { kind: 'capture' }
      case 'cards':
        return { kind: 'cards' }
      case 'dossiers':
        return { kind: 'dossiers' }
      case 'pages':
        return { kind: 'pages' }
      case 'rag':
        return null
      case 'project-replay':
        return { kind: 'project-replay' }
      case 'arsenal':
        return { kind: 'arsenal' }
      case 'infrastructure':
        return { kind: 'infrastructure' }
      case 'local-infrastructure':
        return { kind: 'local-infrastructure' }
      default:
        return null
    }
  }
  if (parts[0] === 'infrastructure') {
    if (parts.length === 2) {
      if (parts[1] === 'capabilities') {
        return { kind: 'infrastructure-capabilities' }
      }
      if (parts[1] === 'ecosystem') {
        return { kind: 'infrastructure-ecosystem' }
      }
      const id = decodeRouteId(parts[1])
      // The standalone Deployment detail page was removed; keep old links
      // working by sending them to the real local-runtime operations page.
      if (id === 'deployment') return { kind: 'local-infrastructure' }
      return { kind: 'infrastructure-detail', params: { id } }
    }
    if (parts.length === 3) {
      const [, collection, rawId] = parts
      const id = decodeRouteId(rawId)
      if (collection === 'capabilities') {
        // Legacy eight-domain links must not render the retired taxonomy.
        // A precise single-domain target may redirect; many-to-many legacy
        // categories fall back to the six-domain overview.
        const legacy = legacyDomainTarget(id)
        if (legacy) {
          return legacy.domainId
            ? { kind: 'infrastructure-domain', params: { id: legacy.domainId } }
            : { kind: 'infrastructure-capabilities' }
        }
        return { kind: 'infrastructure-domain', params: { id } }
      }
      if (collection === 'ecosystem') {
        return { kind: 'infrastructure-detail', params: { id } }
      }
    }
  }
  if (parts.length === 2) {
    const [head, rawId] = parts
    const id = decodeRouteId(rawId)
    if (head === 'cards') return { kind: 'card', params: { id } }
    if (head === 'dossiers') return { kind: 'dossier', params: { id } }
    if (head === 'pages') return { kind: 'page', params: { id } }
    if (head === 'drafts') return { kind: 'draft', params: { id } }
  }
  if (parts.length === 3 && parts[0] === 'rag') {
    const [, collection, rawId] = parts
    const id = decodeRouteId(rawId)
    if (collection === 'datasets') return { kind: 'rag-dataset', params: { id } }
    if (collection === 'dossiers') return { kind: 'rag-dossier', params: { id } }
    if (collection === 'runs') return { kind: 'rag-run', params: { id } }
  }
  if (parts.length === 2 && parts[0] === 'rag') {
    if (parts[1] === 'datasets') return { kind: 'rag-datasets' }
    if (parts[1] === 'dossiers') return { kind: 'rag-dossiers' }
  }
  return null
}

function pathForView(view: ViewState): string {
  const id = view.params?.id ? encodeURIComponent(view.params.id) : ''
  switch (view.kind) {
    case 'home':
      return '/'
    case 'capture':
      return '/capture'
    case 'cards':
      return '/cards'
    case 'card':
      return id ? `/cards/${id}` : '/cards'
    case 'dossiers':
      return '/dossiers'
    case 'dossier':
      return id ? `/dossiers/${id}` : '/dossiers'
    case 'pages':
      return '/pages'
    case 'page':
      return id ? `/pages/${id}` : '/pages'
    case 'draft':
      return id ? `/drafts/${id}` : '/drafts'
    case 'rag-datasets':
      return '/rag/datasets'
    case 'rag-dataset':
      return id ? `/rag/datasets/${id}` : '/rag/datasets'
    case 'rag-dossiers':
      return '/rag/dossiers'
    case 'rag-dossier':
      return id ? `/rag/dossiers/${id}` : '/rag/dossiers'
    case 'rag-run':
      return id ? `/rag/runs/${id}` : '/rag/dossiers'
    case 'project-replay':
      return '/project-replay'
    case 'arsenal':
      return '/arsenal'
    case 'infrastructure':
      return '/infrastructure'
    case 'infrastructure-capabilities':
      return '/infrastructure/capabilities'
    case 'infrastructure-domain':
      return id
        ? `/infrastructure/capabilities/${id}`
        : '/infrastructure/capabilities'
    case 'infrastructure-ecosystem':
      return '/infrastructure/ecosystem'
    case 'infrastructure-detail':
      if (view.params?.id === 'deployment') return '/local-infrastructure'
      return id ? `/infrastructure/ecosystem/${id}` : '/infrastructure/ecosystem'
    case 'local-infrastructure':
      return '/local-infrastructure'
    default:
      return '/'
  }
}

function routeToView(route: RouteState, title: string | undefined): ViewState {
  return {
    kind: route.kind,
    params: route.params,
    ...(title?.trim() ? { title: title.trim() } : {}),
  }
}

function readHistoryTitle(): string | undefined {
  const state = window.history.state as PawHistoryState | null
  return state?.paw && typeof state.title === 'string' ? state.title : undefined
}

function writeHistory(
  view: ViewState,
  title: string | undefined,
  replace: boolean,
): void {
  const path = pathForView(view)
  const state: PawHistoryState = {
    paw: true,
    title: title?.trim() || view.title,
  }
  if (replace) {
    window.history.replaceState(state, '', `#${path}`)
  } else {
    window.history.pushState(state, '', `#${path}`)
  }
}

function readJson<T>(key: string): T | null {
  try {
    const raw = localStorage.getItem(key)
    return raw ? (JSON.parse(raw) as T) : null
  } catch {
    return null
  }
}

function writeJson(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    // Storage may be unavailable (private mode); the workspace still works in memory.
  }
}

function readWorkspace(): WorkspaceSnapshot {
  const stored = readWorkspaceSnapshot(readJson<unknown>(WORKSPACE_STORAGE_KEY))
  if (stored) return stored
  const legacyV2 = readWorkspaceSnapshot(
    readJson<unknown>(LEGACY_V2_WORKSPACE_KEY),
  )
  if (legacyV2) return legacyV2

  const legacyTabs = readJson<unknown>(LEGACY_TABS_STORAGE_KEY)
  let legacyActive: string | null = null
  try {
    legacyActive = localStorage.getItem(LEGACY_ACTIVE_STORAGE_KEY)
  } catch {
    legacyActive = null
  }
  return migrateLegacyWorkspace(legacyTabs, legacyActive)
}

function isNarrowLayout(): boolean {
  return (
    typeof window !== 'undefined' &&
    window.matchMedia('(max-width: 760px)').matches
  )
}

function readLayout(): LayoutState {
  const stored = readJson<Partial<LayoutState>>(LAYOUT_STORAGE_KEY)
  const narrow = isNarrowLayout()
  if (!stored) {
    return { ...DEFAULT_LAYOUT, rightCollapsed: narrow }
  }
  return {
    leftWidth: clamp(Number(stored.leftWidth) || DEFAULT_LAYOUT.leftWidth, 228, 380),
    rightWidth: clamp(Number(stored.rightWidth) || DEFAULT_LAYOUT.rightWidth, 312, 500),
    // At narrow widths the Chat is a drawer, not a fixed column. Start closed
    // so the main workspace gets the full available width.
    rightCollapsed: narrow ? true : Boolean(stored.rightCollapsed),
  }
}

export default function App() {
  const { notify } = useToast()
  const { locale, t } = useI18n()
  const [boot] = useState<WorkspaceSnapshot>(() => {
    const workspace = readWorkspace()
    const route = routeFromLocation()
    if (!route) return workspace
    return {
      ...workspace,
      fixedView: routeToView(route, readHistoryTitle()),
      activeWorkSessionId: null,
    }
  })
  const [layout, setLayout] = useState<LayoutState>(readLayout)
  const [fixedView, setFixedView] = useState<ViewState>(boot.fixedView)
  const [workSessions, setWorkSessions] = useState<WorkSession[]>(
    boot.workSessions,
  )
  const [activeWorkSessionId, setActiveWorkSessionId] = useState<string | null>(
    boot.activeWorkSessionId,
  )
  const [immersive, setImmersive] = useState(false)
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking')
  const [pendingClose, setPendingClose] = useState<WorkSession | null>(null)
  const activeWorkSession =
    workSessions.find((session) => session.id === activeWorkSessionId) ?? null
  const activeViewState = activeWorkSession
    ? workSessionView(activeWorkSession)
    : fixedView

  useEffect(() => {
    const snapshot: WorkspaceSnapshot = {
      version: 3,
      fixedView,
      workSessions,
      activeWorkSessionId,
    }
    writeJson(WORKSPACE_STORAGE_KEY, snapshot)
  }, [fixedView, workSessions, activeWorkSessionId])

  useEffect(() => {
    writeJson(LAYOUT_STORAGE_KEY, layout)
  }, [layout])

  useEffect(() => {
    const media = window.matchMedia('(max-width: 760px)')
    const handleChange = () => {
      if (media.matches) {
        // Entering the narrow layout collapses the Chat drawer. Opening it is
        // still an explicit user action via the Chrome toggle.
        setLayout((previous) =>
          previous.rightCollapsed
            ? previous
            : { ...previous, rightCollapsed: true },
        )
      }
    }
    handleChange()
    media.addEventListener('change', handleChange)
    return () => media.removeEventListener('change', handleChange)
  }, [])

  const viewTitle = (view: ViewState): string =>
    view.title?.trim() || defaultTitle(view.kind, view.params, t)

  useEffect(() => {
    document.title = `${viewTitle(activeViewState)} · Personal AI Workbench`
    // viewTitle is derived from activeViewState and the current locale.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeViewState, locale])

  useEffect(() => {
    // Normalize the initial URL without creating an extra history entry.
    writeHistory(activeViewState, viewTitle(activeViewState), true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const checkApi = useCallback(async (quiet = false) => {
    if (!quiet) setApiStatus('checking')
    try {
      const health = await api.health()
      if (health.status !== 'ok') throw new Error(t('app.healthError'))
      setApiStatus('online')
    } catch {
      setApiStatus('offline')
    }
  }, [t])

  useEffect(() => {
    void checkApi()
    const timer = window.setInterval(() => void checkApi(true), 30000)
    return () => window.clearInterval(timer)
  }, [checkApi])

  const openView = useCallback<OpenView>((kind, params, title) => {
    const resolvedTitle = title?.trim() || defaultTitle(kind, params, t)
    const nextView: ViewState = { kind, params, title: resolvedTitle }
    setFixedView(nextView)
    setActiveWorkSessionId(null)
    setImmersive(false)
    writeHistory(
      nextView,
      resolvedTitle,
      window.location.hash === `#${pathForView(nextView)}`,
    )
  }, [t])

  const selectWorkSession = useCallback(
    (id: string) => {
      const session = workSessions.find((item) => item.id === id)
      if (!session) return
      setActiveWorkSessionId(id)
      setImmersive(false)
      writeHistory(workSessionView(session), session.title, true)
    },
    [workSessions],
  )

  const removeWorkSession = useCallback(
    (id: string) => {
      const remaining = workSessions.filter((item) => item.id !== id)
      setWorkSessions(remaining)
      setImmersive(false)
      if (activeWorkSessionId === id) {
        setActiveWorkSessionId(null)
        writeHistory(fixedView, viewTitle(fixedView), true)
      }
    },
    [activeWorkSessionId, fixedView, t, workSessions],
  )

  const closeWorkSession = useCallback(
    (id: string) => {
      const session = workSessions.find((item) => item.id === id)
      if (!session) return
      const decision = decideWorkSessionClose(session)
      if (decision.status === 'confirm') {
        setPendingClose(session)
        return
      }
      if (decision.status === 'blocked') {
        notify(t(decision.reasonKey), 'danger')
        return
      }
      removeWorkSession(id)
    },
    [notify, removeWorkSession, t, workSessions],
  )

  const resolvePendingClose = useCallback(
    async (action: 'save_and_close' | 'discard_and_close' | 'cancel') => {
      const session = pendingClose
      if (!session) return
      if (action === 'cancel') {
        setPendingClose(null)
        return
      }
      const draft = getPageDraft(session.pageId)
      if (action === 'save_and_close' && draft) {
        const saved = await draft.save()
        if (!saved) {
          notify(t('page.saveFailed'), 'danger')
          return
        }
      }
      if (action === 'discard_and_close') draft?.discard()
      setPendingClose(null)
      removeWorkSession(session.id)
    },
    [notify, pendingClose, removeWorkSession, t],
  )

  const openPageWorkSession = useCallback<OpenPageSession>(
    (pageId, sourceDossierId, title) => {
      const existing = workSessions.find((item) => item.pageId === pageId)
      if (existing) {
        setActiveWorkSessionId(existing.id)
        setImmersive(false)
        writeHistory(workSessionView(existing), existing.title, true)
        return
      }
      const session: WorkSession = {
        id: `page:${pageId}`,
        kind: 'page',
        pageId,
        title: title?.trim() || t('tabs.page'),
        ...(sourceDossierId ? { sourceDossierId } : {}),
      }
      setWorkSessions((previous) => [...previous, session])
      setActiveWorkSessionId(session.id)
      setImmersive(false)
      writeHistory(workSessionView(session), session.title, false)
    },
    [t, workSessions],
  )

  const restoreFromLocation = useCallback(() => {
    const route = routeFromLocation()
    const nextView = route
      ? routeToView(route, readHistoryTitle())
      : HOME_VIEW
    setFixedView(nextView)
    setActiveWorkSessionId(null)
    setImmersive(false)
    writeHistory(nextView, viewTitle(nextView), true)
  }, [t])

  useEffect(() => {
    const handleLocation = () => restoreFromLocation()
    window.addEventListener('popstate', handleLocation)
    window.addEventListener('hashchange', handleLocation)
    return () => {
      window.removeEventListener('popstate', handleLocation)
      window.removeEventListener('hashchange', handleLocation)
    }
  }, [restoreFromLocation])

  const startResize = (
    side: 'left' | 'right',
    event: ReactPointerEvent<HTMLDivElement>,
  ) => {
    if (immersive) return
    event.preventDefault()
    const startX = event.clientX
    const startWidth = side === 'left' ? layout.leftWidth : layout.rightWidth
    document.body.classList.add('is-resizing')

    const onMove = (move: PointerEvent) => {
      const delta = move.clientX - startX
      if (side === 'left') {
        setLayout((previous) => ({
          ...previous,
          leftWidth: clamp(startWidth + delta, 228, 380),
        }))
      } else {
        setLayout((previous) => ({
          ...previous,
          rightWidth: clamp(startWidth - delta, 312, 500),
        }))
      }
    }

    const stop = () => {
      document.body.classList.remove('is-resizing')
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('pointerup', stop)
      window.removeEventListener('pointercancel', stop)
    }

    window.addEventListener('pointermove', onMove)
    window.addEventListener('pointerup', stop)
    window.addEventListener('pointercancel', stop)
  }

  const nudgeWidth = (
    side: 'left' | 'right',
    event: ReactKeyboardEvent<HTMLDivElement>,
  ) => {
    const step = event.shiftKey ? 32 : 8
    if (side === 'left' && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
      event.preventDefault()
      setLayout((previous) => ({
        ...previous,
        leftWidth: clamp(previous.leftWidth + (event.key === 'ArrowRight' ? step : -step), 228, 380),
      }))
    }
    if (side === 'right' && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
      event.preventDefault()
      setLayout((previous) => ({
        ...previous,
        rightWidth: clamp(
          previous.rightWidth + (event.key === 'ArrowLeft' ? step : -step),
          312,
          500,
        ),
      }))
    }
  }

  useEffect(() => {
    const handleKey = (event: globalThis.KeyboardEvent) => {
      const mod = event.metaKey || event.ctrlKey
      if (mod && event.key.toLowerCase() === 'n') {
        event.preventDefault()
        openView('capture')
      }
      if (mod && event.key === '\\') {
        event.preventDefault()
        setLayout((previous) => ({
          ...previous,
          rightCollapsed: !previous.rightCollapsed,
        }))
      }
      if (event.key === 'Escape' && immersive) {
        event.preventDefault()
        setImmersive(false)
      }
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [immersive, openView])

  const style = {
    '--left-width': `${layout.leftWidth}px`,
    '--right-width': `${layout.rightWidth}px`,
  } as CSSProperties

  return (
      <div className={cx('app-shell', immersive && 'app-shell-immersive')} style={style}>
        <header className="app-chrome">
        <div className="brand-bar">
          <div className="brand">
            <span className="brand-glyph">
              <Icon name="workbench" size={18} />
            </span>
            <div className="brand-copy">
              <strong>Personal AI Workbench</strong>
              <span>{t('app.tagline')}</span>
            </div>
          </div>
          <div className="brand-center" aria-hidden="true">
            <span className="brand-rule" />
            <span className="brand-env">{t('app.workspaceActive')}</span>
            <span className="brand-rule" />
          </div>
          <div className="brand-actions">
            <ThemeSwitcher />
            <LanguageSwitcher />
            <button
              type="button"
              className={cx('api-pill', `api-pill-${apiStatus}`)}
              onClick={() => void checkApi()}
              title={t('app.checkApi')}
            >
              <span className={cx('api-dot', `api-dot-${apiStatus}`)} />
              {apiStatus === 'online'
                ? t('app.apiOnline')
                : apiStatus === 'offline'
                  ? t('app.apiOffline')
                  : t('app.apiChecking')}
            </button>
            <button
              type="button"
              className={cx('icon-button topbar-icon', !layout.rightCollapsed && 'icon-button-active')}
              onClick={() =>
                setLayout((previous) => ({
                  ...previous,
                  rightCollapsed: !previous.rightCollapsed,
                }))
              }
              title={layout.rightCollapsed ? t('app.openChat') : t('app.collapseChat')}
              aria-label={layout.rightCollapsed ? t('app.openChat') : t('app.collapseChat')}
              aria-pressed={!layout.rightCollapsed}
            >
              <Icon name="panel-right" size={14} />
            </button>
          </div>
        </div>

        <div className="editor-bar">
          <TabStrip
            workSessions={workSessions}
            activeWorkSessionId={activeWorkSessionId}
            onSelect={selectWorkSession}
            onClose={closeWorkSession}
            onNewCapture={() => openView('capture')}
          />
          <div className="editor-bar-right">
            {immersive && (
              <span className="immersive-chip">
                <Icon name="maximize" size={10} /> {t('app.focusMode')}
              </span>
            )}
            <span className="editor-hint">
              <span className="kbd">⌘</span>{t('app.captureShortcut')}
            </span>
            <span className="editor-hint">
              <span className="kbd">⌘</span>{t('app.chatShortcut')}
            </span>
          </div>
        </div>
      </header>

      {apiStatus === 'offline' && (
        <div className="offline-banner" role="alert">
          <div className="offline-left">
            <Icon name="alert" size={14} />
            <span>
              {t('app.offlineBody', { url: '127.0.0.1:8000' })}
            </span>
          </div>
          <button type="button" className="button small ghost" onClick={() => void checkApi()}>
            <Icon name="refresh" size={12} /> {t('common.retry')}
          </button>
        </div>
      )}

      <div
        className={cx(
          'workspace',
          layout.rightCollapsed && 'workspace-chat-collapsed',
          immersive && 'workspace-immersive',
        )}
      >
        {!immersive && (
          <>
            <ContextTree activeView={activeViewState} openView={openView} apiStatus={apiStatus} />
            <ResizeHandle
              side="left"
              label={t('app.resizeContext')}
              onPointerDown={(event) => startResize('left', event)}
              onKeyDown={(event) => nudgeWidth('left', event)}
            />
          </>
        )}

        <main className="workspace-main">
          <div
            className="tab-content"
            key={
              activeWorkSession
                ? `work-session:${activeWorkSession.id}`
                : `${fixedView.kind}:${fixedView.params?.id ?? ''}`
            }
          >
            {renderView(activeViewState, {
              openView,
              openPageWorkSession,
              closePageSession: activeWorkSession
                ? () => closeWorkSession(activeWorkSession.id)
                : undefined,
              setImmersive,
              immersive,
            })}
          </div>
        </main>

        {!immersive && !layout.rightCollapsed && (
          <>
            <ResizeHandle
              side="right"
              label={t('app.resizeChat')}
              onPointerDown={(event) => startResize('right', event)}
              onKeyDown={(event) => nudgeWidth('right', event)}
            />
            <ChatPanel
              openView={openView}
              onCollapse={() =>
                setLayout((previous) => ({ ...previous, rightCollapsed: true }))
              }
            />
          </>
        )}
      </div>

      {pendingClose && (
        <Modal
          title={t('workSession.unsavedClose')}
          eyebrow={t('tabs.openTabs')}
          onClose={() => setPendingClose(null)}
          footer={
            <>
              <button
                type="button"
                className="button ghost"
                onClick={() => void resolvePendingClose('cancel')}
              >
                {t('common.cancel')}
              </button>
              <button
                type="button"
                className="button ghost"
                onClick={() => void resolvePendingClose('discard_and_close')}
              >
                {t('page.discardAndClose')}
              </button>
              <button
                type="button"
                className="button primary"
                onClick={() => void resolvePendingClose('save_and_close')}
              >
                {t('page.saveAndClose')}
              </button>
            </>
          }
        >
          <p>{t('page.unsavedBody')}</p>
        </Modal>
      )}
    </div>
  )
}

function ResizeHandle({
  side,
  label,
  onPointerDown,
  onKeyDown,
}: {
  side: 'left' | 'right'
  label: string
  onPointerDown: (event: ReactPointerEvent<HTMLDivElement>) => void
  onKeyDown: (event: ReactKeyboardEvent<HTMLDivElement>) => void
}) {
  return (
    <div
      className={cx('resize-divider', `resize-divider-${side}`)}
      role="separator"
      aria-label={label}
      aria-orientation="vertical"
      tabIndex={0}
      onPointerDown={onPointerDown}
      onKeyDown={onKeyDown}
    >
      <span className="resize-line" />
    </div>
  )
}

function renderView(
  view: ViewState,
  context: {
    openView: OpenView
    openPageWorkSession: OpenPageSession
    closePageSession?: () => void
    setImmersive: (value: boolean) => void
    immersive: boolean
  },
): ReactNode {
  const {
    openView,
    openPageWorkSession,
    closePageSession,
    setImmersive,
    immersive,
  } = context
  const id = view.params?.id

  switch (view.kind) {
    case 'home':
      return <HomeView openView={openView} />
    case 'capture':
      return <CaptureView openView={openView} />
    case 'cards':
      return <CardsView openView={openView} />
    case 'card':
      return id ? (
        <CardDetailView assetId={id} openView={openView} />
      ) : (
        <MissingTarget openView={openView} kind="card" />
      )
    case 'dossiers':
      return <DossiersView openView={openView} />
    case 'dossier':
      return id ? (
        <DossierDetailView
          dossierId={id}
          immersive={immersive}
          onEnterImmersive={() => setImmersive(true)}
          onExitImmersive={() => setImmersive(false)}
          openView={openView}
          openPageWorkSession={openPageWorkSession}
        />
      ) : (
        <MissingTarget openView={openView} kind="dossier" />
      )
    case 'pages':
      return (
        <PagesView
          openView={openView}
          openPageWorkSession={openPageWorkSession}
        />
      )
    case 'page':
      return id ? (
        <PageReaderView
          pageId={id}
          openView={openView}
          onClose={closePageSession ?? (() => openView('pages'))}
        />
      ) : (
        <MissingTarget openView={openView} kind="page" />
      )
    case 'draft':
      return id ? (
        <DraftView draftId={id} openView={openView} />
      ) : (
        <MissingTarget openView={openView} kind="draft" />
      )
    case 'rag-datasets':
      return <RagDatasetsView openView={openView} />
    case 'rag-dataset':
      return id ? (
        <RagDatasetView datasetId={id} openView={openView} />
      ) : (
        <MissingTarget openView={openView} kind="rag-dataset" />
      )
    case 'rag-dossiers':
      return <RagDossiersView openView={openView} />
    case 'rag-dossier':
      return id ? (
        <RagDossierView dossierId={id} openView={openView} />
      ) : (
        <MissingTarget openView={openView} kind="rag-dossier" />
      )
    case 'rag-run':
      return id ? (
        <RagRunView runId={id} openView={openView} />
      ) : (
        <MissingTarget openView={openView} kind="rag-run" />
      )
    case 'project-replay':
      return <PlaceholderView kind="project-replay" openView={openView} />
    case 'arsenal':
      return <PlaceholderView kind="arsenal" openView={openView} />
    case 'infrastructure':
      return <InfrastructureView openView={openView} />
    case 'infrastructure-capabilities':
      return <InfrastructureCapabilitiesView openView={openView} />
    case 'infrastructure-domain':
      return (
        <InfrastructureDomainView
          domainId={id ?? ''}
          openView={openView}
        />
      )
    case 'infrastructure-ecosystem':
      return <InfrastructureEcosystemView openView={openView} />
    case 'infrastructure-detail':
      // Legacy workspace snapshots may still point at the removed Deployment
      // detail entry; render the real local-runtime page instead.
      return id === 'deployment' ? (
        <LocalInfrastructureView openView={openView} />
      ) : (
        <InfrastructureDetailView
          infrastructureId={id ?? ''}
          openView={openView}
        />
      )
    case 'local-infrastructure':
      return <LocalInfrastructureView openView={openView} />
    default:
      return <HomeView openView={openView} />
  }
}

function MissingTarget({
  kind,
  openView,
}: {
  kind: 'card' | 'dossier' | 'page' | 'draft' | 'rag-dataset' | 'rag-dossier' | 'rag-run'
  openView: OpenView
}) {
  const { t } = useI18n()
  const labelKeys = {
    card: 'tabs.card',
    dossier: 'tabs.dossier',
    page: 'tabs.page',
    draft: 'tabs.draft',
    'rag-dataset': 'tabs.ragDataset',
    'rag-dossier': 'tabs.ragDossier',
    'rag-run': 'tabs.ragRun',
  } as const
  return (
    <div className="view-scroll">
      <div className="view-inner">
        <div className="missing-target">
          <Icon name="alert" size={20} />
          <h1>{t('app.missingTarget', { label: t(labelKeys[kind]) })}</h1>
          <p>{t('app.pageMissingBody')}</p>
          <button type="button" className="button primary" onClick={() => openView('home')}>
            {t('app.returnWorkbench')}
          </button>
        </div>
      </div>
    </div>
  )
}
