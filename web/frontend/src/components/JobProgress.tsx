import { useEffect, useRef, useState } from 'react'

import { useHealth } from '@/hooks/healthContext'
import { useJobPolling } from '@/hooks/useJobPolling'

/** Depois disto, um job ainda na fila sem nenhum worker conectado é sinalizado. */
const STUCK_QUEUED_MS = 15_000

interface JobProgressProps {
  jobId: number | null
  /** Chamado uma vez, quando o job termina com sucesso — para o passo repassar IDs do resultado ao próximo passo. */
  onFinished?: (result: Record<string, unknown> | null) => void
}

export function JobProgress({ jobId, onFinished }: JobProgressProps) {
  const { job, error } = useJobPolling(jobId)
  const { health } = useHealth()
  // Marca "parado na fila" por timer (nunca Date.now() no render).
  const [stuckJob, setStuckJob] = useState<number | null>(null)
  useEffect(() => {
    if (job?.status !== 'queued') return
    const wait = Math.max(0, Date.parse(job.created_at) + STUCK_QUEUED_MS - Date.now())
    const timer = window.setTimeout(() => setStuckJob(job.id), wait)
    return () => window.clearTimeout(timer)
  }, [job])
  const notified = useRef<number | null>(null)
  const callback = useRef(onFinished)
  useEffect(() => {
    callback.current = onFinished
  }, [onFinished])

  // Uma vez por job: o callback costuma ser uma arrow inline (nova a cada render).
  useEffect(() => {
    if (job?.status === 'finished' && notified.current !== job.id) {
      notified.current = job.id
      callback.current?.(job.result)
    }
  }, [job])

  if (jobId === null) return null
  if (error) return <p className="text-sm text-red-600">Erro ao consultar o job: {error}</p>
  if (!job) return <p className="text-sm text-zinc-500">Consultando job #{jobId}…</p>

  if (job.status === 'failed') {
    return <p className="text-sm text-red-600">Falhou: {job.error_message}</p>
  }
  if (job.status === 'finished') {
    return <p className="text-sm text-green-700">Concluído.</p>
  }
  if (job.status === 'queued' && stuckJob === job.id && health && health.workers === 0) {
    return (
      <p className="text-sm text-amber-700">
        Na fila há mais de {STUCK_QUEUED_MS / 1000} s e nenhum worker está conectado: o job não vai
        andar sozinho. Rode scripts\iniciar.ps1 (ele abre a janela do worker).
      </p>
    )
  }
  const label = job.status === 'queued' ? 'Na fila' : 'Processando'
  return <p className="text-sm text-zinc-500">{label}…</p>
}
