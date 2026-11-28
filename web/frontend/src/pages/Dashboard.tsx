import { useEffect, useState } from 'react'

import { errorMessage } from '@/api/client'
import { type ExperimentSummary, listExperiments } from '@/api/experiments'
import { setGroup } from '@/api/report'
import { CatalogTable } from '@/components/CatalogTable'
import { ConcordanceCard } from '@/components/ConcordanceCard'
import { ExportCard } from '@/components/ExportCard'
import { JobHistoryTable } from '@/components/JobHistoryTable'
import { LearningCurveChart } from '@/components/LearningCurveChart'
import { SimilarityCard } from '@/components/SimilarityCard'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

export function Dashboard() {
  const [experiments, setExperiments] = useState<ExperimentSummary[]>([])
  const [experimentId, setExperimentId] = useState<number | null>(null)
  const [groupDraft, setGroupDraft] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [groupMessage, setGroupMessage] = useState<string | null>(null)

  useEffect(() => {
    listExperiments()
      .then(setExperiments)
      .catch((err) => setError(errorMessage(err)))
  }, [])

  const selected = experiments.find((exp) => exp.id === experimentId) ?? null

  function handleSelect(value: string) {
    const id = value ? Number(value) : null
    setExperimentId(id)
    setGroupDraft(experiments.find((exp) => exp.id === id)?.group_label ?? '')
    setGroupMessage(null)
  }

  async function handleSaveGroup() {
    if (experimentId === null) return
    setError(null)
    setGroupMessage(null)
    try {
      await setGroup(experimentId, groupDraft.trim())
      setExperiments(await listExperiments())
      setGroupMessage(`Grupo salvo: ${groupDraft.trim()}.`)
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  return (
    <div className="mx-auto max-w-4xl p-6">
      <h1 className="mb-4 text-xl font-semibold">Dashboard</h1>

      <Card className="mb-4">
        <CardHeader>
          <CardTitle>Experimento</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <div className="flex flex-col gap-1">
            <Label htmlFor="dashboard-experiment">Experimento</Label>
            <select
              id="dashboard-experiment"
              className="h-9 w-64 rounded-md border border-zinc-200 bg-white px-3 text-sm"
              value={experimentId ?? ''}
              onChange={(e) => handleSelect(e.target.value)}
            >
              <option value="">Todos</option>
              {experiments.map((exp) => (
                <option key={exp.id} value={exp.id}>
                  #{exp.id} — {exp.name}
                  {exp.group_label ? ` (${exp.group_label})` : ' (sem grupo)'}
                </option>
              ))}
            </select>
          </div>
          {selected && (
            <div className="flex flex-col gap-1">
              <Label htmlFor="dashboard-group">Grupo (WT ou mutante)</Label>
              <div className="flex gap-2">
                <Input
                  id="dashboard-group"
                  className="w-64"
                  placeholder="WT"
                  value={groupDraft}
                  onChange={(e) => setGroupDraft(e.target.value)}
                />
                <Button variant="outline" onClick={handleSaveGroup} disabled={!groupDraft.trim()}>
                  Salvar grupo
                </Button>
              </div>
              <p className="text-xs text-zinc-500">
                Animal: {selected.animal_name ?? 'não cadastrado'} · grupo atual:{' '}
                {selected.group_label ?? 'vazio (o barnes_maze.py trata como mutante)'}
              </p>
              {groupMessage && <p className="text-sm text-green-700">{groupMessage}</p>}
            </div>
          )}
          {error && <p className="text-sm text-red-600">{error}</p>}
        </CardContent>
      </Card>

      <Card className="mb-4">
        <CardHeader>
          <CardTitle>Catálogo de trials</CardTitle>
        </CardHeader>
        <CardContent>
          <CatalogTable experimentId={experimentId ?? undefined} />
        </CardContent>
      </Card>

      <Card className="mb-4">
        <CardHeader>
          <CardTitle>Curvas de aprendizado</CardTitle>
        </CardHeader>
        <CardContent>
          <LearningCurveChart experimentId={experimentId ?? undefined} />
        </CardContent>
      </Card>

      <Card className="mb-4">
        <CardHeader>
          <CardTitle>Exportar (US-25/26)</CardTitle>
        </CardHeader>
        <CardContent>
          <ExportCard experimentId={experimentId} groupLabel={selected?.group_label ?? null} />
        </CardContent>
      </Card>

      <Card className="mb-4">
        <CardHeader>
          <CardTitle>Similaridade de trajetórias (US-24)</CardTitle>
        </CardHeader>
        <CardContent>
          <SimilarityCard experimentId={experimentId} />
        </CardContent>
      </Card>

      <Card className="mb-4">
        <CardHeader>
          <CardTitle>Concordância com a anotação manual (US-29)</CardTitle>
        </CardHeader>
        <CardContent>
          <ConcordanceCard />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Jobs recentes</CardTitle>
        </CardHeader>
        <CardContent>
          <JobHistoryTable />
        </CardContent>
      </Card>
    </div>
  )
}
