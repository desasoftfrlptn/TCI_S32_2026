export type EstadoPreventivo = 'planificado' | 'en_curso' | 'finalizado'

export interface MaquinaPreventivo {
  codigo: string
  nombre: string
}

export interface PlanificarPreventivo {
  codigoMaquina: string
  fechaProgramada: string
  descripcion: string
}

export interface Preventivo extends PlanificarPreventivo {
  id: number
  nombreMaquina: string
  estado: EstadoPreventivo
}

export interface ReservaPreventivo {
  id: number
  codigoRepuesto: string
  nombreRepuesto: string
  cantidad: number
  motivo: string
  estado: 'activa' | 'liberada' | 'consumida'
}

export interface ConsumoReserva {
  usoId: number
  movimientoId: number
  mantenimientoPreventivoId: number
  reservaId: number
  codigoRepuesto: string
  cantidad: number
  estado: 'consumida'
  stockFisico: number
  stockReservado: number
  stockDisponible: number
}

export function mostrarFechaProgramada(fecha: string) {
  return fecha.split('-').reverse().join('/')
}
