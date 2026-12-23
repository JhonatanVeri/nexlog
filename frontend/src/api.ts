export const TIPOS = ['AUTH', 'TRANSACTION', 'SECURITY', 'ERROR', 'AUDIT', 'ACCESS'] as const
export const SEVERIDADES = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'] as const

export interface Log {
  _id: string
  type: string
  severity: string
  service: string
  correlation_id: string
  user_id: string
  timestamp: string
  expires_at: string
  detail: Record<string, unknown>
}

export interface Par {
  nombre: string
  total: number
}

export interface Stats {
  total: number
  por_tipo: Par[]
  por_severidad: Par[]
  errores_por_servicio: Par[]
  por_dia: { dia: string; total: number; errores: number }[]
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
  }
}

// La clave de lectura vive solo en la pestaña: nunca se compila dentro del panel.
const ALMACEN = 'nexlog.clave'
export const claveGuardada = () => sessionStorage.getItem(ALMACEN)
export const guardarClave = (clave: string) => sessionStorage.setItem(ALMACEN, clave)
export const olvidarClave = () => sessionStorage.removeItem(ALMACEN)

async function get<T>(ruta: string, clave = claveGuardada() ?? ''): Promise<T> {
  const res = await fetch(`/api/v1${ruta}`, { headers: { 'X-API-Key': clave } })
  if (!res.ok) {
    const cuerpo = await res.json().catch(() => null)
    throw new ApiError(res.status, typeof cuerpo?.detail === 'string' ? cuerpo.detail : `Error ${res.status}`)
  }
  return res.json() as Promise<T>
}

export const comprobarClave = (clave: string) => get('/logs?limit=1', clave)
export const obtenerStats = (days: number) => get<Stats>(`/stats?days=${days}`)
export const obtenerTraza = (id: string) =>
  get<{ total_eventos: number; flujo: Log[] }>(`/logs/traza/${encodeURIComponent(id)}`)
export const listarLogs = (filtros: Record<string, string>, skip: number, limit: number) => {
  const q = new URLSearchParams({ skip: String(skip), limit: String(limit) })
  for (const [campo, valor] of Object.entries(filtros)) if (valor) q.set(campo, valor)
  return get<{ total: number; data: Log[] }>(`/logs?${q}`)
}

// MongoDB devuelve las fechas en UTC pero sin sufijo de zona.
export const fecha = (iso: string) => new Date(/(Z|[+-]\d\d:\d\d)$/.test(iso) ? iso : `${iso}Z`)
export const formatoFecha = (iso: string) =>
  fecha(iso).toLocaleString('es-CO', { dateStyle: 'medium', timeStyle: 'medium' })
