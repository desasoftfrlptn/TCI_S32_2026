import { obtenerToken } from './authApi'

const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8001').replace(/\/$/, '')

export type Maquina = {
  codigo: string
  nombre: string
  tag: string
  tipo: string | null
  linea?: string | null
  area?: string | null
  estado?: string | null
}

export type RepuestoCatalogo = {
  codigo: string
  nombre: string
}

export type RepuestoAsociado = RepuestoCatalogo & {
  stock_fisico: number
  stock_reservado: number
  stock_disponible: number
  ubicacion: { codigo: string; descripcion: string | null } | null
}

export type RepuestoNuevo = {
  codigo: string
  nombre: string
  descripcion?: string
  umbral_minimo: number
}

export type Asociaciones = {
  repuestos_existentes: string[]
  repuestos_nuevos: RepuestoNuevo[]
}

export type MaquinaNueva = Maquina & Asociaciones & { tipo: string }

async function solicitar(ruta: string, opciones: RequestInit = {}) {
  const respuesta = await fetch(`${API_URL}${ruta}`, {
    ...opciones,
    headers: {
      ...(opciones.body && { 'Content-Type': 'application/json' }),
      Authorization: `Bearer ${obtenerToken()}`,
    },
  })

  if (!respuesta.ok) {
    const error = await respuesta.json().catch(() => null)

    if (typeof error?.detail === 'string') throw new Error(error.detail)
    if (Array.isArray(error?.detail)) throw new Error('Revisá los datos ingresados.')
    throw new Error('No se pudo completar la operación.')
  }

  return respuesta
}

async function consultar<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  return (await solicitar(ruta, opciones)).json()
}

// Obtener todas las máquinas.
export function listarMaquinas() {
  return consultar<Maquina[]>('/api/maquinas')
}

export function obtenerMaquina(codigo: string) {
  return consultar<Maquina>(`/api/maquinas/${encodeURIComponent(codigo)}`)
}

export async function obtenerQrMaquina(codigo: string) {
  const parametros = new URLSearchParams({ base_url: window.location.origin })
  const respuesta = await solicitar(`/api/maquinas/${encodeURIComponent(codigo)}/qr?${parametros}`)
  return respuesta.blob()
}

// Obtener todos los repuestos.
export function listarRepuestos() {
  return consultar<RepuestoCatalogo[]>('/repuestos')
}

// Obtener los repuestos asociados a una máquina.
export function listarRepuestosMaquina(codigo: string) {
  return consultar<RepuestoAsociado[]>(
    `/api/maquinas/${encodeURIComponent(codigo)}/repuestos`,
  )
}

// Registrar una nueva máquina.
export function registrarMaquina(datos: MaquinaNueva) {
  return consultar<Maquina>('/api/maquinas', {
    method: 'POST',
    body: JSON.stringify(datos),
  })
}

// Actualizar las asociaciones de una máquina.
export function actualizarAsociaciones(
  codigo: string,
  datos: Asociaciones,
) {
  return solicitar(
    `/api/maquinas/${encodeURIComponent(codigo)}/repuestos`,
    {
      method: 'PUT',
      body: JSON.stringify(datos),
    },
  )
}
