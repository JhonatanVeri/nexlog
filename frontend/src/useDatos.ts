import { useEffect, useState } from 'react'

/**
 * Carga datos cuando cambia `clave` e ignora las respuestas que lleguen tarde.
 * Con `cada` (ms) los vuelve a pedir en segundo plano mientras la pestaña está visible.
 */
export function useDatos<T>(cargar: () => Promise<T>, clave: string, cada?: number) {
  const [estado, setEstado] = useState<{ datos?: T; error?: string; cargando: boolean }>({ cargando: true })

  useEffect(() => {
    let vigente = true
    const pedir = () =>
      cargar().then(
        (datos) => vigente && setEstado({ datos, cargando: false }),
        // Un fallo al refrescar no borra lo que ya se estaba viendo.
        (e: Error) => vigente && setEstado((previo) => ({ datos: previo.datos, error: e.message, cargando: false })),
      )
    setEstado((previo) => ({ datos: previo.datos, cargando: true }))
    pedir()
    const reloj = cada ? setInterval(() => !document.hidden && pedir(), cada) : undefined
    return () => {
      vigente = false
      clearInterval(reloj)
    }
    // `clave` resume las entradas de `cargar`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave, cada])

  return estado
}
