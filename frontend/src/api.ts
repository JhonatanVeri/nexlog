export const TIPOS = ['AUTH', 'TRANSACTION', 'SECURITY', 'ERROR', 'AUDIT', 'ACCESS'] as const
export const SEVERIDADES = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'] as const

export interface Log {
  id: string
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

export interface Alerta {
  regla: 'seguridad_usuario' | 'errores_servicio'
  sujeto: string
  total: number
  umbral: number
  ultimo: string
}

export interface Cadena {
  tipo: string
  integra: boolean
  revisados: number
  sin_sello: number
  problema: string | null
}

export interface Sistema {
  version: string | null
  activo_desde: string
  webhook: boolean
  base: { latencia_ms: number; eventos: number; bytes: number }
  servicios: { nombre: string; ultimo: string; eventos_24h: number; errores_24h: number }[]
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
export const SESION_CADUCADA = 'nexlog:sesion-caducada'
export const claveGuardada = () => sessionStorage.getItem(ALMACEN)
export const guardarClave = (clave: string) => sessionStorage.setItem(ALMACEN, clave)
export const olvidarClave = () => sessionStorage.removeItem(ALMACEN)

async function pedir(ruta: string, clave = claveGuardada() ?? '') {
  const res = await fetch(`/api/v1${ruta}`, { headers: { 'X-API-Key': clave } })
  // La clave guardada dejó de valer: se vuelve a la pantalla de acceso
  if (res.status === 401 && clave === claveGuardada()) {
    olvidarClave()
    window.dispatchEvent(new Event(SESION_CADUCADA))
  }
  if (!res.ok) {
    const cuerpo = await res.json().catch(() => null)
    throw new ApiError(res.status, typeof cuerpo?.detail === 'string' ? cuerpo.detail : `Error ${res.status}`)
  }
  return res
}

const get = <T>(ruta: string, clave?: string) => pedir(ruta, clave).then((res) => res.json() as Promise<T>)

const consultar = (filtros: Record<string, string>, extra: Record<string, string> = {}) => {
  const q = new URLSearchParams(extra)
  for (const [campo, valor] of Object.entries(filtros)) if (valor) q.set(campo, valor)
  return q
}

/** CSV con los eventos que cumplen los filtros; `total` puede superar lo exportado. */
export async function exportarLogs(filtros: Record<string, string>) {
  const res = await pedir(`/logs/exportar?${consultar(filtros)}`)
  return { archivo: await res.blob(), total: Number(res.headers.get('X-Total')) }
}

export const obtenerSistema = () => get<Sistema>('/sistema')

export const comprobarClave = (clave: string) => get('/logs?limit=1', clave)
export const obtenerStats = (days: number) => get<Stats>(`/stats?days=${days}`)
export const obtenerAlertas = (minutes: number) => get<{ alertas: Alerta[] }>(`/alertas?minutes=${minutes}`)
export const verificarAuditoria = () => get<{ integra: boolean; cadenas: Cadena[] }>('/auditoria/verificar')
export const obtenerTraza = (id: string) =>
  get<{ total_eventos: number; flujo: Log[] }>(`/logs/traza/${encodeURIComponent(id)}`)
export const listarLogs = (filtros: Record<string, string>, skip: number, limit: number, cursor?: string) => {
  // Con cursor la API no tiene que recorrer las páginas anteriores
  const q = consultar(filtros, cursor ? { cursor, limit: String(limit) } : { skip: String(skip), limit: String(limit) })
  return get<{ total: number; siguiente?: string | null; data: Log[] }>(`/logs?${q}`)
}

/** Convierte un día elegido en la zona local al instante UTC de su inicio o su fin. */
export const limiteDelDia = (dia: string, fin = false) =>
  dia ? new Date(`${dia}T${fin ? '23:59:59.999' : '00:00:00'}`).toISOString() : ''

// MongoDB devuelve las fechas en UTC pero sin sufijo de zona.
export const fecha = (iso: string) => new Date(/(Z|[+-]\d\d:\d\d)$/.test(iso) ? iso : `${iso}Z`)
export const formatoFecha = (iso: string) =>
  fecha(iso).toLocaleString('es-CO', { dateStyle: 'medium', timeStyle: 'medium' })
