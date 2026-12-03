/**
 * In-memory editor dirty state. This is not a persistence layer: drafts are
 * lost on refresh by design (SF-06 contract).
 */
export interface PageDraftHandle {
  dirty: boolean
  save: () => Promise<boolean>
  discard: () => void
}

const handles = new Map<string, PageDraftHandle>()

export function registerPageDraft(
  pageId: string,
  handle: PageDraftHandle,
): () => void {
  handles.set(pageId, handle)
  return () => {
    if (handles.get(pageId) === handle) handles.delete(pageId)
  }
}

export function getPageDraft(pageId: string): PageDraftHandle | undefined {
  return handles.get(pageId)
}
