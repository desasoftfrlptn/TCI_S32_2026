import { consultarApiStock } from './comprasApi'
import type {
  ConsumoReserva, EstadoPreventivo, MaquinaPreventivo, PlanificarPreventivo, Preventivo, ReservaPreventivo,
} from '../types/preventivos'

const ruta = '/api/mantenimientos-preventivos'

export function listarMaquinasPreventivos() {
  return consultarApiStock<MaquinaPreventivo[]>(`${ruta}/maquinas`)
}

export function listarPreventivos(estado?: EstadoPreventivo) {
  return consultarApiStock<Preventivo[]>(estado ? `${ruta}?estado=${estado}` : ruta)
}

export function planificarPreventivo(datos: PlanificarPreventivo) {
  return consultarApiStock<Preventivo>(ruta, 'POST', datos)
}

export function cambiarEstadoPreventivo(id: number, accion: 'iniciar' | 'finalizar') {
  return consultarApiStock<Preventivo>(`${ruta}/${id}/${accion}`, 'POST')
}

export function listarReservasPreventivo(id: number) {
  return consultarApiStock<ReservaPreventivo[]>(`${ruta}/${id}/reservas`)
}

export function utilizarReserva(id: number, reservaId: number) {
  return consultarApiStock<ConsumoReserva>(`${ruta}/${id}/reservas/${reservaId}/utilizar`, 'POST')
}
