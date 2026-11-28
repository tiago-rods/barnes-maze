import { useState } from 'react'

import { errorMessage } from '@/api/client'
import { type SimilarityResult, runSimilarity } from '@/api/longitudinal'
import { downloadUrl } from '@/api/report'
import { JobProgress } from '@/components/JobProgress'
import { Button } from '@/components/ui/button'

/** Matriz DTW entre trajetórias (US-24), só quando o operador pede (RN05). */
export function SimilarityCard({ experimentId }: { experimentId: number | null }) {
  const [jobId, setJobId] = useState<number | null>(null)
  const [result, setResult] = useState<SimilarityResult | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function handleRun() {
    if (experimentId === null) return
    setError(null)
    setResult(null)
    try {
      const { job_id } = await runSimilarity({ experiment_id: experimentId, fase: 'acquisition' })
      setJobId(job_id)
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-zinc-600">
        Compara a forma das rotas dos trials de aquisição do experimento (DTW, referencial da
        sala). Calculado só quando você pede.
      </p>
      <div>
        <Button onClick={handleRun} disabled={experimentId === null}>
          Calcular similaridade
        </Button>
      </div>
      {experimentId === null && (
        <p className="text-sm text-zinc-500">Escolha um experimento.</p>
      )}
      {error && <p className="text-sm text-red-600">{error}</p>}
      <JobProgress
        jobId={jobId}
        onFinished={(value) => setResult(value as unknown as SimilarityResult)}
      />
      {result && (
        <div className="flex flex-col gap-2">
          <p className="text-sm text-zinc-700">{result.resumo}</p>
          <img
            src={downloadUrl(result.heatmap)}
            alt="Heatmap da matriz de similaridade"
            className="max-w-full rounded-md border border-zinc-200"
          />
          <div className="flex gap-3">
            <a href={downloadUrl(result.matriz)} className="text-sm text-blue-600 underline" download>
              matriz.csv
            </a>
            <a
              href={downloadUrl(result.manifesto)}
              className="text-sm text-blue-600 underline"
              download
            >
              manifesto.json
            </a>
          </div>
          {result.avisos.map((aviso) => (
            <p key={aviso} className="text-sm text-amber-700">
              {aviso}
            </p>
          ))}
          {result.excluidos.length > 0 && (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-zinc-200 text-zinc-500">
                  <th className="py-1 pr-3">Trial excluído</th>
                  <th className="py-1 pr-3">Motivo</th>
                </tr>
              </thead>
              <tbody>
                {result.excluidos.map((item) => (
                  <tr key={item.trial_id} className="border-b border-zinc-100">
                    <td className="py-1 pr-3">#{item.trial_id}</td>
                    <td className="py-1 pr-3">{item.motivo}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  )
}
