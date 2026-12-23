import { useEffect, useState } from 'react'

function leer() {
  const [ruta, consulta = ''] = location.hash.replace(/^#\/?/, '').split('?')
  const [seccion = '', parametro = ''] = ruta.split('/')
  return { seccion: seccion || 'resumen', parametro: decodeURIComponent(parametro), consulta }
}

/** Ruta del panel: #/seccion/parametro?consulta. Funciona sin configurar el servidor. */
export function useHash() {
  const [hash, setHash] = useState(leer)
  useEffect(() => {
    const alCambiar = () => setHash(leer())
    addEventListener('hashchange', alCambiar)
    return () => removeEventListener('hashchange', alCambiar)
  }, [])
  return hash
}

/** Cambia la consulta de la URL sin llenar el historial de una entrada por tecla. */
export function reemplazarConsulta(seccion: string, consulta: URLSearchParams) {
  const q = consulta.toString()
  history.replaceState(null, '', `#/${seccion}${q ? `?${q}` : ''}`)
  dispatchEvent(new HashChangeEvent('hashchange'))
}
