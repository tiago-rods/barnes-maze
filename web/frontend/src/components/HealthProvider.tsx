import { type ReactNode, useEffect, useState } from 'react'

import { errorMessage } from '@/api/client'
import { getHealth } from '@/api/health'
import { HealthContext, type HealthState } from '@/hooks/healthContext'

const POLL_MS = 10_000

/** Consulta `/api/health` ao abrir e a cada 10 s, para a faixa e os avisos de job. */
export function HealthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<HealthState>({ health: null, error: null })

  useEffect(() => {
    let cancelled = false
    let timer: number | null = null
    const poll = async () => {
      try {
        const health = await getHealth()
        if (!cancelled) setState({ health, error: null })
      } catch (err) {
        if (!cancelled) setState({ health: null, error: errorMessage(err) })
      }
      if (!cancelled) timer = window.setTimeout(poll, POLL_MS)
    }
    poll()
    return () => {
      cancelled = true
      if (timer !== null) window.clearTimeout(timer)
    }
  }, [])

  return <HealthContext.Provider value={state}>{children}</HealthContext.Provider>
}
