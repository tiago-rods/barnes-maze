import { apiFetch } from './client'

export interface LoadTrialRequest {
  path: string
  experiment_id: number
  maze_config_id: number
  phase: string
  day_number: number
  trial_number_in_day: number
  /** Obrigatória (US-05): 0 = plataforma não rotacionada, escolhido pelo operador. */
  rotation_deg: number
  start_s?: number | null
  end_s?: number | null
}

export function loadTrial(request: LoadTrialRequest) {
  return apiFetch<{ job_id: number }>('/api/trials', {
    method: 'POST',
    body: JSON.stringify(request),
  })
}

export interface TrialSummary {
  id: number
  maze_config_id: number
  content_hash: string | null
}

export function getTrial(trialId: number) {
  return apiFetch<TrialSummary>(`/api/trials/${trialId}`)
}

/** Corrige a rotação registrada; os eventos precisam ser reprocessados depois. */
export function setRotation(trialId: number, rotationDeg: number) {
  return apiFetch<void>(`/api/trials/${trialId}/rotation`, {
    method: 'POST',
    body: JSON.stringify({ rotation_deg: rotationDeg }),
  })
}

/** Reprocessa descoberta e entrada (e, em cadeia, as métricas do trial). */
export function reprocessEvents(trialId: number) {
  return apiFetch<{ job_id: number }>('/api/events/enter', {
    method: 'POST',
    body: JSON.stringify({ trial_id: trialId }),
  })
}
