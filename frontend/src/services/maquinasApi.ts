import { obtenerToken } from './authApi'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

export type Maquina = {
  codigo: string
  nombre: string
  tag: string
  linea?: string | null
  area?: string | null
  estado?: string | null
}

export type RepuestoCatalogo = {
  codigo: string
  nombre: string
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

export type MaquinaNueva = Maquina & Asociaciones

// Realizar consultas autenticadas al backend.
async function consultar<T>(
  ruta: string,
  opciones: RequestInit = {},
): Promise<T> {
  const respuesta = await fetch(`${API_URL}${ruta}`, {
    ...opciones,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${obtenerToken()}`,
    },
  })

  if (!respuesta.ok) {
    const error = await respuesta.json().catch(() => null)

    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'No se pudo completar la operación',
    )
  }

  return respuesta.json()
}

// Obtener todas las máquinas.
export function listarMaquinas() {
  return consultar<Maquina[]>('/api/maquinas')
}

// Obtener todos los repuestos.
export function listarRepuestos() {
  return consultar<RepuestoCatalogo[]>('/repuestos')
}

// Obtener los repuestos asociados a una máquina.
export function listarRepuestosMaquina(codigo: string) {
  return consultar<RepuestoCatalogo[]>(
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
  return consultar(
    `/api/maquinas/${encodeURIComponent(codigo)}/repuestos`,
    {
      method: 'PUT',
      body: JSON.stringify(datos),
    },
  )
}