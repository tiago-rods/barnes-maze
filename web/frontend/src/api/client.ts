export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export const BACKEND_DOWN_MESSAGE =
  'Backend fora do ar: rode scripts\\iniciar.ps1 (ou confira a janela do servidor).'

interface ValidationIssue {
  loc?: (string | number)[]
  msg?: string
}

/** Texto legível de um `detail` da FastAPI: string, ou a lista de erros do 422. */
export function formatDetail(detail: unknown, fallback: string): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const parts = (detail as ValidationIssue[]).map((issue) => {
      const field = (issue.loc ?? []).filter((part) => part !== 'body').join('.')
      return field ? `${field}: ${issue.msg ?? 'inválido'}` : (issue.msg ?? 'inválido')
    })
    if (parts.length) return parts.join('; ')
  }
  return fallback
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
      ...init,
    })
  } catch {
    // fetch só rejeita quando não há resposta nenhuma: servidor parado ou rede.
    throw new ApiError(0, BACKEND_DOWN_MESSAGE)
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, formatDetail(body?.detail, response.statusText))
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

/** Mensagem de qualquer erro capturado (ApiError, Error ou outro valor). */
export function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err)
}
