import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { fecha, limiteDelDia } from './api'
import App from './App'
import Barrera from './Barrera'
import Campana from './Campana'
import Explorador from './pages/Explorador'

const responder = (cuerpo: unknown, status = 200) =>
  vi.fn().mockImplementation(async () => new Response(JSON.stringify(cuerpo), { status }))

afterEach(() => {
  cleanup()
  sessionStorage.clear()
  location.hash = ''
  vi.unstubAllGlobals()
})

test('las fechas sin zona se interpretan como UTC', () => {
  expect(fecha('2026-12-01T10:00:00').toISOString()).toBe('2026-12-01T10:00:00.000Z')
  expect(fecha('2026-12-01T10:00:00+00:00').toISOString()).toBe('2026-12-01T10:00:00.000Z')
})

test('un día vacío no filtra y uno elegido cubre hasta su último instante', () => {
  expect(limiteDelDia('')).toBe('')
  const horas = Date.parse(limiteDelDia('2026-12-01', true)) - Date.parse(limiteDelDia('2026-12-01'))
  expect(horas).toBe(24 * 3600 * 1000 - 1)
})

test('una clave rechazada muestra el error y no se guarda', async () => {
  vi.stubGlobal('fetch', responder({ detail: 'Clave de API inválida' }, 401))
  render(<App />)
  fireEvent.change(screen.getByLabelText('Clave de lectura'), { target: { value: 'mala' } })
  fireEvent.click(screen.getByRole('button', { name: 'Entrar' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Clave de API inválida')
  expect(sessionStorage.length).toBe(0)
})

test('el explorador envía los filtros elegidos a la API', async () => {
  const fetch = responder({ total: 0, data: [] })
  vi.stubGlobal('fetch', fetch)
  render(<Explorador />)
  fireEvent.change(screen.getByLabelText('Tipo'), { target: { value: 'AUDIT' } })
  fireEvent.change(screen.getByLabelText('correlation_id'), { target: { value: 'corr_1' } })
  fireEvent.change(screen.getByLabelText('Desde'), { target: { value: '2026-12-01' } })
  await waitFor(() => {
    const url = String(fetch.mock.calls.at(-1)![0])
    expect(url).toContain('type=AUDIT')
    expect(url).toContain('correlation_id=corr_1')
    expect(url).toContain('from_date=')
    expect(url).not.toContain('to_date=')
  })
})

test('el botón cambia entre modo claro y oscuro y recuerda la elección', () => {
  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: 'Cambiar a modo oscuro' }))
  expect(document.documentElement.dataset.tema).toBe('oscuro')
  expect(localStorage.getItem('tema')).toBe('oscuro')
  fireEvent.click(screen.getByRole('button', { name: 'Cambiar a modo claro' }))
  expect(document.documentElement.dataset.tema).toBe('claro')
  localStorage.clear()
})

test('los filtros quedan en la URL y se recuperan de ella', async () => {
  vi.stubGlobal('fetch', responder({ total: 0, data: [] }))
  location.hash = '#/logs?type=ERROR&service=pagos-service'
  render(<Explorador />)
  expect((screen.getByLabelText('Tipo') as HTMLSelectElement).value).toBe('ERROR')
  fireEvent.change(screen.getByLabelText('Usuario'), { target: { value: 'usr_1' } })
  await waitFor(() => expect(location.hash).toBe('#/logs?type=ERROR&service=pagos-service&user_id=usr_1'))
})

test('la campana cuenta las alertas y avisa solo las que aparecen después', async () => {
  const alerta = (sujeto: string) => ({ regla: 'errores_servicio', sujeto, total: 30, umbral: 20, ultimo: '2026-12-01T10:00:00' })
  let alertas = [alerta('a-service')]
  vi.stubGlobal('fetch', vi.fn().mockImplementation(async () => new Response(JSON.stringify({ alertas }))))
  render(<Campana cada={20} />)
  await screen.findByRole('button', { name: 'Notificaciones: 1 alertas' })
  expect(screen.queryByText(/Alerta nueva/)).toBeNull()
  alertas = [alerta('a-service'), alerta('b-service')]
  expect(await screen.findByText('Alerta nueva: b-service')).toBeTruthy()
  expect(screen.queryByText('Alerta nueva: a-service')).toBeNull()
})

test('una pantalla que falla ofrece recargar', () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  const Rota = () => {
    throw new Error('rota')
  }
  render(<Barrera><Rota /></Barrera>)
  expect(screen.getByRole('button', { name: 'Recargar' })).toBeTruthy()
  vi.restoreAllMocks()
})
