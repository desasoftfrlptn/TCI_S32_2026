import { useEffect, useState } from 'react'
import { obtenerToken } from '../services/authApi'
import type { Incidencia, InformeResolucion } from '../types/incidencias'
import {
  listarIncidencias,
  iniciarReparacion,
  actualizarEstadoIncidencia,
  obtenerInformeResolucion
} from '../services/incidenciasApi'
import { listarRepuestos, type OpcionCatalogo } from '../services/repuestosApi'

type IncidenciaConRepuestos = Incidencia & { codigos_repuestos?: string[] }

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8001'

function Fotografia({ id, nombre, indice }: { id: number; nombre: string; indice: number }) {
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  const [ampliada, setAmpliada] = useState(false)

  useEffect(() => {
    const controlador = new AbortController()
    let temporal = ''
    let activo = true
    setUrl('')
    setError('')
    async function cargar() {
      try {
        const token = obtenerToken()
        if (!token) throw new Error('Tu sesión no está activa.')
        const respuesta = await fetch(
          `${API_URL}/api/incidencias/${id}/fotos/${encodeURIComponent(nombre)}`,
          { headers: { Authorization: `Bearer ${token}` }, signal: controlador.signal }
        )
        if (!respuesta.ok) throw new Error(`No se pudo recuperar la fotografía (${respuesta.status}).`)
        const imagen = await respuesta.blob()
        if (!activo) return
        temporal = URL.createObjectURL(imagen)
        setUrl(temporal)
      } catch (e) {
        if (activo) setError(e instanceof Error ? e.message : 'No se pudo cargar la imagen.')
      }
    }
    void cargar()
    return () => {
      activo = false
      controlador.abort()
      if (temporal) URL.revokeObjectURL(temporal)
    }
  }, [id, nombre])

  if (error) return <p role="alert" className="text-sm text-red-700">{error}</p>
  if (!url) return <p className="text-sm text-slate-500">Cargando fotografía...</p>

  return (
    <div>
      <button type="button" onClick={() => setAmpliada(!ampliada)}
        aria-expanded={ampliada}
        className="w-full rounded-lg border border-slate-200 p-1 focus-visible:outline-2 focus-visible:outline-primary">
        <img src={url} alt={`Fotografía ${indice + 1} de la incidencia ${id}`}
          className={`w-full rounded-md object-contain ${ampliada ? 'max-h-[70vh]' : 'h-32'}`}
          onError={() => setError('No se pudo visualizar la fotografía.')} />
        <span className="block py-1 text-xs text-primary">{ampliada ? 'Reducir imagen' : 'Ampliar imagen'}</span>
      </button>
    </div>
  )
}

function RegistroFotografico({ incidencia }: { incidencia: Incidencia }) {
  const [visible, setVisible] = useState(false)
  const fotos = incidencia.fotos ?? []
  return (
    <section className="rounded-lg border border-slate-200 p-4">
      <p className="text-xs font-bold uppercase text-slate-500">Registro fotográfico</p>
      <p className="mt-2 text-sm">{fotos.length === 0 ? 'Sin fotografías adjuntas.' : `${fotos.length} ${fotos.length === 1 ? 'fotografía' : 'fotografías'}`}</p>
      {fotos.length > 0 && (
        <>
          <button type="button" aria-expanded={visible} onClick={() => setVisible(!visible)}
            className="mt-3 rounded-lg border border-primary px-3 py-2 text-sm font-semibold text-primary hover:bg-slate-50">
            {visible ? 'Ocultar fotografías' : 'Ver fotografías'}
          </button>
          {visible && <div className="mt-3 space-y-3">
            {fotos.map((nombre, indice) => <Fotografia key={`${nombre}-${indice}`} id={incidencia.id} nombre={nombre} indice={indice} />)}
          </div>}
        </>
      )}
    </section>
  )
}

export default function GestionarIncidencias() {
  const [incidencias, setIncidencias] = useState<IncidenciaConRepuestos[]>([])
  const [repuestos, setRepuestos] = useState<OpcionCatalogo[]>([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [procesando, setProcesando] = useState<number | null>(null)
  const [busqueda, setBusqueda] = useState('')
  const [descripciones, setDescripciones] = useState<Record<number, string>>({})
  const [informes, setInformes] = useState<Record<number, InformeResolucion>>({})
  const [consultandoInforme, setConsultandoInforme] = useState<number | null>(null)

  // Consultar las incidencias al ingresar a la pantalla.
  useEffect(() => {
    listarIncidencias()
      .then(setIncidencias)
      .catch((error) => setError(error.message))
      .finally(() => setCargando(false))
  }, [])

  // Consultar los nombres de los repuestos del catálogo.
  useEffect(() => {
    let vigente = true
    listarRepuestos()
      .then((datos) => { if (vigente) setRepuestos(datos) })
      .catch(() => { if (vigente) setRepuestos([]) })
    return () => { vigente = false }
  }, [])

  // Iniciar la reparación de una incidencia.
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

  async function finalizarReparacion(id: number) {
    const descripcion = (descripciones[id] || '').trim()
    if (descripcion.length < 5) return
    setError('')
    setMensaje('')
    setProcesando(id)
    try {
      const actualizada = await actualizarEstadoIncidencia(id, {
        estado: 'resuelta',
        informe_resolucion: descripcion
      })
      setIncidencias(anteriores => anteriores.map(i => i.id === id ? actualizada : i))
      setDescripciones(anteriores => ({ ...anteriores, [id]: '' }))
      setMensaje('Reparación finalizada correctamente.')
    } catch (error) {
      setError(error instanceof Error ? error.message : 'No se pudo finalizar la reparación.')
    } finally {
      setProcesando(null)
    }
  }

  async function consultarInforme(id: number) {
    setError('')
    setConsultandoInforme(id)
    try {
      const informe = await obtenerInformeResolucion(id)
      setInformes(anteriores => ({ ...anteriores, [id]: informe }))
    } catch (error) {
      setError(error instanceof Error ? error.message : 'No se pudo consultar el informe.')
    } finally {
      setConsultandoInforme(null)
    }
  }

  function ocultarInforme(id: number) {
    setInformes(anteriores => {
      const copia = { ...anteriores }
      delete copia[id]
      return copia
    })
  }

  // Normalizar el texto para buscar sin distinguir mayúsculas ni tildes.
  function normalizarTexto(texto: string) {
    return texto
      .toLowerCase()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .trim()
  }

  // Filtrar las incidencias según el texto ingresado.
  const incidenciasFiltradas = incidencias.filter((incidencia) => {
    const texto = normalizarTexto(busqueda)

    return [
      incidencia.codigo || `INC-${incidencia.id}`,
      incidencia.codigo_maquina,
      incidencia.descripcion,
      incidencia.turno,
      incidencia.estado.replaceAll('_', ' '),
      ...(incidencia.codigos_repuestos ?? []).flatMap((codigo) => [
        codigo,
        repuestos.find((repuesto) => repuesto.codigo === codigo)?.nombre ?? ''
      ])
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
              placeholder="Buscar por código, máquina, repuesto, descripción, turno o estado..."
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

        {/* No hay incidencias registradas */}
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

                {/* Estado de la incidencia */}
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

                <RegistroFotografico incidencia={incidencia} />
                <div>
                  <p className="font-semibold">Repuestos afectados</p>
                  {incidencia.codigos_repuestos?.length ? (
                    <ul className="mt-2 space-y-2">
                      {incidencia.codigos_repuestos.map((codigo) => (
                        <li key={codigo} className="rounded-lg bg-slate-50 p-3">
                          <p className="break-words font-bold">{codigo}</p>
                          <p className="break-words text-sm text-slate-600">
                            {repuestos.find((repuesto) => repuesto.codigo === codigo)?.nombre ?? 'Nombre no disponible'}
                          </p>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-1 text-sm text-slate-500">Sin repuestos afectados registrados.</p>
                  )}
                </div>

                <p>
                  <strong>Turno:</strong>{' '}
                  {incidencia.turno}
                </p>

                <p className="text-sm text-slate-600">
                  <strong>Fecha:</strong>{' '}
                  {new Date(incidencia.fecha_hora).toLocaleString('es-AR')}
                </p>

                {/* Mostrar la fecha de cierre si existe */}
                {incidencia.fecha_cierre && (
                  <p className="text-sm text-slate-600">
                    <strong>Fecha de cierre:</strong>{' '}
                    {new Date(incidencia.fecha_cierre).toLocaleString('es-AR')}
                  </p>
                )}

              </div>

              {/* Botón para iniciar la reparación */}
              {incidencia.estado === 'reportada' && (
                <button
                  type="button"
                  disabled={procesando !== null}
                  onClick={() => comenzarReparacion(incidencia.id)}
                  className="mt-5 min-h-12 w-full rounded-lg bg-primary px-5 py-3 font-bold text-white hover:bg-[#004B76] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:bg-slate-400"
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
