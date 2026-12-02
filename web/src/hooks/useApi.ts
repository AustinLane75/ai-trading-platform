import { useCallback, useEffect, useRef, useState } from 'react'

export interface ApiState<T> {
  data: T | null
  error: Error | null
  loading: boolean
  reload: () => void
}

interface Result<T> {
  key: string | null
  data: T | null
  error: Error | null
}

/**
 * Load data from the API on mount, and again whenever a value in `deps` changes
 * or `reload()` is called. Old data stays visible while new data loads.
 * `deps` should be simple values (strings, numbers, booleans).
 */
export function useApi<T>(load: () => Promise<T>, deps: unknown[] = []): ApiState<T> {
  const [version, setVersion] = useState(0)
  const [result, setResult] = useState<Result<T>>({ key: null, data: null, error: null })
  const loadRef = useRef(load)
  const key = `${JSON.stringify(deps)}#${version}`

  useEffect(() => {
    loadRef.current = load
  })

  useEffect(() => {
    let active = true
    loadRef
      .current()
      .then((data) => active && setResult({ key, data, error: null }))
      .catch((error: Error) => active && setResult((prev) => ({ key, data: prev.data, error })))
    return () => {
      active = false
    }
  }, [key])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  return { data: result.data, error: result.error, loading: result.key !== key, reload }
}
