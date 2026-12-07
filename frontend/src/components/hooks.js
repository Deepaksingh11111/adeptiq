import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'

/** GET `path` (null to skip); re-fetches when the path changes. */
export function useFetch(path) {
  const [state, set] = useState({ data: null, error: null, loading: !!path })
  const load = useCallback(async () => {
    if (!path) return
    set((s) => ({ ...s, loading: true }))
    try { set({ data: await api.get(path), error: null, loading: false }) } catch (error) { set({ data: null, error, loading: false }) }
  }, [path])
  useEffect(() => { load() }, [load])
  return { ...state, reload: load }
}

export function useDebounced(value, ms = 300) {
  const [v, setV] = useState(value)
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t) }, [value, ms])
  return v
}
