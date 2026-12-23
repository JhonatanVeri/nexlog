import { Component, type ReactNode } from 'react'

/** Si una pantalla falla, muestra cómo reintentar en lugar de dejar el panel en blanco. */
export default class Barrera extends Component<{ children: ReactNode }, { fallo: boolean }> {
  state = { fallo: false }

  static getDerivedStateFromError() {
    return { fallo: true }
  }

  render() {
    if (!this.state.fallo) return this.props.children
    return (
      <div className="tarjeta fallo" role="alert">
        <h2>Esta pantalla no se pudo mostrar</h2>
        <p>Recarga el panel. Si sigue pasando, revisa los registros del servidor.</p>
        {/* Recargar también recupera una descarga de código que haya fallado. */}
        <button className="principal" onClick={() => location.reload()}>Recargar</button>
      </div>
    )
  }
}
