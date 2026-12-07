
import { useEffect, useState } from 'react'

import type {
  Incidencia,
  InformeResolucion
} from '../types/incidencias'

import {
  listarIncidencias,
  iniciarReparacion,
  actualizarEstadoIncidencia,
  obtenerInformeResolucion
} from '../services/incidenciasApi'

export default function GestionarIncidencias() {

  const [incidencias, setIncidencias] = useState<Incidencia[]>([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [procesando, setProcesando] = useState<number | null>(null)
  const [busqueda, setBusqueda] = useState('')

  const [descripciones, setDescripciones] = useState<
    Record<number, string>
  >({})

  const [informes, setInformes] = useState<
    Record<number, InformeResolucion>
  >({})

  const [consultandoInforme, setConsultandoInforme] =
    useState<number | null>(null)

  // Consultar las incidencias al ingresar.
  useEffect(() => {
    listarIncidencias()
      .then(setIncidencias)
      .catch((error) => setError(error.message))
      .finally(() => setCargando(false))
  }, [])

  // Iniciar una reparación.
  async function comenzarReparacion(id: number) {

    setError('')
    setMensaje('')
    setProcesando(id)

    try {

      await iniciarReparacion(id)

      setMensaje('Reparación iniciada correctamente.')

      const datos = await listarIncidencias()
      setIncidencias(datos)

    } catch (error) {

      setError(
        error instanceof Error
          ? error.message
          : 'No se pudo iniciar la reparación.'
      )

    } finally {

      setProcesando(null)

    }
  }

  // Finalizar una reparación con su informe.
  async function finalizarReparacion(id: number) {

    setError('')
    setMensaje('')

    const descripcion = (descripciones[id] || '').trim()

    if (descripcion.length < 5) {

      setError(
        'El informe de resolución debe contener al menos 5 caracteres.'
      )

      return
    }

    setProcesando(id)

    try {

      const incidenciaActualizada =
        await actualizarEstadoIncidencia(id, {
          estado: 'resuelta',
          informe_resolucion: descripcion
        })

      setIncidencias((anteriores) =>
        anteriores.map((incidencia) =>
          incidencia.id === id
            ? incidenciaActualizada
            : incidencia
        )
      )

      setMensaje(
        'Reparación finalizada e informe registrado correctamente.'
      )

      setDescripciones((anteriores) => {

        const nuevas = { ...anteriores }

        delete nuevas[id]

        return nuevas
      })

    } catch (error) {

      setError(
        error instanceof Error
          ? error.message
          : 'No se pudo finalizar la reparación.'
      )

    } finally {

      setProcesando(null)

    }
  }

  // Consultar un informe almacenado.
  async function consultarInforme(id: number) {

    setError('')
    setConsultandoInforme(id)

    try {

      const informe = await obtenerInformeResolucion(id)

      setInformes((anteriores) => ({
        ...anteriores,
        [id]: informe
      }))

    } catch (error) {

      setError(
        error instanceof Error
          ? error.message
          : 'No se pudo consultar el informe.'
      )

    } finally {

      setConsultandoInforme(null)

    }
  }

  // Ocultar el informe de resolución.
  function ocultarInforme(id: number) {

    setInformes((anteriores) => {

      const nuevos = { ...anteriores }

      delete nuevos[id]

      return nuevos
    })
  }

  // Normalizar el texto para buscar.
  function normalizarTexto(texto: string) {

    return texto
      .toLowerCase()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .trim()
  }

  // Filtrar las incidencias.
  const incidenciasFiltradas = incidencias.filter((incidencia) => {

    const texto = normalizarTexto(busqueda)

    return [
      incidencia.codigo || `INC-${incidencia.id}`,
      incidencia.codigo_maquina,
      incidencia.descripcion,
      incidencia.turno,
      incidencia.estado.replaceAll('_', ' ')
    ].some((dato) => normalizarTexto(dato).includes(texto))
  })

  return (

    <main className="min-h-screen bg-surface px-3 py-6 text-on-surface sm:px-6 sm:py-8">

      <div className="mx-auto max-w-5xl space-y-5">

        <header className="rounded-xl border border-[#D5E2EF] border-l-4 border-l-primary bg-white p-5 shadow-sm sm:p-6">

          <p className="text-sm font-bold uppercase tracking-wide text-primary">
            Mantenimiento · Gestión de incidencias
          </p>

          <h1 className="mt-2 text-2xl font-bold text-on-surface sm:text-3xl">
            Gestionar incidencias
          </h1>

          <p className="mt-2 text-base text-on-surface-variant">
            Consultá las incidencias reportadas, iniciá y finalizá
            las reparaciones correspondientes.
          </p>

        </header>

        {/* Buscador de incidencias */}

        <section className="rounded-xl bg-white p-5 shadow-sm sm:p-6">

          <label
            htmlFor="busqueda"
            className="mb-2 block font-semibold text-slate-800"
          >
            Buscar incidencias
          </label>

          <div className="flex flex-wrap gap-3">

            <input
              id="busqueda"
              type="search"
              value={busqueda}
              onChange={(evento) => setBusqueda(evento.target.value)}
              placeholder="Buscar por código, máquina, descripción, turno o estado..."
              className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-slate-50 p-3 focus-visible:outline-2 focus-visible:outline-primary"
            />

            <button
              type="button"
              onClick={() => setBusqueda('')}
              disabled={!busqueda}
              className="rounded-lg border border-primary bg-white px-5 py-3 font-semibold text-primary hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Limpiar
            </button>

          </div>

          <p className="mt-3 text-sm text-slate-500">
            Mostrando {incidenciasFiltradas.length} de{' '}
            {incidencias.length} incidencias
          </p>

        </section>

        {/* Mensaje de carga */}

        {cargando && (
          <p className="text-sm text-slate-500">
            Cargando incidencias...
          </p>
        )}

        {/* Mensaje de error */}

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-red-300 bg-red-50 p-4 text-red-700"
          >
            {error}
          </div>
        )}

        {/* Mensaje de confirmación */}

        {mensaje && (
          <div
            role="status"
            className="rounded-lg border border-green-300 bg-green-50 p-4 text-green-800"
          >
            {mensaje}
          </div>
        )}

        {/* No hay incidencias */}

        {!cargando && !error && incidencias.length === 0 && (
          <section className="rounded-xl bg-white p-6 shadow-sm">
            <p>No hay incidencias registradas.</p>
          </section>
        )}

        {/* No hay resultados para la búsqueda */}

        {!cargando &&
          !error &&
          incidencias.length > 0 &&
          incidenciasFiltradas.length === 0 && (

            <section className="rounded-xl bg-white p-6 text-slate-600 shadow-sm">
              No se encontraron incidencias para esta búsqueda.
            </section>

          )}

        {/* Listado de incidencias */}

        <div className="grid gap-5 sm:grid-cols-2">

          {incidenciasFiltradas.map((incidencia) => (

            <section
              key={incidencia.id}
              className="flex flex-col rounded-xl border border-[#D5E2EF] bg-white p-5 shadow-sm sm:p-6"
            >

              <div className="flex flex-wrap items-center justify-between gap-3">

                <h2 className="text-xl font-bold text-primary">
                  {incidencia.codigo || `INC-${incidencia.id}`}
                </h2>

                <span
                  className={`rounded-full px-3 py-1 text-xs font-bold ${
                    incidencia.estado === 'reportada'
                      ? 'bg-amber-100 text-amber-800'
                      : incidencia.estado === 'en_reparacion'
                        ? 'bg-blue-100 text-blue-800'
                        : 'bg-green-100 text-green-800'
                  }`}
                >
                  {incidencia.estado === 'reportada'
                    ? 'Reportada'
                    : incidencia.estado === 'en_reparacion'
                      ? 'En reparación'
                      : 'Resuelta'}
                </span>

              </div>

              {/* Información de la incidencia */}

              <div className="mt-4 flex-1 space-y-3 text-slate-700">

                <p>
                  <strong>Máquina:</strong>{' '}
                  {incidencia.codigo_maquina}
                </p>

                <div className="rounded-lg bg-slate-50 p-4">

                  <p className="text-xs font-bold uppercase text-slate-500">
                    Descripción de la incidencia
                  </p>

                  <p className="mt-2">
                    {incidencia.descripcion}
                  </p>

                </div>

                <p>
                  <strong>Turno:</strong>{' '}
                  {incidencia.turno}
                </p>

                <p className="text-sm text-slate-600">
                  <strong>Fecha:</strong>{' '}
                  {new Date(incidencia.fecha_hora).toLocaleString('es-AR')}
                </p>

                {incidencia.fecha_cierre && (

                  <p className="text-sm text-slate-600">
                    <strong>Fecha de cierre:</strong>{' '}
                    {new Date(incidencia.fecha_cierre).toLocaleString('es-AR')}
                  </p>

                )}

              </div>

              {/* Iniciar reparación */}

              {incidencia.estado === 'reportada' && (

                <button
                  type="button"
                  disabled={procesando !== null}
                  onClick={() => comenzarReparacion(incidencia.id)}
                  className="mt-5 min-h-12 w-full rounded-lg bg-primary px-5 py-3 font-bold text-white hover:bg-[#004B76] disabled:cursor-not-allowed disabled:bg-slate-400"
                >
                  {procesando === incidencia.id
                    ? 'Procesando...'
                    : 'Iniciar reparación'}
                </button>

              )}

              {/* LD-05: Registrar informe de resolución */}

              {incidencia.estado === 'en_reparacion' && (

                <div className="mt-5 space-y-3 border-t border-slate-200 pt-4">

                  <label
                    htmlFor={`informe-${incidencia.id}`}
                    className="block font-semibold text-slate-800"
                  >
                    Informe de resolución
                  </label>

                  <p className="text-sm text-slate-500">
                    Describí los trabajos realizados para solucionar
                    la incidencia.
                  </p>

                  <textarea
                    id={`informe-${incidencia.id}`}
                    rows={4}
                    value={descripciones[incidencia.id] || ''}
                    disabled={procesando !== null}
                    onChange={(evento) =>
                      setDescripciones((anteriores) => ({
                        ...anteriores,
                        [incidencia.id]: evento.target.value
                      }))
                    }
                    placeholder="Describí la solución aplicada..."
                    className="w-full resize-y rounded-lg border border-slate-300 bg-slate-50 p-3 text-slate-700 focus-visible:outline-2 focus-visible:outline-primary"
                  />

                  <p className="text-xs text-slate-500">
                    Mínimo 5 caracteres.
                  </p>

                  <button
                    type="button"
                    disabled={
                      procesando !== null ||
                      (descripciones[incidencia.id] || '').trim().length < 5
                    }
                    onClick={() => finalizarReparacion(incidencia.id)}
                    className="min-h-12 w-full rounded-lg bg-green-700 px-5 py-3 font-bold text-white hover:bg-green-800 disabled:cursor-not-allowed disabled:bg-slate-400"
                  >
                    {procesando === incidencia.id
                      ? 'Procesando...'
                      : 'Finalizar reparación'}
                  </button>

                </div>

              )}

              {/* LD-05: Consultar informe almacenado */}

              {incidencia.estado === 'resuelta' && (

                <div className="mt-5 space-y-3 border-t border-slate-200 pt-4">

                  {informes[incidencia.id] && (

                    <div className="space-y-3 rounded-lg border border-green-200 bg-green-50 p-4">

                      <h3 className="font-bold text-green-800">
                        Informe de resolución
                      </h3>

                      <p className="whitespace-pre-wrap text-slate-700">
                        {informes[incidencia.id].descripcion}
                      </p>

                      <div className="space-y-1 border-t border-green-200 pt-3 text-sm text-slate-600">

                        <p>
                          <strong>Informe:</strong>{' '}
                          #{informes[incidencia.id].id}
                        </p>

                        <p>
                          <strong>Reparación:</strong>{' '}
                          #{informes[incidencia.id].reparacion_id}
                        </p>

                        <p>
                          <strong>Usuario responsable:</strong>{' '}
                          #{informes[incidencia.id].usuario_id}
                        </p>

                        <p>
                          <strong>Fecha de resolución:</strong>{' '}
                          {new Date(
                            informes[incidencia.id].fecha_hora
                          ).toLocaleString('es-AR')}
                        </p>

                      </div>

                    </div>

                  )}

                  <button
                    type="button"
                    disabled={consultandoInforme !== null}
                    onClick={() =>
                      informes[incidencia.id]
                        ? ocultarInforme(incidencia.id)
                        : consultarInforme(incidencia.id)
                    }
                    className="min-h-12 w-full rounded-lg border border-primary bg-white px-5 py-3 font-semibold text-primary hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    {consultandoInforme === incidencia.id
                      ? 'Consultando...'
                      : informes[incidencia.id]
                        ? 'Ocultar informe de resolución'
                        : 'Ver informe de resolución'}
                  </button>

                </div>

              )}

            </section>

          ))}

        </div>

      </div>

    </main>
  )
}
