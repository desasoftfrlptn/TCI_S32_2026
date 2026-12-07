
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'

import ResumenStock from '../components/ResumenStock'
import { avisoError, boton, botonSecundario, campo, mensaje, tarjeta } from '../components/estilosReservas'
import { listarPreventivos } from '../services/preventivosApi'
import { obtenerRepuesto, listarRepuestosMaquina, type OpcionCatalogo } from '../services/repuestosApi'
import SelectorCatalogo from '../components/SelectorCatalogo'
import { crearReserva, liberarReserva } from '../services/reservasApi'
import { mostrarFechaProgramada, type Preventivo } from '../types/preventivos'
import type { Repuesto } from '../types/repuestos'
import type { ReservaCreada, ReservaLiberada } from '../types/reservas'

export default function Reservas({ esEncargado }: { esEncargado: boolean }) {
  const [parametros] = useSearchParams()
  const [preventivoId, setPreventivoId] = useState(parametros.get('preventivo') ?? '')
  const [planes, setPlanes] = useState<Preventivo[] | null>(null)
  const [errorPlanes, setErrorPlanes] = useState('')
  const [revisionPlanes, setRevisionPlanes] = useState(0)
  const [codigo, setCodigo] = useState('')
  const [repuestosCompatibles, setRepuestosCompatibles] = useState<OpcionCatalogo[]>([])
  const [cargandoRepuestos, setCargandoRepuestos] = useState(Boolean(parametros.get('preventivo')))
  const [cantidad, setCantidad] = useState('')
  const [motivo, setMotivo] = useState('')
  const [repuesto, setRepuesto] = useState<Repuesto | null>(null)
  const [reserva, setReserva] = useState<ReservaCreada | null>(null)
  const [liberacion, setLiberacion] = useState<ReservaLiberada | null>(null)
  const [confirmando, setConfirmando] = useState(false)
  const [consultando, setConsultando] = useState(false)
  const [guardando, setGuardando] = useState(false)
  const [liberando, setLiberando] = useState(false)
  const [error, setError] = useState('')
  const [errorLiberacion, setErrorLiberacion] = useState('')
  const operacionEnCurso = useRef(false)
  const confirmacion = useRef<HTMLDivElement>(null)
  const volverAFocoLiberacion = useRef(false)
  const accionLiberar = useRef<HTMLButtonElement>(null)
  const resultadoReserva = useRef<HTMLDivElement>(null)

  const formularioBloqueado = guardando || liberando || confirmando
  const planSeleccionado = planes?.find((plan) => String(plan.id) === preventivoId)
  const codigoMaquina = planSeleccionado?.codigoMaquina

  // Cargar los repuestos asociados a la máquina.
  useEffect(() => {
    if (!codigoMaquina) return

    let vigente = true

    listarRepuestosMaquina(codigoMaquina)
      .then((datos) => {
        if (vigente) setRepuestosCompatibles(datos)
      })
      .catch((fallo: unknown) => {
        if (vigente) setError(mensaje(fallo))
      })
      .finally(() => {
        if (vigente) setCargandoRepuestos(false)
      })

    return () => { vigente = false }
  }, [codigoMaquina, preventivoId])

  useEffect(() => {
    let vigente = true
    listarPreventivos('planificado')
      .then((datos) => {
        if (vigente) setPlanes(datos)
      })
      .catch((fallo: unknown) => { if (vigente) setErrorPlanes(mensaje(fallo)) })
    return () => { vigente = false }
  }, [revisionPlanes])

  useEffect(() => {
    if (confirmando) {
      confirmacion.current?.focus()
    } else if (volverAFocoLiberacion.current) {
      volverAFocoLiberacion.current = false
      if (liberacion) resultadoReserva.current?.focus()
      else accionLiberar.current?.focus()
    }
  }, [confirmando, liberacion])

  async function identificarRepuesto() {
    if (consultando || formularioBloqueado || !codigo.trim() || !planSeleccionado || cargandoRepuestos) return

    if (!repuestosCompatibles.some((item) => item.codigo === codigo.trim())) {
      setRepuesto(null)
      setError('El repuesto no pertenece a la máquina seleccionada.')
      return
    }

    setConsultando(true)
    setRepuesto(null)
    setError('')
    try {
      setRepuesto(await obtenerRepuesto(codigo.trim()))
    } catch (errorDesconocido) {
      setError(mensaje(errorDesconocido))
    } finally {
      setConsultando(false)
    }
  }

  function actualizarStock(codigoRepuesto: string, stock: Pick<ReservaCreada, 'stockFisico' | 'stockReservado' | 'stockDisponible'>) {
    setRepuesto((actual) => actual?.codigo === codigoRepuesto
      ? {
          ...actual,
          stockFisico: stock.stockFisico,
          stockReservado: stock.stockReservado,
          stockDisponible: stock.stockDisponible,
        }
      : actual)
  }

  async function enviarReserva(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (operacionEnCurso.current || confirmando || consultando) return

    const unidades = Number(cantidad)
    if (!planSeleccionado || !repuesto || !Number.isSafeInteger(unidades) || unidades < 1 || !motivo.trim()) {
      setError('Seleccioná un mantenimiento planificado, identificá el repuesto e indicá la cantidad y el motivo.')
      return
    }

    operacionEnCurso.current = true
    setGuardando(true)
    setError('')
    try {
      const creada = await crearReserva({
        mantenimientoPreventivoId: planSeleccionado.id, codigoRepuesto: repuesto.codigo,
        cantidad: unidades, motivo: motivo.trim(),
      })
      setReserva(creada)
      setLiberacion(null)
      setErrorLiberacion('')
      setCantidad('')
      setMotivo('')
      actualizarStock(creada.codigoRepuesto, creada)
    } catch (errorDesconocido) {
      setError(mensaje(errorDesconocido))
    } finally {
      operacionEnCurso.current = false
      setGuardando(false)
    }
  }

  async function confirmarLiberacion() {
    if (!esEncargado || !confirmando || !reserva || reserva.estado !== 'activa' || liberacion || consultando || operacionEnCurso.current) return

    operacionEnCurso.current = true
    setLiberando(true)
    setErrorLiberacion('')
    try {
      const liberada = await liberarReserva(reserva.id)
      setLiberacion(liberada)
      actualizarStock(liberada.codigoRepuesto, liberada)
    } catch (errorDesconocido) {
      setErrorLiberacion(mensaje(errorDesconocido))
    } finally {
      setConfirmando(false)
      operacionEnCurso.current = false
      setLiberando(false)
    }
  }

  const stockResultado = liberacion ?? reserva

  return (
    <main className="bg-surface px-3 py-6 text-on-surface sm:px-6 sm:py-8">
      <div className="mx-auto max-w-5xl space-y-5">
        <header className={tarjeta}>
          <h1 className="text-2xl font-bold sm:text-3xl">Reservar repuesto</h1>
          <p className="mt-2 text-on-surface-variant">Identificá el repuesto e indicá cuántas unidades querés reservar y para qué.</p>
        </header>

        {error && <p role="alert" className={avisoError}>{error}</p>}
        <form onSubmit={enviarReserva} className="space-y-5">
          <section className={`${tarjeta} space-y-3`}>
            <label htmlFor="reserva-preventivo" className="block font-semibold">Mantenimiento preventivo planificado</label>
            <select id="reserva-preventivo" className={campo} value={planSeleccionado ? preventivoId : ''}
              onChange={(evento) => {
                setPreventivoId(evento.target.value)
                setCodigo('')
                setRepuesto(null)
                setRepuestosCompatibles([])
                setCargandoRepuestos(Boolean(evento.target.value))
                setCantidad('')
                setError('')
              }}
              disabled={formularioBloqueado || consultando || !planes?.length}
              required>
              <option value="">Seleccioná un mantenimiento</option>
              {planes?.map((plan) => <option key={plan.id} value={plan.id}>#{plan.id} · {plan.nombreMaquina} · {mostrarFechaProgramada(plan.fechaProgramada)}</option>)}
            </select>
            {planSeleccionado && <p className="break-words text-on-surface-variant">{planSeleccionado.descripcion}</p>}
            {planes?.length === 0 && <p role="status">No hay mantenimientos planificados para reservar repuestos.</p>}
            {!planes && !errorPlanes && <p role="status">Cargando mantenimientos…</p>}
            {errorPlanes && <p role="alert" className={avisoError}>{errorPlanes}</p>}
            <button type="button" className={botonSecundario} disabled={formularioBloqueado || consultando || (!planes && !errorPlanes)} onClick={() => {
              setPlanes(null)
              setErrorPlanes('')
              setCodigo('')
              setRepuesto(null)
              setRepuestosCompatibles([])
              setCargandoRepuestos(Boolean(preventivoId))
              setError('')
              setRevisionPlanes((anterior) => anterior + 1)
            }}>Actualizar mantenimientos</button>
          </section>
          <section className={tarjeta}>
            <h2 className="mb-4 text-lg font-bold">Identificación del repuesto</h2>
            <p className="mb-2 block font-semibold">Código de repuesto</p>

            <SelectorCatalogo
              opciones={repuestosCompatibles}
              seleccionados={codigo ? [codigo] : []}
              onChange={(codigos) => {
                setCodigo(codigos[0] ?? '')
                setRepuesto(null)
                setError('')
              }}
              disabled={!planSeleccionado || consultando || formularioBloqueado || cargandoRepuestos}
              placeholder="Seleccionar repuesto"
            />

            {planSeleccionado && cargandoRepuestos && (
              <p className="mt-2 text-sm text-on-surface-variant">
                Cargando repuestos compatibles…
              </p>
            )}

            {planSeleccionado && !cargandoRepuestos && !error && repuestosCompatibles.length === 0 && (
              <p className="mt-2 text-sm text-on-surface-variant">
                Esta máquina no tiene repuestos asociados.
              </p>
            )}

            <button type="button" onClick={identificarRepuesto} disabled={!planSeleccionado || !codigo.trim() || consultando || formularioBloqueado || cargandoRepuestos} className={`${boton} mt-3 w-full sm:w-auto`}>
              {consultando ? 'Consultando repuesto…' : 'Validar repuesto'}
            </button>
            <div role="status" ref={resultadoReserva} tabIndex={-1}>
              {repuesto && (
                <div className="mt-4 rounded-lg bg-surface-container-low p-4">
                  <p className="break-words text-lg font-bold">{repuesto.nombre}</p>
                  <p className="break-all font-mono text-on-surface-variant">{repuesto.codigo}</p>
                  <p className="mt-2"><strong>Stock disponible:</strong> {repuesto.stockDisponible} unidades</p>
                  <p><strong>Stock reservado:</strong> {repuesto.stockReservado} unidades</p>
                </div>
              )}
            </div>
          </section>

          <section className={`${tarjeta} space-y-4`}>
            <h2 className="text-lg font-bold">Datos de la reserva</h2>
            <div>
              <label htmlFor="reserva-cantidad" className="mb-2 block font-semibold">Cantidad a reservar</label>
              <input id="reserva-cantidad" className={campo} type="number" min="1" step="1" inputMode="numeric" value={cantidad} onChange={(evento) => setCantidad(evento.target.value)} disabled={formularioBloqueado} required />
            </div>
            <div>
              <label htmlFor="reserva-motivo" className="mb-2 block font-semibold">Motivo</label>
              <textarea id="reserva-motivo" className={campo} rows={3} value={motivo} onChange={(evento) => setMotivo(evento.target.value)} disabled={formularioBloqueado} required />
            </div>
          </section>

          <button type="submit" disabled={!planSeleccionado || !repuesto || consultando || formularioBloqueado} className={`${boton} min-h-14 w-full text-lg`}>
            {guardando ? 'Registrando reserva…' : 'Registrar reserva'}
          </button>
        </form>

        {reserva && stockResultado && (
          <section className="space-y-4 rounded-xl border border-green-300 bg-green-50 p-5 text-green-900">
            <div role="status">
              <h2 className="text-xl font-bold">
                {liberacion ? `Reserva #${liberacion.reservaId} liberada` : `Reserva #${reserva.id} registrada`}
              </h2>
              <p className="mt-2 break-words"><strong>Repuesto:</strong> {reserva.codigoRepuesto}</p>
              <p><strong>Mantenimiento preventivo:</strong> #{reserva.mantenimientoPreventivoId}</p>
              <p><strong>{liberacion ? 'Cantidad liberada:' : 'Cantidad reservada:'}</strong> {liberacion?.cantidadLiberada ?? reserva.cantidad} unidades</p>
              <p className="break-words"><strong>Motivo:</strong> {reserva.motivo}</p>
              <p><strong>Estado:</strong> {stockResultado.estado}</p>
              <ResumenStock {...stockResultado} />
              {!liberacion && reserva.alertaUmbral && (
                <p className="mt-3 rounded-lg bg-amber-50 p-3 text-amber-900">
                  El stock disponible alcanzó el mínimo o quedó por debajo.
                </p>
              )}
              {liberacion && liberacion.notificaciones.length > 0 && <p className="mt-3">Aviso de liberación simulado.</p>}
            </div>

            {errorLiberacion && <p role="alert" className={avisoError}>{errorLiberacion}</p>}
            {esEncargado && !liberacion && reserva.estado === 'activa' && (
              confirmando ? (
                <div ref={confirmacion} role="group" tabIndex={-1} aria-labelledby="confirmar-reserva-aviso" className="space-y-3 rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-900 focus-visible:outline-2 focus-visible:outline-offset-2">
                  <p id="confirmar-reserva-aviso">Vas a liberar {reserva.cantidad} unidades de {reserva.codigoRepuesto} de la reserva #{reserva.id}. Volverán al stock disponible.</p>
                  <div className="flex flex-wrap gap-3">
                    <button type="button" className={boton} onClick={confirmarLiberacion} disabled={liberando}>
                      {liberando ? 'Liberando…' : 'Confirmar liberación'}
                    </button>
                    <button type="button" className={botonSecundario} onClick={() => setConfirmando(false)} disabled={liberando}>Cancelar</button>
                  </div>
                </div>
              ) : (
                <button
                  type="button"
                  ref={accionLiberar}
                  className={botonSecundario}
                  disabled={guardando || consultando}
                  onClick={() => {
                    setErrorLiberacion('')
                    volverAFocoLiberacion.current = true
                    setConfirmando(true)
                  }}
                >
                  Liberar esta reserva
                </button>
              )
            )}
          </section>
        )}
      </div>
    </main>
  )
}
