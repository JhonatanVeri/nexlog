import { useEffect, useState } from 'react'

const sinMovimiento = () => !window.matchMedia || window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** Sube de 0 al valor solo al aparecer; las actualizaciones siguientes se muestran directas. */
export function Contador({ valor, formato, ms = 800 }: { valor: number; formato: (n: number) => string; ms?: number }) {
  const [avance, setAvance] = useState(() => (sinMovimiento() ? 1 : 0))

  useEffect(() => {
    if (avance === 1) return
    let cuadro = 0
    const inicio = performance.now()
    const paso = (ahora: number) => {
      const t = Math.min(Math.max((ahora - inicio) / ms, 0), 1)
      setAvance(t === 1 ? 1 : 1 - (1 - t) ** 3)
      if (t < 1) cuadro = requestAnimationFrame(paso)
    }
    cuadro = requestAnimationFrame(paso)
    return () => cancelAnimationFrame(cuadro)
  }, [])

  return <>{formato(avance === 1 ? valor : Math.round(valor * avance))}</>
}

/** Marcadores grises con brillo mientras llegan los datos. */
export function Esqueleto() {
  return (
    <div className="rejilla esqueleto" role="status" aria-label="Cargando">
      <div className="cifras">
        {[1, 2, 3, 4].map((i) => <div key={i} className="tarjeta hueso cifra-hueso" />)}
      </div>
      <div className="tarjeta hueso ancha grafica-hueso" />
    </div>
  )
}
