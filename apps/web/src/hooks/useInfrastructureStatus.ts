import { useCallback, useEffect, useState } from 'react'
import { api, errorMessage } from '../api'
import type { InfrastructureStatus } from '../types'

export interface InfrastructureState {
  data: InfrastructureStatus | null
  loading: boolean
  error: string | null
  reload: () => void
}

export function useInfrastructureStatus(
  pollMs: number | null = 4000,
): InfrastructureState {
  const [data, setData] = useState<InfrastructureStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [revision, setRevision] = useState(0)

  const reload = useCallback(() => setRevision((value) => value + 1), [])

  useEffect(() => {
    if (pollMs === null) {
      // The navigation indicator only polls while its section is visible.
      setLoading(false)
      return
    }

    const controller = new AbortController()
    let active = true
    let timer: number | undefined

    const load = async (initial: boolean) => {
      if (initial) setLoading(true)
      try {
        const payload = await api.infrastructureStatus(controller.signal)
        if (!active) return
        setData(payload)
        setError(null)
      } catch (caught: unknown) {
        if (!active) return
        if (caught instanceof DOMException && caught.name === 'AbortError') return
        setError(errorMessage(caught))
      } finally {
        if (active) {
          setLoading(false)
          timer = window.setTimeout(() => void load(false), pollMs)
        }
      }
    }

    void load(true)
    return () => {
      active = false
      controller.abort()
      if (timer !== undefined) window.clearTimeout(timer)
    }
  }, [pollMs, revision])

  return { data, loading, error, reload }
}
