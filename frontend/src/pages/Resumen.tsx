import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { obtenerStats, type Par } from '../api'
import { useDatos } from '../useDatos'
import { Alertas, Integridad } from '../Vigilancia'

const eje = { stroke: 'var(--texto-2)', fontSize: 12, tickLine: false }
const globo = { background: 'var(--superficie)', border: '1px solid var(--borde)', color: 'var(--texto)' }
const numero = (n: number) => n.toLocaleString('es-CO')

export default function Resumen() {
  const [days, setDays] = useState(30)
  const { datos, error, cargando } = useDatos(() => obtenerStats(days), String(days))

  const de = (lista: Par[], ...nombres: string[]) =>
    lista.filter((p) => nombres.includes(p.nombre)).reduce((suma, p) => suma + p.total, 0)

  return (
    <>
      <div className="filtros">
        <h1>Resumen</h1>
        <label>
          Periodo
          <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={7}>Últimos 7 días</option>
            <option value={30}>Últimos 30 días</option>
            <option value={90}>Últimos 90 días</option>
          </select>
        </label>
      </div>
      <Alertas />
      {error && <p className="error" role="alert">{error}</p>}
      {cargando && !datos && <p>Cargando…</p>}
      {datos && datos.total === 0 && <p>No hay eventos en este periodo.</p>}
      {datos && datos.total > 0 && (
        <div style={{ opacity: cargando ? 0.6 : 1 }}>
          <div className="cifras">
            <Cifra titulo="Eventos" valor={datos.total} />
            <Cifra titulo="Errores y críticos" valor={de(datos.por_severidad, 'ERROR', 'CRITICAL')} />
            <Cifra titulo="Alertas de seguridad" valor={de(datos.por_tipo, 'SECURITY')} />
          </div>
          <section className="tarjeta">
            <h2>Eventos por día</h2>
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={datos.por_dia}>
                <CartesianGrid stroke="var(--borde)" vertical={false} />
                <XAxis dataKey="dia" {...eje} />
                <YAxis {...eje} axisLine={false} />
                <Tooltip contentStyle={globo} />
                <Legend formatter={(v) => <span style={{ color: 'var(--texto)' }}>{v}</span>} />
                <Line dataKey="total" name="Todos" stroke="var(--serie-1)" strokeWidth={2} dot={false} isAnimationActive={false} />
                <Line dataKey="errores" name="Errores y críticos" stroke="var(--serie-2)" strokeWidth={2} dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
            <details>
              <summary>Ver como tabla</summary>
              <table>
                <thead>
                  <tr><th>Día</th><th>Todos</th><th>Errores y críticos</th></tr>
                </thead>
                <tbody>
                  {datos.por_dia.map((d) => (
                    <tr key={d.dia}><td>{d.dia}</td><td>{numero(d.total)}</td><td>{numero(d.errores)}</td></tr>
                  ))}
                </tbody>
              </table>
            </details>
          </section>
          <div className="dos">
            <Barras titulo="Eventos por tipo" datos={datos.por_tipo} />
            <Barras titulo="Errores y críticos por servicio" datos={datos.errores_por_servicio} />
          </div>
        </div>
      )}
      <Integridad />
    </>
  )
}

function Cifra({ titulo, valor }: { titulo: string; valor: number }) {
  return (
    <div className="tarjeta">
      <span>{titulo}</span>
      <strong>{numero(valor)}</strong>
    </div>
  )
}

function Barras({ titulo, datos }: { titulo: string; datos: Par[] }) {
  return (
    <section className="tarjeta">
      <h2>{titulo}</h2>
      <ResponsiveContainer width="100%" height={Math.max(datos.length * 34, 120)}>
        <BarChart data={datos} layout="vertical" margin={{ left: 8, right: 8 }}>
          <XAxis type="number" hide />
          <YAxis type="category" dataKey="nombre" width={160} {...eje} axisLine={false} interval={0} />
          <Tooltip contentStyle={globo} cursor={{ fill: 'var(--borde)', opacity: 0.4 }} />
          <Bar dataKey="total" name="Eventos" fill="var(--serie-1)" radius={[0, 4, 4, 0]} barSize={18} isAnimationActive={false}
            label={{ position: 'insideRight', fill: '#fff', fontSize: 11 }} />
        </BarChart>
      </ResponsiveContainer>
    </section>
  )
}
