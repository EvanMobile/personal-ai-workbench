import { ApiError, ApiOfflineError, errorMessage, request } from '../api'
import type { MessageKey } from '../i18n/messages'
import type {
  RagDatasetDetail,
  RagDatasetList,
  RagDatasetSummary,
  RagDossierDetail,
  RagDossierList,
  RagDossierSummary,
  RagEventPage,
  RagRunDetail,
  RagSourceUploadResponse,
  RagStartRunResponse,
} from './types'

export const RAG_LIMIT = 100

export const ragApi = {
  dossiers: (signal?: AbortSignal) =>
    request<RagDossierList>(`/rag/dossiers?limit=${RAG_LIMIT}&offset=0`, { signal }),

  createDossier: (title: string, description: string, signal?: AbortSignal) =>
    request<RagDossierSummary>('/rag/dossiers', {
      method: 'POST',
      body: { title, description },
      signal,
    }),

  dossier: (id: string, signal?: AbortSignal) =>
    request<RagDossierDetail>(`/rag/dossiers/${encodeURIComponent(id)}`, { signal }),

  startDossierRollup: (
    dossierId: string,
    idempotencyKey: string,
    signal?: AbortSignal,
  ) =>
    request<RagStartRunResponse>(
      `/rag/dossiers/${encodeURIComponent(dossierId)}/runs`,
      {
        method: 'POST',
        body: { kind: 'dossier_rollup', params: {} },
        headers: { 'Idempotency-Key': idempotencyKey },
        signal,
      },
    ),

  run: (runId: string, signal?: AbortSignal) =>
    request<RagRunDetail>(`/rag/runs/${encodeURIComponent(runId)}`, { signal }),

  runEvents: (runId: string, afterId = 0, signal?: AbortSignal) =>
    request<RagEventPage>(
      `/rag/runs/${encodeURIComponent(runId)}/events?after_id=${afterId}&limit=200`,
      { signal },
    ),

  datasets: (signal?: AbortSignal) =>
    request<RagDatasetList>('/rag/datasets?limit=100&offset=0', { signal }),

  createDataset: (name: string, description: string, signal?: AbortSignal) =>
    request<RagDatasetSummary>('/rag/datasets', {
      method: 'POST',
      body: { name, description },
      signal,
    }),

  dataset: (id: string, signal?: AbortSignal) =>
    request<RagDatasetDetail>(`/rag/datasets/${encodeURIComponent(id)}`, { signal }),

  uploadSource: (
    datasetId: string,
    file: File,
    onProgress?: (percent: number) => void,
    signal?: AbortSignal,
  ) =>
    new Promise<RagSourceUploadResponse>((resolve, reject) => {
      const xhr = new XMLHttpRequest()
      const form = new FormData()
      let abortHandler: (() => void) | null = null
      const cleanup = () => {
        if (signal && abortHandler) {
          signal.removeEventListener('abort', abortHandler)
          abortHandler = null
        }
      }
      form.append('file', file)
      xhr.open('POST', `/api/v1/rag/datasets/${encodeURIComponent(datasetId)}/sources`)
      xhr.responseType = 'text'
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && onProgress) {
          onProgress(Math.round((event.loaded / event.total) * 100))
        }
      }
      xhr.onerror = () => {
        cleanup()
        reject(new ApiOfflineError())
      }
      xhr.onabort = () => {
        cleanup()
        reject(new DOMException('Upload aborted', 'AbortError'))
      }
      xhr.onload = () => {
        cleanup()
        let body: unknown = null
        if (xhr.responseText) {
          try {
            body = JSON.parse(xhr.responseText)
          } catch {
            body = xhr.responseText
          }
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(body as RagSourceUploadResponse)
          return
        }
        const message =
          body && typeof body === 'object' && ('message' in body || 'detail' in body)
            ? String(
                (body as { message?: unknown; detail?: unknown }).message ??
                  (body as { detail?: unknown }).detail,
              )
            : `Upload failed (${xhr.status})`
        reject(new ApiError(message, xhr.status, body))
      }
      if (signal) {
        if (signal.aborted) {
          xhr.abort()
          return
        }
        abortHandler = () => xhr.abort()
        signal.addEventListener('abort', abortHandler, { once: true })
      }
      xhr.send(form)
    }),
}

const ERROR_KEYS: Record<string, MessageKey> = {
  RAG_DOSSIER_NOT_FOUND: 'rag.error.RAG_DOSSIER_NOT_FOUND',
  RAG_RUN_NOT_FOUND: 'rag.error.RAG_RUN_NOT_FOUND',
  RAG_DOSSIER_ARCHIVED: 'rag.error.RAG_DOSSIER_ARCHIVED',
  RAG_IDEMPOTENCY_CONFLICT: 'rag.error.RAG_IDEMPOTENCY_CONFLICT',
  RAG_RUN_INCOMPLETE: 'rag.error.RAG_RUN_INCOMPLETE',
  RAG_RUN_NOT_CANCELLABLE: 'rag.error.RAG_RUN_NOT_CANCELLABLE',
  RAG_UNSUPPORTED_RUN_KIND: 'rag.error.RAG_UNSUPPORTED_RUN_KIND',
  RAG_INVALID_RUN_PARAMS: 'rag.error.RAG_INVALID_RUN_PARAMS',
  RAG_IDEMPOTENCY_KEY_REQUIRED: 'rag.error.RAG_IDEMPOTENCY_KEY_REQUIRED',
  RAG_INVALID_IDEMPOTENCY_KEY: 'rag.error.RAG_INVALID_IDEMPOTENCY_KEY',
  RAG_VALIDATION_ERROR: 'rag.error.RAG_VALIDATION_ERROR',
  RAG_INTERNAL_ERROR: 'rag.error.RAG_INTERNAL_ERROR',
  RAG_EXECUTION_CONFLICT: 'rag.error.RAG_EXECUTION_CONFLICT',
  RAG_DATASET_NOT_FOUND: 'rag.error.RAG_DATASET_NOT_FOUND',
  RAG_DATASET_NOT_WRITABLE: 'rag.error.RAG_DATASET_NOT_WRITABLE',
  RAG_SOURCE_EMPTY: 'rag.error.RAG_SOURCE_EMPTY',
  RAG_SOURCE_TOO_LARGE: 'rag.error.RAG_SOURCE_TOO_LARGE',
  RAG_SOURCE_UNSUPPORTED_TYPE: 'rag.error.RAG_SOURCE_UNSUPPORTED_TYPE',
  RAG_SOURCE_CONTENT_INVALID: 'rag.error.RAG_SOURCE_CONTENT_INVALID',
  RAG_SOURCE_FILE_MISSING: 'rag.error.RAG_SOURCE_FILE_MISSING',
  RAG_SOURCE_HASH_MISMATCH: 'rag.error.RAG_SOURCE_HASH_MISMATCH',
  RAG_SOURCE_STORAGE_ERROR: 'rag.error.RAG_SOURCE_STORAGE_ERROR',
  RAG_SOURCE_FILENAME_REQUIRED: 'rag.error.RAG_SOURCE_FILENAME_REQUIRED',
}

function errorCode(error: ApiError): string | null {
  if (!error.detail || typeof error.detail !== 'object') return null
  const code = (error.detail as { code?: unknown }).code
  return typeof code === 'string' ? code : null
}

export function ragErrorMessage(
  error: unknown,
  t: (key: MessageKey) => string,
): string {
  if (error instanceof ApiError) {
    const code = errorCode(error)
    if (code) {
      const key = ERROR_KEYS[code]
      return key ? `${code} · ${t(key)}` : `${code} · ${error.message}`
    }
  }
  return errorMessage(error)
}
