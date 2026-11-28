import { useState } from 'react'

import { errorMessage } from '@/api/client'
import { type ConcordanceResult, downloadUrl, runConcordance } from '@/api/report'
import { Button } from '@/components/ui/button'

const STATUS_STYLE: Record<string, string> = {
  aprovado: 'bg-green-100 text-green-800',
  pendente: 'bg-amber-100 text-amber-800',
  bloqueado: 'bg-zinc-200 text-zinc-700',
}

const STATUS_TEXT: Record<string, string> = {
  aprovado: 'aprovado',
  pendente: 'pendente (reprovado)',
  bloqueado: 'bloqueado (sem referência)',
}

function fmt(value: number | null) {
  return value === null ? '—' : value.toLocaleString('pt-BR', { maximumSignificantDigits: 4 })
}

/** Relatório de concordância humano-máquina (US-29): só lê as rodadas já gravadas. */
export function ConcordanceCard() {
  const [result, setResult] = useState<ConcordanceResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function handleRun() {
    setError(null)
    setBusy(true)
    try {
      setResult(await runConcordance())
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-zinc-600">
        Junta as comparações com a anotação manual já registradas (pose, eventos, sequência,
        distância, estratégia). Não compara nada novo; sem anotação, as seções saem bloqueadas.
      </p>
      <div>
        <Button onClick={handleRun} disabled={busy}>
          Gerar relatório de concordância
        </Button>
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      {result && (
        <div className="flex flex-col gap-2">
          <p className="text-sm">
            Status geral:{' '}
            <span className={`rounded px-2 py-0.5 font-medium ${STATUS_STYLE[result.status_geral]}`}>
              {result.status_label}
            </span>{' '}
            · definições <code>{result.versao_definicoes}</code> · G3 não fechado
          </p>
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-zinc-200 text-zinc-500">
                <th className="py-1 pr-3">História</th>
                <th className="py-1 pr-3">Critério</th>
                <th className="py-1 pr-3">Valor</th>
                <th className="py-1 pr-3">Status</th>
              </tr>
            </thead>
            <tbody>
              {result.secoes.map((s) => (
                <tr key={s.historia} className="border-b border-zinc-100 align-top">
                  <td className="py-1 pr-3 font-medium">{s.historia}</td>
                  <td className="py-1 pr-3">{s.criterio}</td>
                  <td className="py-1 pr-3">{fmt(s.valor)}</td>
                  <td className="py-1 pr-3">
                    <span className={`rounded px-2 py-0.5 ${STATUS_STYLE[s.status]}`}>
                      {STATUS_TEXT[s.status]}
                    </span>
                    <p className="mt-1 text-xs text-zinc-500">{s.motivo}</p>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="rounded-md border border-zinc-200 p-2 text-sm text-zinc-600">
            <p className="font-medium text-zinc-800">Trials com fps variável</p>
            {!result.fps_variavel.verificado ? (
              <p>Não verificado: {result.fps_variavel.motivo}</p>
            ) : result.fps_variavel.trials.length === 0 ? (
              <p>
                {result.fps_variavel.comparados === 0
                  ? 'Nenhum trial entrou em comparação.'
                  : `Nenhum dos ${result.fps_variavel.comparados} trial(s) comparado(s) tem fps variável.`}
              </p>
            ) : (
              <ul className="list-disc pl-5">
                {result.fps_variavel.trials.map((t) => (
                  <li key={t.trial_id}>
                    #{t.trial_id} {t.filename ?? ''} ({t.historias.join(', ')})
                  </li>
                ))}
              </ul>
            )}
            <p className="mt-1 text-xs">{result.fps_variavel.ressalva}</p>
          </div>
          {result.avisos.map((aviso) => (
            <p key={aviso} className="text-sm text-amber-700">
              {aviso}
            </p>
          ))}
          <a href={downloadUrl(result.markdown)} className="text-sm text-blue-600 underline" download>
            relatorio-concordancia.md
          </a>
        </div>
      )}
    </div>
  )
}
