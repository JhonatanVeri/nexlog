import { fecha, formatoFecha, obtenerSistema } from '../api'
import { useDatos } from '../useDatos'
import { Encabezado } from '../ui'

export function hace(iso: string) {
  const minutos = Math.max(0, Math.round((Date.now() - fecha(iso).getTime()) / 60_000))
  if (minutos < 1) return 'hace un momento'
  if (minutos < 60) return `hace ${minutos} min`
  if (minutos < 1440) return `hace ${Math.floor(minutos / 60)} h`
  return `hace ${Math.floor(minutos / 1440)} d`
}

const megas = (bytes: number) => `${(bytes / 1024 ** 2).toLocaleString('es-CO', { maximumFractionDigits: 1 })} MB`

export default function Sistema() {
  const { datos, error } = useDatos(obtenerSistema, 'sistema', 30_000)

  return (
    <>
      <Encabezado titulo="Sistema" texto="Salud de la plataforma y última señal de cada microservicio." />
      {error && <p className="error" role="alert">No se pudo consultar el estado: {error}</p>}
      {datos && (
        <>
          <div className="cifras separada">
            <Dato titulo="API" valor={error ? 'Sin respuesta' : 'En línea'} nota={`desde ${formatoFecha(datos.activo_desde)}`} />
            <Dato titulo="Base de datos" valor={`${datos.base.latencia_ms.toLocaleString('es-CO')} ms`} nota="tiempo de respuesta" />
            <Dato titulo="Eventos guardados" valor={datos.base.eventos.toLocaleString('es-CO')} nota={`${megas(datos.base.bytes)} con índices`} />
            <Dato titulo="Versión" valor={datos.version ?? 'local'} nota={datos.webhook ? 'webhook de alertas activo' : 'sin webhook de alertas'} />
          </div>
          <div className="tarjeta desplazable tabla">
            <table>
              <thead>
                <tr><th>Microservicio</th><th>Último evento</th><th>Eventos 24 h</th><th>Errores 24 h</th></tr>
              </thead>
              <tbody>
                {datos.servicios.map((s) => (
                  <tr key={s.nombre}>
                    <td><a href={`#/logs?service=${encodeURIComponent(s.nombre)}`}>{s.nombre}</a></td>
                    <td title={formatoFecha(s.ultimo)}>{hace(s.ultimo)}</td>
                    <td>{s.eventos_24h.toLocaleString('es-CO')}</td>
                    <td>{s.errores_24h.toLocaleString('es-CO')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  )
}

function Dato({ titulo, valor, nota }: { titulo: string; valor: string; nota: string }) {
  return (
    <div className="tarjeta cifra">
      <span className="rotulo">{titulo}</span>
      <strong>{valor}</strong>
      <small>{nota}</small>
    </div>
  )
}
