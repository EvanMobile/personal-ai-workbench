import { useRef, useState, type ChangeEvent } from 'react'
import { useI18n } from '../../i18n'
import type { OpenView } from '../../types'
import { useAsyncData } from '../../hooks/useAsyncData'
import { ragApi, ragErrorMessage } from '../../rag/api'
import type { RagDatasetDetail } from '../../rag/types'
import { Icon } from '../../components/Icon'
import { useToast } from '../../components/Toast'
import { ErrorBanner, MicroLabel, Skeleton, Tag, ViewHeader } from '../../components/ui'
import { formatDateTime, relativeTime } from '../../utils'
import { ragStatusKey } from '../../rag/status'

function formatBytes(value: number): string {
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / (1024 * 1024)).toFixed(1)} MB`
}

function statusTone(status: string): 'success' | 'danger' | 'muted' | 'accent' {
  if (status === 'stored' || status === 'succeeded') return 'success'
  if (status === 'rejected' || status === 'failed') return 'danger'
  if (status === 'uploaded' || status === 'running') return 'accent'
  return 'muted'
}

export function RagDatasetView({
  datasetId,
  openView,
}: {
  datasetId: string
  openView: OpenView
}) {
  const { t } = useI18n()
  const { notify } = useToast()
  const { data, loading, error, reload } = useAsyncData<RagDatasetDetail>(
    (signal) => ragApi.dataset(datasetId, signal),
    [datasetId],
    (caught) => ragErrorMessage(caught, t),
  )
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const canWrite = data ? ['draft', 'ingesting'].includes(data.dataset.status) : false

  const choose = (event: ChangeEvent<HTMLInputElement>) => {
    setFile(event.target.files?.[0] ?? null)
    setUploadError(null)
  }

  const upload = async () => {
    if (!data || !file || uploading || !canWrite) return
    setUploading(true)
    setProgress(0)
    setUploadError(null)
    try {
      const result = await ragApi.uploadSource(data.dataset.id, file, setProgress)
      notify(
        t(result.duplicate ? 'rag.dataset.duplicate' : 'rag.dataset.uploaded', {
          name: result.source.original_filename,
        }),
        result.duplicate ? 'info' : 'success',
      )
      setFile(null)
      setProgress(100)
      if (fileInputRef.current) fileInputRef.current.value = ''
      reload()
    } catch (caught) {
      setProgress(0)
      setUploadError(ragErrorMessage(caught, t))
    } finally {
      setUploading(false)
    }
  }

  if (loading && !data) {
    return <div className="view-scroll"><div className="view-inner"><Skeleton lines={4} /></div></div>
  }
  if (error && !data) {
    return (
      <div className="view-scroll">
        <div className="view-inner">
          <ViewHeader
            eyebrow={t('rag.datasets.eyebrow')}
            title={t('rag.dataset.unavailable')}
            back={{ label: t('rag.datasets.back'), onClick: () => openView('rag-datasets') }}
          />
          <ErrorBanner message={error} onRetry={reload} />
        </div>
      </div>
    )
  }
  if (!data) return null

  return (
    <div className="view-scroll">
      <div className="view-inner">
        <ViewHeader
          eyebrow={t('rag.datasets.eyebrow')}
          title={data.dataset.name}
          description={data.dataset.description || undefined}
          back={{ label: t('rag.datasets.back'), onClick: () => openView('rag-datasets') }}
          actions={
            <button type="button" className="button ghost" onClick={reload}>
              <Icon name="refresh" size={13} /> {t('common.refresh')}
            </button>
          }
        />

        <div className="rag-summary-grid">
          <div className="rag-summary-card">
            <MicroLabel>{t('rag.dataset.sources')}</MicroLabel>
            <strong>{data.sources.length}</strong>
            <span>{t('rag.dataset.sourcesHint')}</span>
          </div>
          <div className="rag-summary-card">
            <MicroLabel>{t('rag.dataset.status')}</MicroLabel>
            <strong>{t(ragStatusKey(data.dataset.status))}</strong>
            <span>{canWrite ? t('rag.dataset.writable') : t('rag.dataset.readonly')}</span>
          </div>
        </div>

        <section className="rag-section">
          <div className="section-head">
            <MicroLabel>{t('rag.dataset.upload')}</MicroLabel>
          </div>
          <div className="rag-upload-panel">
            <p>{t('rag.dataset.uploadHint')}</p>
            <div className="rag-upload-row">
              <label className="button ghost rag-file-picker">
                <Icon name="plus" size={13} />
                {t('rag.dataset.chooseFile')}
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.txt,application/pdf,text/plain"
                  onChange={choose}
                  disabled={uploading || !canWrite}
                />
              </label>
              <span className="rag-file-name">{file?.name ?? t('rag.dataset.noFile')}</span>
              <button
                type="button"
                className="button primary"
                onClick={() => void upload()}
                disabled={!file || uploading || !canWrite}
              >
                <Icon name={uploading ? 'refresh' : 'arrow-up-right'} size={13} />
                {uploading ? t('rag.dataset.uploading') : t('rag.dataset.uploadButton')}
              </button>
            </div>
            {uploading && (
              <div className="rag-progress" aria-label={t('rag.dataset.progress', { percent: progress })}>
                <div className="rag-progress-bar" style={{ width: `${progress}%` }} />
                <span>{progress}%</span>
              </div>
            )}
            {uploadError && <ErrorBanner message={uploadError} />}
          </div>
        </section>

        <section className="rag-section">
          <div className="section-head">
            <MicroLabel>{t('rag.dataset.sourceList')}</MicroLabel>
          </div>
          {data.sources.length === 0 ? (
            <p className="rag-empty-note">{t('rag.dataset.sourcesEmpty')}</p>
          ) : (
            <div className="rag-table-wrap">
              <table className="rag-table">
                <thead>
                  <tr>
                    <th>{t('rag.dataset.file')}</th>
                    <th>{t('rag.dataset.type')}</th>
                    <th>{t('rag.dataset.size')}</th>
                    <th>{t('rag.dataset.sha256')}</th>
                    <th>{t('rag.dataset.uploadStatus')}</th>
                    <th>{t('rag.dataset.parseStatus')}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.sources.map((source) => (
                    <tr key={source.id}>
                      <td>
                        <strong>{source.original_filename}</strong>
                        <span className="rag-muted" title={source.created_at}>
                          {relativeTime(source.created_at)}
                        </span>
                      </td>
                      <td>{source.media_type}</td>
                      <td>{formatBytes(source.size_bytes)}</td>
                      <td><code className="rag-sha">{source.sha256}</code></td>
                      <td><Tag tone={statusTone(source.upload_status)}>{t(ragStatusKey(source.upload_status))}</Tag></td>
                      <td><Tag tone={statusTone(source.parse_status)}>{t(ragStatusKey(source.parse_status))}</Tag></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="page-footnote">{t('rag.dataset.createdAt', { value: formatDateTime(data.dataset.created_at) })}</p>
        </section>
      </div>
    </div>
  )
}
