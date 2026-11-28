import { apiFetch } from './client'

/** Resultado do job de similaridade (US-24), em `job.result`. */
export interface SimilarityResult {
  resumo: string
  directory: string
  matriz: string
  manifesto: string
  heatmap: string
  trial_ids: number[]
  excluidos: { trial_id: number; motivo: string }[]
  avisos: string[]
}

/** Enfileira a matriz DTW (sob demanda); acompanhe o job retornado. */
export function runSimilarity(params: { experiment_id: number; fase?: string | null }) {
  return apiFetch<{ job_id: number }>('/api/longitudinal/similarity', {
    method: 'POST',
    body: JSON.stringify(params),
  })
}
