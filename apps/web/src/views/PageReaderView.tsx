import { useCallback, useEffect, useState } from 'react'
import { api, errorMessage } from '../api'
import { ArtifactImage } from '../components/ArtifactImage'
import { Icon } from '../components/Icon'
import { Markdown } from '../components/Markdown'
import { useToast } from '../components/Toast'
import {
  EmptyState,
  ErrorBanner,
  MicroLabel,
  Skeleton,
  Tag,
} from '../components/ui'
import { useAsyncData } from '../hooks/useAsyncData'
import { registerPageDraft } from '../pageDrafts'
import type { OpenView, PageContent, PageDetailData, PageSection } from '../types'
import { formatDate } from '../utils'
import { useI18n } from '../i18n'

function parseContent(value: PageDetailData['current']['content_json'] | undefined): {
  content: PageContent | null
  malformed: boolean
} {
  if (!value) return { content: null, malformed: false }
  if (typeof value === 'object') return { content: value, malformed: false }
  try {
    const parsed: unknown = JSON.parse(value)
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
      return { content: parsed as PageContent, malformed: false }
    }
    return { content: null, malformed: true }
  } catch {
    return { content: null, malformed: true }
  }
}

export function PageReaderView({
  pageId,
  onClose,
  openView,
}: {
  pageId: string
  onClose: () => void
  openView: OpenView
}) {
  const { t } = useI18n()
  const { notify } = useToast()
  const { data, loading, error, reload, setData } = useAsyncData<PageDetailData>(
    (signal) => api.page(pageId, signal),
    [pageId],
  )
  const [editing, setEditing] = useState(false)
  const [draftText, setDraftText] = useState('')
  const [initialText, setInitialText] = useState('')
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)

  const startEditing = () => {
    const parsed = parseContent(data?.current?.content_json)
    const text = JSON.stringify(parsed.content ?? {}, null, 2)
    setDraftText(text)
    setInitialText(text)
    setSaveError(null)
    setEditing(true)
  }

  const saveDraft = useCallback(async (): Promise<boolean> => {
    if (!data?.current) return false
    let content: Record<string, unknown>
    try {
      const parsed: unknown = JSON.parse(draftText)
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        setSaveError(t('page.invalidJson'))
        return false
      }
      content = parsed as Record<string, unknown>
    } catch {
      setSaveError(t('page.invalidJson'))
      return false
    }
    setSaving(true)
    setSaveError(null)
    try {
      const detail = await api.savePageVersion(pageId, {
        base_version_id: data.current.id,
        content,
        origin: 'manual',
      })
      setData(detail)
      setEditing(false)
      setInitialText(draftText)
      notify(t('page.saved'), 'success')
      return true
    } catch (caught) {
      setSaveError(errorMessage(caught))
      return false
    } finally {
      setSaving(false)
    }
  }, [data, draftText, notify, pageId, setData, t])

  useEffect(() => {
    if (!editing) return
    return registerPageDraft(pageId, {
      dirty: draftText !== initialText,
      save: saveDraft,
      discard: () => {
        setDraftText(initialText)
        setEditing(false)
        setSaveError(null)
      },
    })
  }, [draftText, editing, initialText, pageId, saveDraft])

  if (loading && !data) {
    return (
      <div className="view-scroll reader-scroll">
        <div className="reader-inner">
          <Skeleton lines={2} />
          <div className="skeleton skeleton-hero reader-skeleton" />
          <Skeleton lines={8} />
        </div>
      </div>
    )
  }

  if (error && !data) {
    return (
      <div className="view-scroll reader-scroll">
        <div className="reader-inner">
          <div className="reader-error-head">
            <MicroLabel>{t('page.eyebrow')}</MicroLabel>
            <h1>{t('page.unavailable')}</h1>
          </div>
          <ErrorBanner message={error} onRetry={reload} />
          <button type="button" className="button ghost" onClick={onClose}>
            <Icon name="arrow-left" size={12} /> {t('page.back')}
          </button>
        </div>
      </div>
    )
  }

  if (!data) return null

  if (editing) {
    return (
      <div className="view-scroll reader-scroll">
        <div className="reader-inner">
          <div className="reader-toolbar">
            <button
              type="button"
              className="back-link"
              onClick={() => {
                setDraftText(initialText)
                setEditing(false)
                setSaveError(null)
              }}
            >
              <Icon name="arrow-left" size={12} /> {t('page.discard')}
            </button>
            <span className="reader-toolbar-meta">
              {t('common.version')} {data.current?.version ?? data.page.version}
            </span>
          </div>
          <section className="page-editor">
            <MicroLabel>{t('page.editor')}</MicroLabel>
            <p className="page-editor-hint">{t('page.editorHint')}</p>
            <textarea
              className="page-json-editor"
              value={draftText}
              onChange={(event) => setDraftText(event.target.value)}
              spellCheck={false}
            />
            {saveError && <ErrorBanner message={saveError} />}
            <div className="page-editor-actions">
              <button
                type="button"
                className="button ghost"
                onClick={() => {
                  setDraftText(initialText)
                  setEditing(false)
                  setSaveError(null)
                }}
              >
                {t('page.discard')}
              </button>
              <button
                type="button"
                className="button primary"
                onClick={() => void saveDraft()}
                disabled={saving || draftText === initialText}
              >
                {saving ? t('page.saving') : t('common.saveChanges')}
              </button>
            </div>
          </section>
        </div>
      </div>
    )
  }

  const parsed = parseContent(data.current?.content_json)
  const content = parsed.content
  const sections = Array.isArray(content?.sections) ? content.sections : []
  const title = content?.title || data.page.title

  return (
    <div className="view-scroll reader-scroll">
      <div className="reader-inner">
        <div className="reader-toolbar">
          <button type="button" className="back-link" onClick={onClose}>
            <Icon name="arrow-left" size={12} /> {t('page.closeReader')}
          </button>
          <div className="reader-toolbar-right">
            <span className="reader-toolbar-meta">
              {t('common.version')} {data.current?.version ?? data.page.version}
            </span>
            <button type="button" className="button ghost small" onClick={startEditing}>
              <Icon name="edit" size={12} /> {t('page.edit')}
            </button>
            <button type="button" className="icon-button" onClick={onClose} aria-label={t('page.closeReader')}>
              <Icon name="x" size={14} />
            </button>
          </div>
        </div>

        <article className="reader-sheet">
          <header className="reader-head">
            <MicroLabel>{t('page.knowledgePage')}</MicroLabel>
            <h1>{title}</h1>
            {content?.subtitle && <p className="reader-subtitle">{content.subtitle}</p>}
            <div className="reader-meta-row">
              <span>
                <Icon name="page" size={11} /> {t('page.page')} {data.current?.id.slice(0, 8) ?? data.page.id.slice(0, 8)}
              </span>
              <span>
                <Icon name="database" size={11} /> {data.current?.model || t('cards.modelNa')}
              </span>
              <span>{data.current?.renderer || t('page.rendererNa')}</span>
              <span>{formatDate(data.current?.created_at ?? data.page.updated_at)}</span>
              <Tag>v{data.current?.version ?? data.page.version}</Tag>
            </div>
          </header>

          {parsed.malformed && (
            <ErrorBanner message={t('page.parseError')} />
          )}

          {sections.length === 0 && !parsed.malformed && (
            <EmptyState
              icon="page"
              title={t('page.noSections')}
              description={t('page.noSectionsBody')}
              compact
            />
          )}

          <div className="reader-sections">
            {sections.map((section: PageSection, index) => (
              <section className="reader-section" key={`${section.heading}-${index}`}>
                <div className="reader-section-head">
                  <span className="reader-section-index">
                    {String(index + 1).padStart(2, '0')}
                  </span>
                  <h2>{section.heading || t('page.untitledSection')}</h2>
                </div>
                <div className="reader-section-body">
                  <Markdown source={section.body} />
                </div>
                {Array.isArray(section.cards) && section.cards.length > 0 && (
                  <div className="reader-figures">
                    {section.cards.map((card) => (
                      <figure className="reader-figure" key={card.id}>
                        <button
                          type="button"
                          className="reader-figure-image"
                          onClick={() => openView('card', { id: card.id }, card.title)}
                          title={`${t('page.open')} ${card.title}`}
                        >
                          <ArtifactImage asset={card} />
                        </button>
                        <figcaption>
                          <div className="reader-figure-copy">
                            <strong>{card.title}</strong>
                            <span>{card.summary || t('page.cardArtifact')}</span>
                          </div>
                          <Tag tone="accent">{card.category || t('home.uncategorized')}</Tag>
                        </figcaption>
                      </figure>
                    ))}
                  </div>
                )}
              </section>
            ))}
          </div>

          <footer className="reader-foot">
            <div>
              <MicroLabel>{t('page.sourceCards')}</MicroLabel>
              <span>
                {t('page.assetsLinkedCount', { count: data.current?.source_asset_ids?.length ?? 0 })}
              </span>
            </div>
            <button type="button" className="button ghost small" onClick={onClose}>
              {t('page.closeReader')} <Icon name="x" size={11} />
            </button>
          </footer>
        </article>
      </div>
    </div>
  )
}
