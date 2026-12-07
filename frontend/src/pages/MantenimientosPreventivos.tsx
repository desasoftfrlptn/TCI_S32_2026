
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import ResumenStock from '../components/ResumenStock'
import SelectorCatalogo from '../components/SelectorCatalogo'
import { avisoError, boton, botonSecundario, campo, mensaje, tarjeta } from '../components/estilosReservas'
import {
  cambiarEstadoPreventivo, listarMaquinasPreventivos, listarPreventivos,
  listarReservasPreventivo, planificarPreventivo, utilizarReserva,
} from '../services/preventivosApi'
import { liberarReserva } from '../services/reservasApi'
import {
  mostrarFechaProgramada, type ConsumoReserva, type MaquinaPreventivo,
  type PlanificarPreventivo, type Preventivo, type ReservaPreventivo,
} from '../types/preventivos'

const estados = { planificado: 'Planificado', en_curso: 'En curso', finalizado: 'Finalizado' }
const formularioVacio = { codigoMaquina: '', fechaProgramada: '', descripcion: '' }
type Confirmacion = { accion: 'utilizar' | 'liberar'; reserva: ReservaPreventivo }

export default function MantenimientosPreventivos({ esEncargado }: { esEncargado: boolean }) {
  const [planes, setPlanes] = useState<Preventivo[] | null>(null)
  const [maquinas, setMaquinas] = useState<MaquinaPreventivo[] | null>(null)
  const [seleccion, setSeleccion] = useState<number | null>(null)
  const [reservas, setReservas] = useState<ReservaPreventivo[] | null>(null)
  const [revision, setRevision] = useState(0)
  const [formulario, setFormulario] = useState<PlanificarPreventivo>(formularioVacio)
  const [confirmacion, setConfirmacion] = useState<Confirmacion | null>(null)
  const [comprobante, setComprobante] = useState<ConsumoReserva | null>(null)
  const [exito, setExito] = useState('')
  const [errorOperacion, setErrorOperacion] = useState('')
  const [errorPlanes, setErrorPlanes] = useState('')
  const [errorReservas, setErrorReservas] = useState('')
  const [errorMaquinas, setErrorMaquinas] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const operacionEnCurso = useRef(false)
  const grupoConfirmacion = useRef<HTMLDivElement>(null)
  const focoAnterior = useRef<HTMLButtonElement | null>(null)
  const detalle = useRef<HTMLHeadingElement>(null)
  const comprobanteRef = useRef<HTMLHeadingElement>(null)

  const plan = planes?.find((item) => item.id === seleccion)

  useEffect(() => {
    let vigente = true
    listarPreventivos()
      .then((datos) => { if (vigente) setPlanes(datos) })
      .catch((error: unknown) => { if (vigente) setErrorPlanes(mensaje(error)) })
    return () => { vigente = false }
  }, [revision])

  useEffect(() => {
    if (!esEncargado) return
    let vigente = true
    listarMaquinasPreventivos()
      .then((datos) => { if (vigente) setMaquinas(datos) })
      .catch((error: unknown) => { if (vigente) setErrorMaquinas(mensaje(error)) })
    return () => { vigente = false }
  }, [esEncargado, revision])

  useEffect(() => {
    if (seleccion === null) return
    let vigente = true
    listarReservasPreventivo(seleccion)
      .then((datos) => { if (vigente) setReservas(datos) })
      .catch((error: unknown) => { if (vigente) setErrorReservas(mensaje(error)) })
    return () => { vigente = false }
  }, [seleccion, revision])

  useEffect(() => {
    if (confirmacion) grupoConfirmacion.current?.focus()
  }, [confirmacion])

  useEffect(() => {
    if (comprobante) comprobanteRef.current?.focus()
  }, [comprobante])

  function actualizar() {
    setErrorPlanes('')
    setErrorMaquinas('')
    setErrorReservas('')
    setReservas(null)
    setRevision((valor) => valor + 1)
  }

  function seleccionar(id: number) {
    if (id === seleccion) return
    setSeleccion(id)
    setReservas(null)
    setErrorReservas('')
    setErrorOperacion('')
    setComprobante(null)
    setExito('')
  }

  async function ejecutar(operacion: () => Promise<void>) {
    if (operacionEnCurso.current) return
    operacionEnCurso.current = true
    setOcupado(true)
    setErrorOperacion('')
    setExito('')
    try {
      await operacion()
    } catch (error) {
      setErrorOperacion(mensaje(error))
    } finally {
      actualizar()
      operacionEnCurso.current = false
      setOcupado(false)
    }
  }

  function enviarPlan(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()

    if (!maquinas?.some((maquina) => maquina.codigo === formulario.codigoMaquina)) {
      setErrorOperacion('Seleccioná una máquina existente.')
      return
    }

    if (!formulario.descripcion.trim()) {
      setErrorOperacion('Completá la descripción del mantenimiento.')
      return
    }
    void ejecutar(async () => {
      const creado = await planificarPreventivo({ ...formulario, descripcion: formulario.descripcion.trim() })
      setPlanes((items) => [...(items ?? []), creado])
      seleccionar(creado.id)
      setFormulario(formularioVacio)
      setExito(`Mantenimiento #${creado.id} planificado.`)
    })
  }

  function cambiarEstado(accion: 'iniciar' | 'finalizar') {
    if (!plan || esEncargado) return
    void ejecutar(async () => {
      const actualizado = await cambiarEstadoPreventivo(plan.id, accion)
      setPlanes((items) => items?.map((item) => item.id === actualizado.id ? actualizado : item) ?? null)
      setExito(`Mantenimiento #${plan.id} ${accion === 'iniciar' ? 'iniciado' : 'finalizado'}.`)
      detalle.current?.focus()
    })
  }

  function confirmarReserva() {
    if (!plan || !confirmacion) return
    const { accion, reserva } = confirmacion
    void ejecutar(async () => {
      try {
        if (accion === 'utilizar') {
          setComprobante(await utilizarReserva(plan.id, reserva.id))
        } else {
          await liberarReserva(reserva.id)
          setExito(`Reserva #${reserva.id} liberada.`)
          detalle.current?.focus()
        }
      } finally {
        setConfirmacion(null)
      }
    })
  }

  const bloqueado = ocupado || confirmacion !== null
  const hayReservasActivas = reservas?.some((reserva) => reserva.estado === 'activa') ?? false

  return (
    <main className="bg-surface px-3 py-6 text-on-surface sm:px-6 sm:py-8">
      <div className="mx-auto max-w-5xl space-y-5">
        <header className={tarjeta}>
          <h1 className="text-2xl font-bold sm:text-3xl">Mantenimientos preventivos</h1>
        </header>

        {errorOperacion && <p role="alert" className={avisoError}>{errorOperacion}</p>}
        {exito && <p role="status" className="rounded-lg bg-green-50 p-4 font-semibold text-green-900">{exito}</p>}

        {esEncargado && (
          <form className={`${tarjeta} grid gap-4 sm:grid-cols-2`} onSubmit={enviarPlan}>
            <h2 className="text-xl font-bold sm:col-span-2">Planificar mantenimiento</h2>
            <div className="min-w-0">
              <p className="mb-2 block font-semibold">Máquina</p>
              <SelectorCatalogo
                opciones={maquinas ?? []}
                seleccionados={formulario.codigoMaquina ? [formulario.codigoMaquina] : []}
                onChange={(codigos) => {
                  setFormulario({ ...formulario, codigoMaquina: codigos[0] ?? '' })
                  setErrorOperacion('')
                }}
                disabled={bloqueado || !maquinas?.length}
                placeholder="Seleccionar una máquina"
              />
              {!maquinas && !errorMaquinas && <p role="status" className="mt-2">Cargando máquinas…</p>}
              {maquinas?.length === 0 && <p role="status" className="mt-2">No hay máquinas registradas.</p>}
              {errorMaquinas && <p role="alert" className={`${avisoError} mt-2`}>Máquinas: {errorMaquinas}</p>}
            </div>
            <div className="min-w-0">
              <label htmlFor="preventivo-fecha" className="mb-2 block font-semibold">Fecha programada</label>
              <input id="preventivo-fecha" type="date" className={campo} required disabled={bloqueado}
                value={formulario.fechaProgramada} onChange={(evento) => setFormulario({ ...formulario, fechaProgramada: evento.target.value })} />
            </div>
            <div className="sm:col-span-2">
              <label htmlFor="preventivo-descripcion" className="mb-2 block font-semibold">Descripción</label>
              <textarea id="preventivo-descripcion" className={campo} rows={3} required disabled={bloqueado}
                value={formulario.descripcion} onChange={(evento) => setFormulario({ ...formulario, descripcion: evento.target.value })} />
            </div>
            <button type="submit" className={`${boton} sm:justify-self-start`} disabled={bloqueado || !maquinas?.length || !formulario.codigoMaquina}>Planificar</button>
          </form>
        )}

        <section className={`${tarjeta} space-y-4`}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-xl font-bold">Mantenimientos</h2>
            <button type="button" className={botonSecundario} onClick={actualizar} disabled={bloqueado}>Actualizar</button>
          </div>
          {errorPlanes && <p role="alert" className={avisoError}>No se pudo actualizar la lista. {errorPlanes}</p>}
          {!planes && !errorPlanes && <p role="status">Cargando mantenimientos…</p>}
          {planes?.length === 0 && <p role="status">Todavía no hay mantenimientos preventivos.</p>}
          {planes && planes.length > 0 && (
            <ul className="grid gap-3 sm:grid-cols-2">
              {planes.map((item) => (
                <li key={item.id}>
                  <button type="button" aria-pressed={item.id === seleccion} disabled={bloqueado}
                    className={`${botonSecundario} w-full break-words text-left ${item.id === seleccion ? 'bg-surface-container' : ''}`}
                    onClick={() => seleccionar(item.id)}>
                    <span className="block">#{item.id} · {item.nombreMaquina}</span>
                    <span className="block text-sm font-medium">{mostrarFechaProgramada(item.fechaProgramada)} · {estados[item.estado]}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        {plan && (
          <section className={`${tarjeta} space-y-4`} aria-labelledby="preventivo-detalle">
            <div>
              <h2 id="preventivo-detalle" tabIndex={-1} ref={detalle} className="break-words text-xl font-bold">#{plan.id} · {plan.nombreMaquina}</h2>
              <p className="break-words text-on-surface-variant">{plan.codigoMaquina} · {mostrarFechaProgramada(plan.fechaProgramada)} · {estados[plan.estado]}</p>
              <p className="mt-2 whitespace-pre-wrap break-words">{plan.descripcion}</p>
            </div>

            {comprobante && (
              <section aria-labelledby="preventivo-comprobante" role="status" className="rounded-lg border border-green-300 bg-green-50 p-4 text-green-900">
                <h3 id="preventivo-comprobante" ref={comprobanteRef} tabIndex={-1} className="font-bold">Consumo #{comprobante.usoId} registrado</h3>
                <p className="break-words">Reserva #{comprobante.reservaId} · {comprobante.codigoRepuesto} · {comprobante.cantidad} unidades</p>
                <p>Movimiento de stock #{comprobante.movimientoId}</p>
                <ResumenStock {...comprobante} />
              </section>
            )}

            <div className="flex flex-wrap gap-3">
              {plan.estado === 'planificado' && !bloqueado && !errorPlanes && (
                <Link to={`/reservas?preventivo=${plan.id}`} className={botonSecundario}>Reservar repuesto</Link>
              )}
              {!esEncargado && plan.estado === 'planificado' && (
                <button type="button" className={boton} disabled={bloqueado || !!errorPlanes} onClick={() => cambiarEstado('iniciar')}>Iniciar mantenimiento</button>
              )}
              {!esEncargado && plan.estado === 'en_curso' && (
                <button type="button" className={boton} disabled={bloqueado || !reservas || hayReservasActivas || !!errorPlanes}
                  onClick={() => cambiarEstado('finalizar')}>Finalizar mantenimiento</button>
              )}
            </div>
            {!esEncargado && plan.estado === 'en_curso' && hayReservasActivas && (
              <p className="rounded-lg bg-amber-50 p-3 text-amber-900">Antes de finalizar, utilizá las reservas activas o solicitá su liberación al Encargado.</p>
            )}

            <h3 className="text-lg font-bold">Reservas del mantenimiento</h3>
            {errorReservas && <p role="alert" className={avisoError}>No se pudieron actualizar las reservas. Usá «Actualizar» para volver a consultar. {errorReservas}</p>}
            {!reservas && !errorReservas && <p role="status">Cargando reservas…</p>}
            {reservas?.length === 0 && <p role="status">Este mantenimiento todavía no tiene reservas.</p>}
            <ul className="space-y-3">
              {reservas?.map((reserva) => {
                const accion = esEncargado ? 'liberar' : 'utilizar'
                const puedeActuar = reserva.estado === 'activa' && (esEncargado || plan.estado === 'en_curso')
                return (
                  <li key={reserva.id} className="space-y-3 rounded-lg border border-outline bg-surface-container-low p-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="min-w-0 break-words">
                        <p className="font-bold">{reserva.codigoRepuesto}</p>
                        <p className="text-sm text-on-surface-variant">{reserva.nombreRepuesto}</p>
                        <p>Reserva #{reserva.id} · {reserva.cantidad} unidades · {reserva.estado}</p>
                        <p className="text-on-surface-variant">{reserva.motivo}</p>
                      </div>
                      {puedeActuar && (
                        <button type="button" className={botonSecundario} hidden={confirmacion?.reserva.id === reserva.id}
                          disabled={bloqueado || !!errorPlanes} onClick={(evento) => {
                          focoAnterior.current = evento.currentTarget
                          setConfirmacion({ accion, reserva })
                        }}>{esEncargado ? 'Liberar reserva' : 'Utilizar reserva'}</button>
                      )}
                    </div>
                    {confirmacion?.reserva.id === reserva.id && (
                      <div ref={grupoConfirmacion} tabIndex={-1} role="group" aria-labelledby={`confirmar-preventivo-${reserva.id}`} className="space-y-3 rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-900">
                        <p id={`confirmar-preventivo-${reserva.id}`} className="break-words">
                          {esEncargado ? 'Volverán al stock disponible' : 'Se descontarán del stock físico y reservado'} {reserva.cantidad} unidades de {reserva.codigoRepuesto} de la reserva #{reserva.id}.
                        </p>
                        <div className="flex flex-wrap gap-3">
                          <button type="button" className={boton} disabled={ocupado} onClick={confirmarReserva}>
                            {ocupado ? 'Registrando…' : esEncargado ? 'Confirmar liberación' : 'Confirmar consumo total'}
                          </button>
                          <button type="button" className={botonSecundario} disabled={ocupado} onClick={() => {
                            setConfirmacion(null)
                            requestAnimationFrame(() => focoAnterior.current?.focus())
                          }}>Cancelar</button>
                        </div>
                      </div>
                    )}
                  </li>
                )
              })}
            </ul>
          </section>
        )}
      </div>
    </main>
  )
}
