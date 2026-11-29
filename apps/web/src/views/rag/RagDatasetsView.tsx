import { useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { useI18n } from '../../i18n'
import type { OpenView } from '../../types'
import { useAsyncData } from '../../hooks/useAsyncData'
import { ragApi, ragErrorMessage } from '../../rag/api'
import type { RagDatasetList } from '../../rag/types'
import { Icon } from '../../components/Icon'
import { useToast } from '../../components/Toast'
import { EmptyState, ErrorBanner, MicroLabel, Skeleton, ViewHeader } from '../../components/ui'
import { relativeTime } from '../../utils'
import { ragStatusKey } from '../../rag/status'

function formatBytes(value: number): string {
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / (1024 * 1024)).toFixed(1)} MB`
}

function datasetNameFromFile(filename: string): string {
  return filename.replace(/\.[^.]+$/, '').trim()
}

export function RagDatasetsView({ openView }: { openView: OpenView }) {
  const { t } = useI18n()
  const { notify } = useToast()
  const fileInputRef = useRef<HTMLInputElement>(null)
  const { data, loading, error, reload } = useAsyncData<RagDatasetList>(
    (signal) => ragApi.datasets(signal),
    [],
    (caught) => ragErrorMessage(caught, t),
  )
  const [file, setFile] = useState<File | null>(null)
  const [name, setName] = useState('')
  const [pendingDatasetId, setPendingDatasetId] = useState<string | null>(null)
  const [importing, setImporting] = useState(false)
  const [progress, setProgress] = useState(0)
  const [importError, setImportError] = useState<string | null>(null)
  const [partialNotice, setPartialNotice] = useState(false)
  const datasets = data?.items ?? []
  const fileName = file?.name ?? ''
  const fileFormat = file ? (fileName.split('.').pop() ?? '').toUpperCase() : ''

  const chooseFile = (event: ChangeEvent<HTMLInputElement>) => {
    const chosen = event.target.files?.[0] ?? null
    if (!chosen) {
      setFile(null)
      setName('')
      setImportError(null)
      return
    }
    const suffix = chosen.name.split('.').pop()?.toLowerCase()
    if (suffix !== 'pdf' && suffix !== 'txt') {
      setFile(null)
      setName('')
      setImportError(t('rag.datasets.unsupportedFile'))
      if (fileInputRef.current) fileInputRef.current.value = ''
      return
    }
    setFile(chosen)
    setName(datasetNameFromFile(chosen.name))
    setImportError(null)
    setPartialNotice(false)
    setPendingDatasetId(null)
  }

  const importFile = async (event: FormEvent) => {
    event.preventDefault()
    if (!file || importing || !name.trim()) return
    const isRetry = Boolean(pendingDatasetId)
    setImporting(true)
    setProgress(0)
    setImportError(null)
    setPartialNotice(false)
    let datasetId = pendingDatasetId
    try {
      if (!datasetId) {
        const created = await ragApi.createDataset(name.trim(), '')
        datasetId = created.id
        setPendingDatasetId(created.id)
      }
      const result = await ragApi.uploadSource(datasetId, file, setProgress)
      setProgress(100)
      setFile(null)
      setName('')
      setPendingDatasetId(null)
      setPartialNotice(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
      notify(
        t(result.duplicate ? 'rag.dataset.duplicate' : 'rag.dataset.uploaded', {
          name: result.source.original_filename,
        }),
        result.duplicate ? 'info' : 'success',
      )
      reload()
      openView('rag-dataset', { id: datasetId }, name.trim())
    } catch (caught) {
      setProgress(0)
      setImportError(ragErrorMessage(caught, t))
      setPartialNotice(isRetry || Boolean(datasetId))
    } finally {
      setImporting(false)
    }
  }

  return (
    <div className="view-scroll">
      <div className="view-inner">
        <ViewHeader
          eyebrow={t('rag.datasets.eyebrow')}
          title={t('rag.datasets.title')}
          description={t('rag.datasets.importDescription')}
          actions={
            <button type="button" className="button ghost" onClick={reload}>
              <Icon name="refresh" size={13} /> {t('common.refresh')}
            </button>
          }
        />

        {error && <ErrorBanner message={error} onRetry={reload} />}

        <form className="rag-import-panel" onSubmit={importFile}>
          <div className="rag-import-head">
            <div>
              <MicroLabel>{t('rag.datasets.importTitle')}</MicroLabel>
              <p>{t('rag.datasets.importHint')}</p>
            </div>
            <span className={`tag tag-${file ? 'success' : 'muted'}`}>
              {file ? t('rag.datasets.fileReady') : t('rag.datasets.noFile')}
            </span>
          </div>

          <label className="rag-import-dropzone">
            <Icon name="upload" size={24} />
            <strong>{t('rag.datasets.chooseFile')}</strong>
            <span>{t('rag.datasets.fileTypes')}</span>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.txt,application/pdf,text/plain"
              onChange={chooseFile}
              disabled={importing || Boolean(pendingDatasetId)}
            />
          </label>

          {file && (
            <div className="rag-import-file">
              <div className="rag-import-file-icon"><Icon name="file" size={18} /></div>
              <div className="rag-import-file-meta">
                <strong>{fileName}</strong>
                <span>{fileFormat} · {formatBytes(file.size)}</span>
              </div>
            </div>
          )}

          <div className="field rag-import-name">
            <label className="field-label" htmlFor="rag-dataset-name">
              {t('rag.datasets.name')}
            </label>
            <input
              id="rag-dataset-name"
              className="input"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder={t('rag.datasets.namePlaceholder')}
              disabled={importing || Boolean(pendingDatasetId)}
            />
            <span className="rag-field-hint">{t('rag.datasets.autoNameHint')}</span>
          </div>

          {partialNotice && (
            <p className="rag-import-partial">{t('rag.datasets.partialCreated')}</p>
          )}
          {importError && <ErrorBanner message={importError} />}

          {importing && (
            <div className="rag-progress" aria-label={t('rag.dataset.progress', { percent: progress })}>
              <div className="rag-progress-bar" style={{ width: `${progress}%` }} />
              <span>{progress}%</span>
            </div>
          )}

          <div className="rag-import-actions">
            <span className="rag-field-hint">
              {file ? t('rag.datasets.readyToImport') : t('rag.datasets.selectFirst')}
            </span>
            <button
              type="submit"
              className="button primary"
              disabled={!file || importing || !name.trim()}
            >
              <Icon name={importing ? 'refresh' : 'upload'} size={13} />
              {importing
                ? t('rag.datasets.importing')
                : pendingDatasetId
                  ? t('rag.datasets.retryUpload')
                  : t('rag.datasets.importButton')}
            </button>
          </div>
        </form>

        {loading && !data && (
          <div className="rag-dossier-grid">
            {Array.from({ length: 3 }, (_, index) => (
              <div key={index} className="rag-dossier-card"><Skeleton lines={3} /></div>
            ))}
          </div>
        )}

        {!loading && datasets.length === 0 && !error && (
          <EmptyState
            icon="database"
            title={t('rag.datasets.empty')}
            description={t('rag.datasets.emptyBody')}
          />
        )}

        {datasets.length > 0 && (
          <>
            <div className="rag-list-meta">
              <MicroLabel>{t('rag.datasets.total', { count: data?.total ?? datasets.length })}</MicroLabel>
            </div>
            <div className="rag-dossier-grid">
              {datasets.map((dataset) => (
                <button
                  key={dataset.id}
                  type="button"
                  className="rag-dossier-card"
                  onClick={() => openView('rag-dataset', { id: dataset.id }, dataset.name)}
                >
                  <div className="rag-dossier-card-top">
                    <span className="rag-dossier-glyph"><Icon name="database" size={18} /></span>
                    <span className={`tag tag-${dataset.status === 'failed' ? 'danger' : dataset.status === 'draft' ? 'muted' : 'success'}`}>
                      {t(ragStatusKey(dataset.status))}
                    </span>
                  </div>
                  <h3>{dataset.name}</h3>
                  {dataset.description && <p>{dataset.description}</p>}
                  <div className="rag-dossier-card-foot">
                    <span title={dataset.updated_at}>{relativeTime(dataset.updated_at)}</span>
                    <span className="rag-open-link">{t('rag.datasets.open')} <Icon name="arrow-up-right" size={11} /></span>
                  </div>
                </button>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
