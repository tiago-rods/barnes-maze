import { createContext, useContext } from 'react'

import type { Health } from '@/api/health'

export interface HealthState {
  /** Último `/api/health`; `null` antes da primeira resposta ou com o backend fora. */
  health: Health | null
  /** Erro ao consultar o backend (ex.: "Backend fora do ar..."). */
  error: string | null
}

export const HealthContext = createContext<HealthState>({ health: null, error: null })

/** Saúde do backend (banco, fila, workers), atualizada pelo `HealthProvider`. */
export function useHealth(): HealthState {
  return useContext(HealthContext)
}
