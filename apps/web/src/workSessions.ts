import { getPageDraft } from './pageDrafts'
import { VIEW_KINDS } from './types'
import type {
  ViewKind,
  ViewParams,
  ViewState,
  WorkSession,
  WorkSessionCloseDecision,
  WorkSessionClosePolicy,
  WorkspaceSnapshot,
} from './types'

export const WORKSPACE_STORAGE_KEY = 'paw.workspace.v3'
export const LEGACY_V2_WORKSPACE_KEY = 'paw.workspace.v2'
export const LEGACY_TABS_STORAGE_KEY = 'paw.workspace.tabs.v1'
export const LEGACY_ACTIVE_STORAGE_KEY = 'paw.workspace.active.v1'

export const HOME_VIEW: ViewState = { kind: 'home' }

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function isViewKind(value: unknown): value is ViewKind {
  return typeof value === 'string' && VIEW_KINDS.has(value as ViewKind)
}

function sanitizeParams(value: unknown): ViewParams | undefined {
  if (!isRecord(value)) return undefined
  const params: ViewParams = {}
  if (typeof value.id === 'string' && value.id) params.id = value.id
  if (typeof value.title === 'string' && value.title.trim()) {
    params.title = value.title
  }
  return Object.keys(params).length > 0 ? params : undefined
}

export function sanitizeView(value: unknown): ViewState | null {
  if (!isRecord(value) || !isViewKind(value.kind)) return null
  const params = sanitizeParams(value.params)
  const title =
    typeof value.title === 'string' && value.title.trim()
      ? value.title
      : undefined
  return {
    kind: value.kind,
    ...(params ? { params } : {}),
    ...(title ? { title } : {}),
  }
}

export function sanitizeWorkSession(value: unknown): WorkSession | null {
  if (!isRecord(value) || value.kind !== 'page') return null
  if (typeof value.id !== 'string' || !value.id) return null
  if (typeof value.pageId !== 'string' || !value.pageId) return null
  if (typeof value.title !== 'string' || !value.title.trim()) return null
  const baseVersionId =
    typeof value.baseVersionId === 'string' && value.baseVersionId
      ? value.baseVersionId
      : undefined
  const sourceDossierId =
    typeof value.sourceDossierId === 'string' && value.sourceDossierId
      ? value.sourceDossierId
      : undefined
  return {
    id: value.id,
    kind: 'page',
    pageId: value.pageId,
    title: value.title,
    ...(baseVersionId ? { baseVersionId } : {}),
    ...(sourceDossierId ? { sourceDossierId } : {}),
  }
}

export function readWorkspaceSnapshot(value: unknown): WorkspaceSnapshot | null {
  if (!isRecord(value)) return null

  // v2 held dossier Work Sessions; they are intentionally not upgraded.
  if (value.version === 2) {
    return {
      version: 3,
      fixedView: sanitizeView(value.fixedView) ?? HOME_VIEW,
      workSessions: [],
      activeWorkSessionId: null,
    }
  }

  if (value.version !== 3) return null

  const fixedView = sanitizeView(value.fixedView) ?? HOME_VIEW
  const workSessions = Array.isArray(value.workSessions)
    ? value.workSessions
        .map(sanitizeWorkSession)
        .filter((session): session is WorkSession => Boolean(session))
    : []
  const activeWorkSessionId =
    typeof value.activeWorkSessionId === 'string' &&
    workSessions.some((session) => session.id === value.activeWorkSessionId)
      ? value.activeWorkSessionId
      : null

  return {
    version: 3,
    fixedView,
    workSessions,
    activeWorkSessionId,
  }
}

/**
 * Legacy tabs were a mixed navigation history. They cannot prove that a tab
 * had a restorable Page Work Session context, so only the last active view is
 * kept as a Fixed View.
 */
export function migrateLegacyWorkspace(
  legacyTabs: unknown,
  legacyActiveId: unknown,
): WorkspaceSnapshot {
  const tabs = Array.isArray(legacyTabs) ? legacyTabs : []
  let fixedView: ViewState = HOME_VIEW

  if (typeof legacyActiveId === 'string') {
    const active = tabs.find(
      (tab) => isRecord(tab) && tab.id === legacyActiveId,
    )
    fixedView = sanitizeView(active) ?? HOME_VIEW
  }

  return {
    version: 3,
    fixedView,
    workSessions: [],
    activeWorkSessionId: null,
  }
}

export function workSessionView(session: WorkSession): ViewState {
  return {
    kind: 'page',
    params: { id: session.pageId },
    title: session.title,
  }
}

const pageClosePolicy: WorkSessionClosePolicy = (session) => {
  const draft = getPageDraft(session.pageId)
  if (draft?.dirty) {
    return {
      status: 'confirm',
      actions: ['save_and_close', 'discard_and_close', 'cancel'],
      messageKey: 'workSession.unsavedClose',
    }
  }
  return { status: 'allow' }
}

const CLOSE_POLICIES: Partial<
  Record<WorkSession['kind'], WorkSessionClosePolicy>
> = {
  page: pageClosePolicy,
}

export function decideWorkSessionClose(
  session: WorkSession,
): WorkSessionCloseDecision {
  const policy = CLOSE_POLICIES[session.kind]
  return policy
    ? policy(session)
    : { status: 'blocked', reasonKey: 'workSession.closeUnavailable' }
}
