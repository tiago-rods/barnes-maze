import { useState } from 'react'

import { errorMessage } from '@/api/client'
import { type ExportResult, downloadUrl, exportProbes, exportTrials, fileName } from '@/api/report'
import { Button } from '@/components/ui/button'

interface ExportCardProps {
  experimentId: number | null
  /** Grupo atual do experimento; vazio vira mutante no barnes_maze.py. */
  groupLabel: string | null
}

function ExportSummary({ title, result }: { title: string; result: ExportResult }) {
  return (
    <div className="flex flex-col gap-1 rounded-md border border-zinc-200 p-3">
      <p className="text-sm font-medium text-zinc-800">
        {title}: {result.count} linha(s), {result.pendencias.length} pendência(s)
      </p>
      <ul className="flex flex-wrap gap-x-3 gap-y-1">
        {result.files.map((path) => (
          <li key={path}>
            <a href={downloadUrl(path)} className="text-sm text-blue-600 underline" download>
              {fileName(path)}
            </a>
          </li>
        ))}
      </ul>
      {result.avisos.map((aviso) => (
        <p key={aviso} className="text-sm text-amber-700">
          {aviso}
        </p>
      ))}
      {result.pendencias.length > 0 && (
        <ul className="list-disc pl-5 text-sm text-red-700">
          {result.pendencias.map((p) => (
            <li key={p.trial_id}>
              Trial #{p.trial_id}: {p.motivo}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** trials.csv, probes.csv e probes_complementar.csv (US-25/26), pelo mesmo serviço da CLI. */
export function ExportCard({ experimentId, groupLabel }: ExportCardProps) {
  const [trials, setTrials] = useState<ExportResult | null>(null)
  const [probes, setProbes] = useState<ExportResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function run(kind: 'trials' | 'probes') {
    if (experimentId === null) return
    setError(null)
    setBusy(true)
    try {
      if (kind === 'trials') setTrials(await exportTrials({ experiment_id: experimentId }))
      else setProbes(await exportProbes({ experiment_id: experimentId }))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-3">
      {experimentId !== null && !groupLabel && (
        <p className="rounded-md border border-amber-300 bg-amber-50 p-2 text-sm text-amber-900">
          Este experimento não tem grupo: a coluna <code>group</code> sairá vazia, e o
          barnes_maze.py trata grupo vazio como <strong>mutante</strong>. Defina o grupo acima
          antes de exportar.
        </p>
      )}
      <div className="flex gap-2">
        <Button onClick={() => run('trials')} disabled={experimentId === null || busy}>
          Exportar trials.csv
        </Button>
        <Button onClick={() => run('probes')} disabled={experimentId === null || busy}>
          Exportar probes.csv
        </Button>
      </div>
      {experimentId === null && (
        <p className="text-sm text-zinc-500">Escolha um experimento para exportar.</p>
      )}
      {error && <p className="text-sm text-red-600">{error}</p>}
      {trials && <ExportSummary title="trials.csv" result={trials} />}
      {probes && <ExportSummary title="probes.csv + probes_complementar.csv" result={probes} />}
    </div>
  )
}
