import { apiFetch } from './client'

export interface Pendencia {
  trial_id: number
  motivo: string
}

export interface ExportResult {
  path: string
  count: number
  /** Todos os arquivos gravados, consolidado primeiro (probes: inclui o complementar). */
  files: string[]
  pendencias: Pendencia[]
  /** Ressalvas que não impedem a exportação (grupo vazio, probe sem análise). */
  avisos: string[]
}

export function exportTrials(params: { experiment_id: number; out_dir?: string }) {
  return apiFetch<ExportResult>('/api/report/trials', {
    method: 'POST',
    body: JSON.stringify(params),
  })
}

export function exportProbes(params: { experiment_id: number; out_dir?: string }) {
  return apiFetch<ExportResult>('/api/report/probes', {
    method: 'POST',
    body: JSON.stringify(params),
  })
}

/** Grupo do experimento (coluna `group`; o barnes_maze.py trata tudo que não é "WT" como mutante). */
export function setGroup(experimentId: number, group: string) {
  return apiFetch<void>('/api/report/set-group', {
    method: 'POST',
    body: JSON.stringify({ experiment_id: experimentId, group }),
  })
}

export interface ConcordanceSection {
  historia: string
  metrica: string
  criterio: string
  valor: number | null
  diferenca: number | null
  status: 'aprovado' | 'pendente' | 'bloqueado'
  motivo: string
}

export interface ConcordanceResult {
  status_geral: 'aprovado' | 'pendente' | 'bloqueado'
  status_label: string
  secoes: ConcordanceSection[]
  fps_variavel: {
    verificado: boolean
    motivo: string | null
    comparados: number
    trials: { trial_id: number; filename: string | null; historias: string[] }[]
    ressalva: string
  }
  versao_definicoes: string | null
  markdown: string
  json_path: string
  avisos: string[]
}

/** Gera o relatório de concordância (US-29) em data/reports/concordancia/ — nunca em docs/. */
export function runConcordance() {
  return apiFetch<ConcordanceResult>('/api/report/concordancia', { method: 'POST' })
}

/** Só arquivos de data/processed e data/reports podem ser baixados (o resto dá 403). */
export function downloadUrl(path: string) {
  return `/api/report/download?path=${encodeURIComponent(path)}`
}

export function fileName(path: string) {
  return path.split(/[\\/]/).pop() ?? path
}
