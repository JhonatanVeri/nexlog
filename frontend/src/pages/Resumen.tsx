import { useState } from 'react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { obtenerStats, type Par, type Stats } from '../api'
import { useDatos } from '../useDatos'
import { Contador, Esqueleto } from '../Efectos'
import { Encabezado, Icono } from '../ui'
import { Alertas, Integridad } from '../Vigilancia'

const eje = { stroke: 'var(--texto-3)', fontSize: 11, tickLine: false, axisLine: false }
const globo = {
  background: 'var(--superficie)', border: '1px solid var(--borde)', borderRadius: 10,
  color: 'var(--texto)', boxShadow: 'var(--sombra)',
}
const numero = (n: number) => n.toLocaleString('es-CO')
const corta = (dia: string) =>
  new Date(`${dia}T00:00:00`).toLocaleDateString('es-CO', { day: 'numeric', month: 'short' })

export default function Resumen() {
  const [days, setDays] = useState(30)
  const { datos, error, cargando } = useDatos(() => obtenerStats(days), String(days), 30_000)

  return (
    <>
      <Encabezado titulo="Resumen" texto="Estado de la plataforma en el periodo elegido.">
        <div className="segmentos" role="group" aria-label="Periodo">
          {[7, 30, 90].map((d) => (
            <button key={d} aria-pressed={days === d} onClick={() => setDays(d)}>{d} días</button>
          ))}
        </div>
      </Encabezado>
      {error && <p className="error" role="alert">{error}</p>}
      {cargando && !datos && <Esqueleto />}
      {datos && datos.total === 0 && <p>No hay eventos en este periodo.</p>}
      {datos && datos.total > 0 && (
        <div className="rejilla" style={{ opacity: cargando ? 0.6 : 1 }}>
          <Cifras datos={datos} />
          <Alertas />
          <section className="tarjeta ancha">
            <div className="titulo">
              <h2>Eventos por día</h2>
              <ul className="leyenda">
                <li><i style={{ background: 'var(--serie-1)' }} />Todos</li>
                <li><i style={{ background: 'var(--serie-2)' }} />Errores y críticos</li>
              </ul>
            </div>
            <ResponsiveContainer width="100%" height={280}>
              <AreaChart data={datos.por_dia} margin={{ left: -16, right: 4, top: 4 }}>
                <defs>
                  {[1, 2].map((n) => (
                    <linearGradient key={n} id={`relleno-${n}`} x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={`var(--serie-${n})`} stopOpacity={0.25} />
                      <stop offset="100%" stopColor={`var(--serie-${n})`} stopOpacity={0} />
                    </linearGradient>
                  ))}
                </defs>
                <CartesianGrid stroke="var(--borde)" vertical={false} />
                <XAxis dataKey="dia" tickFormatter={corta} minTickGap={28} {...eje} />
                <YAxis {...eje} />
                <Tooltip contentStyle={globo} labelFormatter={(d) => corta(String(d))} />
                <Area type="linear" dataKey="total" name="Todos" stroke="var(--serie-1)" strokeWidth={2}
                  fill="url(#relleno-1)" isAnimationActive={false} />
                <Area type="linear" dataKey="errores" name="Errores y críticos" stroke="var(--serie-2)"
                  strokeWidth={2} fill="url(#relleno-2)" isAnimationActive={false} />
              </AreaChart>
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
          <Barras titulo="Eventos por tipo" datos={datos.por_tipo} />
          <Barras titulo="Errores y críticos por servicio" datos={datos.errores_por_servicio} />
          <Integridad />
        </div>
      )}
    </>
  )
}

function Cifras({ datos }: { datos: Stats }) {
  const de = (lista: Par[], ...nombres: string[]) =>
    lista.filter((p) => nombres.includes(p.nombre)).reduce((suma, p) => suma + p.total, 0)
  const errores = de(datos.por_severidad, 'ERROR', 'CRITICAL')
  const tasa = (errores / datos.total) * 100

  return (
    <div className="cifras">
      <Cifra icono="pulso" titulo="Eventos" valor={datos.total}
        nota={`${numero(Math.round(datos.total / Math.max(datos.por_dia.length, 1)))} por día en promedio`}
        serie={datos.por_dia.map((d) => d.total)} />
      <Cifra icono="alerta" titulo="Errores y críticos" valor={errores}
        nota={`${numero(de(datos.por_severidad, 'CRITICAL'))} críticos`}
        serie={datos.por_dia.map((d) => d.errores)} color="var(--serie-2)" />
      <Cifra icono="porcentaje" titulo="Tasa de error"
        valor={tasa} formato={(n) => `${n.toLocaleString('es-CO', { maximumFractionDigits: 1 })} %`}
        nota="de todos los eventos"
        serie={datos.por_dia.map((d) => d.errores / d.total)} color="var(--serie-2)" />
      <Cifra icono="escudo" titulo="Eventos de seguridad" valor={de(datos.por_tipo, 'SECURITY')}
        nota="detectados por antifraude" />
    </div>
  )
}

function Cifra({ icono, titulo, valor, formato = numero, nota, serie, color = 'var(--serie-1)' }: {
  icono: 'pulso' | 'alerta' | 'porcentaje' | 'escudo'
  titulo: string
  valor: number
  formato?: (n: number) => string
  nota: string
  serie?: number[]
  color?: string
}) {
  const max = Math.max(...(serie ?? [1]), 1e-9)
  const puntos = serie?.map((v, i) => `${(i / Math.max(serie.length - 1, 1)) * 100},${28 - (v / max) * 26}`).join(' ')
  return (
    <div className="tarjeta cifra">
      <span className="rotulo"><Icono nombre={icono} />{titulo}</span>
      <strong><Contador valor={valor} formato={formato} /></strong>
      <small>{nota}</small>
      {puntos && (
        <svg viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true">
          <polyline points={puntos} style={{ stroke: color }} />
        </svg>
      )}
    </div>
  )
}

function Barras({ titulo, datos }: { titulo: string; datos: Par[] }) {
  const max = Math.max(...datos.map((d) => d.total), 1)
  return (
    <section className="tarjeta">
      <h2>{titulo}</h2>
      <ul className="barras">
        {datos.map((d) => (
          <li key={d.nombre}>
            <span>{d.nombre}</span>
            <div><i style={{ width: `${(d.total / max) * 100}%` }} /></div>
            <b>{numero(d.total)}</b>
          </li>
        ))}
      </ul>
    </section>
  )
}
