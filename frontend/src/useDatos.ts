import { useEffect, useState } from 'react'

/** Carga datos cuando cambia `clave` e ignora las respuestas que lleguen tarde. */
export function useDatos<T>(cargar: () => Promise<T>, clave: string) {
  const [estado, setEstado] = useState<{ datos?: T; error?: string; cargando: boolean }>({ cargando: true })

  useEffect(() => {
    let vigente = true
    setEstado((previo) => ({ datos: previo.datos, cargando: true }))
    cargar().then(
      (datos) => vigente && setEstado({ datos, cargando: false }),
      (e: Error) => vigente && setEstado({ error: e.message, cargando: false }),
    )
    return () => {
      vigente = false
    }
    // `clave` resume las entradas de `cargar`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave])

  return estado
}
