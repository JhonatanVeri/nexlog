import type { ReactNode } from 'react'

const TRAZOS = {
  resumen: 'M3 13h8V3H3v10Zm0 8h8v-6H3v6Zm10 0h8V11h-8v10Zm0-18v6h8V3h-8Z',
  logs: 'M4 6h16M4 12h16M4 18h10',
  traza: 'M6 3v12a3 3 0 0 0 3 3h6M6 3a2 2 0 1 0 0 .01M18 18a2 2 0 1 0 0 .01M6 11a2 2 0 1 0 0 .01',
  salir: 'M9 4H5v16h4M15 8l4 4-4 4M19 12H9',
  escudo: 'M12 3 4 6v6c0 5 3.5 8 8 9 4.500-1 8-4 8-9V6l-8-3Zm-3 9 2 2 4-4',
  alerta: 'M12 4 2.500 20h19L12 4Zm0 6v4m0 3v.01',
  pulso: 'M3 12h4l3-8 4 16 3-8h4',
  sol: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm0-6v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5',
  luna: 'M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z',
  sistema: 'M4 4h16v6H4V4Zm0 10h16v6H4v-6Zm3-7h.01M7 17h.01',
  campana: 'M6 9a6 6 0 0 1 12 0c0 6 2 7 2 7H4s2-1 2-7m4 11a2 2 0 0 0 4 0',
  barra: 'M4 4h16v16H4V4Zm5 0v16',
  porcentaje: 'M19 5 5 19M7 7.500a.5.5 0 1 0 0-.01M17 17a.5.5 0 1 0 0-.01',
} as const

export function Icono({ nombre }: { nombre: keyof typeof TRAZOS }) {
  return (
    <svg className="icono" viewBox="0 0 24 24" aria-hidden="true">
      <path d={TRAZOS[nombre]} />
    </svg>
  )
}

export const Nivel = ({ valor }: { valor: string }) => <span className={`nivel ${valor}`}>{valor}</span>
export const Tipo = ({ valor }: { valor: string }) => <span className="tipo">{valor}</span>

export function Encabezado({ titulo, texto, children }: { titulo: string; texto: string; children?: ReactNode }) {
  return (
    <div className="encabezado">
      <div>
        <h1>{titulo}</h1>
        <p>{texto}</p>
      </div>
      {children}
    </div>
  )
}
