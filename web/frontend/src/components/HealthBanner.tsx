import { useHealth } from '@/hooks/healthContext'

/** Faixa no topo quando o backend, o banco, a fila ou os workers estão fora. */
export function HealthBanner() {
  const { health, error } = useHealth()
  const problems: string[] = []
  if (error) {
    problems.push(error)
  } else if (health) {
    if (!health.database.ok) problems.push(`Banco: ${health.database.detail}`)
    if (!health.queue.ok) problems.push(health.queue.detail)
    else if (!health.workers_health.ok) problems.push(health.workers_health.detail)
  }
  if (problems.length === 0) return null
  return (
    <div
      role="alert"
      className="border-b border-red-300 bg-red-50 px-6 py-2 text-sm text-red-800"
    >
      {problems.map((problem) => (
        <p key={problem}>{problem}</p>
      ))}
    </div>
  )
}
