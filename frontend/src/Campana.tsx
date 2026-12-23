import { useEffect, useRef, useState } from 'react'
import { formatoFecha, obtenerAlertas, type Alerta } from './api'
import { useDatos } from './useDatos'
import { Icono } from './ui'

const llave = (a: Alerta) => `${a.regla}:${a.sujeto}`
const describir = (a: Alerta) =>
  `${a.total} ${a.regla === 'seguridad_usuario' ? 'eventos de seguridad' : 'errores'}`

/** Alertas de las últimas 24 horas, visibles desde cualquier pantalla. */
export default function Campana({ cada = 30_000 }: { cada?: number }) {
  const { datos } = useDatos(() => obtenerAlertas(1440), 'campana', cada)
  const [abierta, setAbierta] = useState(false)
  const [nuevas, setNuevas] = useState<Alerta[]>([])
  const conocidas = useRef<Set<string>>(undefined)
  const alertas = datos?.alertas ?? []

  // Solo se anuncia lo que aparece después de la primera carga.
  useEffect(() => {
    if (!datos) return
    if (conocidas.current) setNuevas(datos.alertas.filter((a) => !conocidas.current!.has(llave(a))))
    conocidas.current = new Set(datos.alertas.map(llave))
  }, [datos])

  useEffect(() => {
    if (nuevas.length === 0) return
    const reloj = setTimeout(() => setNuevas([]), 8000)
    return () => clearTimeout(reloj)
  }, [nuevas])

  return (
    <div className="campana" onKeyDown={(e) => e.key === 'Escape' && setAbierta(false)}>
      <button aria-label={`Notificaciones: ${alertas.length} alertas`} aria-expanded={abierta}
        onClick={() => setAbierta(!abierta)}>
        <Icono nombre="campana" />
        {alertas.length > 0 && <em>{alertas.length}</em>}
      </button>
      {abierta && (
        <div className="tarjeta panel">
          <h2>Últimas 24 horas</h2>
          {alertas.length === 0 && <p className="vacio">Sin alertas.</p>}
          <ul>
            {alertas.map((a) => (
              <li key={llave(a)}>
                <a href={`#/logs?${a.regla === 'seguridad_usuario' ? 'type=SECURITY&user_id' : 'severity=ERROR&service'}=${encodeURIComponent(a.sujeto)}`}
                  onClick={() => setAbierta(false)}>
                  <strong>{a.sujeto}</strong>
                  <small>{describir(a)} · {formatoFecha(a.ultimo)}</small>
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="avisos" role="status">
        {nuevas.map((a) => (
          <div key={llave(a)} className="tarjeta aviso">
            <strong>Alerta nueva: {a.sujeto}</strong>
            <small>{describir(a)}</small>
          </div>
        ))}
      </div>
    </div>
  )
}
