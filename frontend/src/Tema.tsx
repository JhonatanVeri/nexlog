import { useEffect, useState } from 'react'
import { Icono } from './ui'

type Tema = 'claro' | 'oscuro'

// Sin elección guardada se usa el tema del sistema.
function temaInicial(): Tema {
  const guardado = localStorage.getItem('tema')
  if (guardado === 'claro' || guardado === 'oscuro') return guardado
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'oscuro' : 'claro'
}

export default function BotonTema() {
  const [tema, setTema] = useState(temaInicial)
  const otro: Tema = tema === 'claro' ? 'oscuro' : 'claro'

  useEffect(() => {
    document.documentElement.dataset.tema = tema
  }, [tema])

  return (
    <button
      type="button"
      className="tema"
      aria-label={`Cambiar a modo ${otro}`}
      onClick={() => {
        localStorage.setItem('tema', otro)
        setTema(otro)
      }}
    >
      <Icono nombre={otro === 'oscuro' ? 'luna' : 'sol'} />
      <span className="texto">Modo {otro}</span>
    </button>
  )
}
