import { apiFetch } from './client'

export interface ComponentHealth {
  ok: boolean
  detail: string
}

export interface Health {
  ok: boolean
  database: ComponentHealth
  pending_migrations: string[]
  queue: ComponentHealth
  workers: number
  workers_health: ComponentHealth
}

export function getHealth() {
  return apiFetch<Health>('/api/health')
}
