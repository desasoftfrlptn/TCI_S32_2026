
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ScanLine } from 'lucide-react'
import { obtenerToken } from '../services/authApi'
import { obtenerMaquina, type Maquina } from '../services/maquinasApi'
import EscanerQR from '../components/EscanerQR'
import SelectorCatalogo from '../components/SelectorCatalogo'
import {
  listarMaquinas,
  listarRepuestosMaquina,
  type OpcionCatalogo,
} from '../services/repuestosApi'

type Turno = 'mañana' | 'tarde' | 'noche'

type NuevaIncidencia = {
  codigo_maquina: string
  descripcion: string
  turno: Turno
  codigos_repuestos: string[]
}

type Incidencia = {
  id: number
  codigo: string | null
  codigo_maquina: string
  descripcion: string
  estado: string
  turno: Turno
  fotos: string[]
  fecha_hora: string
}

type ErrorApi = {
  detail?: string | Array<{ msg?: string }>
  mensaje?: string
}

const API_URL =
  import.meta.env.VITE_API_URL ?? 'http://localhost:8001'

function obtenerMensajeError(
  datos: ErrorApi,
  mensaje: string
): string {
  if (typeof datos.detail === 'string') {
    return datos.detail
  }

  if (Array.isArray(datos.detail)) {
    return datos.detail
      .map((error) => error.msg ?? 'Error de validación')
      .join('. ')
  }

  return datos.mensaje ?? mensaje
}

function VistaPreviaFoto({ foto }: { foto: File }) {
  const [url, setUrl] = useState('')

  useEffect(() => {
    const temporal = URL.createObjectURL(foto)
    setUrl(temporal)
    return () => URL.revokeObjectURL(temporal)
  }, [foto])

  return url ? (
    <img src={url} alt={foto.name} className="h-20 w-20 shrink-0 rounded-lg object-cover" />
  ) : null
}

export default function ReportarIncidencia() {
  const [parametros] = useSearchParams()
  const codigoInicial = parametros.get('maquina')?.trim() ?? ''
  return <FormularioIncidencia key={codigoInicial} codigoInicial={codigoInicial} />
}

function FormularioIncidencia({ codigoInicial }: { codigoInicial: string }) {
  const consultaActual = useRef(0)
  const [codigoMaquina, setCodigoMaquina] = useState(codigoInicial)
  const [descripcion, setDescripcion] = useState('')
  const [turno, setTurno] = useState<Turno>('mañana')
  const [maquina, setMaquina] = useState<Maquina | null>(null)
  const [fotos, setFotos] = useState<File[]>([])

  const [maquinas, setMaquinas] = useState<OpcionCatalogo[]>([])
  const [repuestos, setRepuestos] = useState<OpcionCatalogo[]>([])
  const [repuestosSeleccionados, setRepuestosSeleccionados] = useState<string[]>([])
  const [cargandoMaquinas, setCargandoMaquinas] = useState(true)

  const [consultando, setConsultando] = useState(Boolean(codigoInicial))
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')
  const [resultado, setResultado] = useState<Incidencia | null>(null)

  // Control de la cámara para escanear QR.
  const [mostrarEscaner, setMostrarEscaner] = useState(false)

  // Cargar el catálogo de máquinas.
useEffect(() => {
  listarMaquinas()
    .then(setMaquinas)
    .catch((fallo: unknown) => {
      setError(
        fallo instanceof Error
          ? fallo.message
          : 'No se pudieron cargar las máquinas.'
      )
    })
    .finally(() => setCargandoMaquinas(false))
}, [])

  const cargarMaquina = useCallback((codigo: string) => {
    const consulta = ++consultaActual.current
    if (!codigo) return

    Promise.all([obtenerMaquina(codigo), listarRepuestosMaquina(codigo)])
      .then(([datos, asociados]) => {
        if (consulta !== consultaActual.current) return
        setMaquina(datos)
        setRepuestos(asociados)
      })
      .catch((fallo: unknown) => {
        if (consulta === consultaActual.current) {
          setError(fallo instanceof Error ? fallo.message : 'No se pudo identificar la máquina.')
        }
      })
      .finally(() => {
        if (consulta === consultaActual.current) setConsultando(false)
      })
  }, [])

  useEffect(() => {
    if (codigoInicial) void cargarMaquina(codigoInicial)
    return () => { consultaActual.current += 1 }
  }, [codigoInicial, cargarMaquina])

  const consultarMaquina = useCallback((codigoSeleccionado: string) => {
    const codigo = codigoSeleccionado.trim()
    setCodigoMaquina(codigo)
    setMaquina(null)
    setRepuestos([])
    setRepuestosSeleccionados([])
    setResultado(null)
    setError('')
    setConsultando(Boolean(codigo))
    void cargarMaquina(codigo)
  }, [cargarMaquina])

  const manejarQRDetectado = useCallback((codigo: string) => {
    setMostrarEscaner(false)
    void consultarMaquina(codigo)
  }, [consultarMaquina])

  // Seleccionar hasta tres fotografías de la incidencia.
  function seleccionarFotos(archivos: FileList | null) {
    if (!archivos) return

    const seleccionadas = Array.from(archivos)

    if (seleccionadas.length > 3) {
      setError('Podés seleccionar hasta 3 fotografías.')
      setFotos([])
      return
    }

    if (seleccionadas.some((foto) => !['image/jpeg', 'image/png', 'image/webp'].includes(foto.type))) {
      setError('Solo se permiten imágenes JPG, PNG y WEBP.')
      setFotos([])
      return
    }

    if (seleccionadas.some((foto) => foto.size > 5 * 1024 * 1024 || foto.size === 0)) {
      setError('Cada fotografía debe pesar entre 1 byte y 5 MB.')
      setFotos([])
      return
    }

    setFotos(seleccionadas)
    setError('')
  }

  // Eliminar una fotografía seleccionada.
  function eliminarFoto(indice: number) {
    setFotos((anteriores) =>
      anteriores.filter((_, posicion) => posicion !== indice)
    )

    const inputFotos = document.getElementById(
      'fotos'
    ) as HTMLInputElement | null

    if (inputFotos) {
      inputFotos.value = ''
    }
  }

  // Registrar incidencia autenticada.
  async function reportarIncidencia(
    evento: FormEvent<HTMLFormElement>
  ) {
    evento.preventDefault()

    if (enviando) return

    if (!maquina || maquina.codigo !== codigoMaquina.trim()) {
      setError('Primero tenés que identificar la máquina.')
      return
    }

    if (descripcion.trim().length < 5) {
      setError('La descripción debe tener al menos 5 caracteres.')
      return
    }

    const nuevaIncidencia: NuevaIncidencia = {
      codigo_maquina: maquina.codigo,
      descripcion: descripcion.trim(),
      turno,
      codigos_repuestos: repuestosSeleccionados,
    }

    setEnviando(true)
    setError('')
    setResultado(null)

    try {
      const token = obtenerToken()

      if (!token) {
        throw new Error(
          'Tu sesión no está activa. Cerrá sesión y volvé a ingresar.'
        )
      }

      const formulario = new FormData()
      formulario.append('codigo_maquina', nuevaIncidencia.codigo_maquina)
      formulario.append('descripcion', nuevaIncidencia.descripcion)
      formulario.append('turno', nuevaIncidencia.turno)
      nuevaIncidencia.codigos_repuestos.forEach((codigo) => formulario.append('codigos_repuestos', codigo))
      fotos.forEach((foto) => formulario.append('fotos', foto))

      const respuesta = await fetch(
        `${API_URL}/api/incidencias/`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${token}`,
          },
          body: formulario,
        }
      )

      if (!respuesta.ok) {
        if (respuesta.status === 401) {
          throw new Error(
            'Tu sesión venció o no es válida. Cerrá sesión y volvé a ingresar.'
          )
        }

        if (respuesta.status === 403) {
          throw new Error(
            'Tu usuario no tiene permiso para reportar incidencias.'
          )
        }

        const datos: ErrorApi =
          await respuesta.json().catch(() => ({}))

        throw new Error(
          obtenerMensajeError(
            datos,
            'No se pudo registrar la incidencia.'
          )
        )
      }

      const datos: Incidencia = await respuesta.json()

      setResultado(datos)
      setDescripcion('')
      setFotos([])
      const inputFotos = document.getElementById('fotos') as HTMLInputElement | null
      if (inputFotos) inputFotos.value = ''
      setRepuestosSeleccionados([])
    } catch (errorDesconocido) {
      setError(
        errorDesconocido instanceof Error
          ? errorDesconocido.message
          : 'No se pudo conectar con el servidor.'
      )
    } finally {
      setEnviando(false)
    }
  }

  return (
    <main className="min-h-screen bg-surface px-3 py-6 text-on-surface sm:px-6 sm:py-8">
      <div className="mx-auto max-w-5xl space-y-5">

        {/* Encabezado */}
        <header className="rounded-xl border border-[#D5E2EF] border-l-4 border-l-primary bg-white p-5 shadow-sm sm:p-6">
          <p className="text-sm font-bold uppercase tracking-wide text-primary">
            Operaciones · Reporte de incidencias
          </p>

          <h1 className="mt-2 text-2xl font-bold text-on-surface sm:text-3xl">
            Reportar incidencia
          </h1>

          <p className="mt-2 text-base text-on-surface-variant">
            Identificá la máquina, describí la falla y registrá el reporte.
          </p>
        </header>

        <form
          onSubmit={reportarIncidencia}
          className="space-y-5"
        >
          <div className="grid items-start gap-5 lg:grid-cols-2">

            {/* Identificación de máquina */}
            <section className="rounded-xl border border-[#D5E2EF] bg-white p-5 shadow-sm sm:p-6">
              <h2 className="mb-5 text-lg font-bold text-on-surface">
                IDENTIFICACIÓN DE MÁQUINA
              </h2>

              <label
                htmlFor="maquina"
                className="mb-2 block text-base font-semibold"
              >
                Código de la máquina
              </label>

              <SelectorCatalogo
                opciones={maquinas}
                seleccionados={codigoMaquina ? [codigoMaquina] : []}
                onChange={(codigos) => {
                  void consultarMaquina(codigos[0] ?? '')
                }}
                disabled={enviando || consultando || cargandoMaquinas || mostrarEscaner}
                placeholder="Seleccionar máquina"
              />

              {/* Botón para abrir el lector QR */}
              <button
                type="button"
                onClick={() => setMostrarEscaner(true)}
                disabled={consultando || enviando || mostrarEscaner}
                className="mt-3 flex min-h-12 w-full items-center justify-center gap-2 rounded-lg border border-primary px-5 py-3 text-base font-bold text-primary hover:bg-surface-container disabled:cursor-not-allowed disabled:opacity-50"
              >
                <ScanLine size={22} />
                Escanear QR
              </button>

              {/* Cámara para identificar la máquina */}
              {mostrarEscaner && (
                <div className="mt-4">
                  <EscanerQR
                    onDetectar={manejarQRDetectado}
                    onCerrar={() => setMostrarEscaner(false)}
                  />
                </div>
              )}

              {/* Información recuperada del backend */}
              {maquina && (
                <div className="mt-5 rounded-xl border border-[#B8D7EB] bg-surface-container-low p-4 sm:p-5">
                  <p className="text-sm font-bold text-primary">
                    ✓ MÁQUINA IDENTIFICADA
                  </p>

                  <h3 className="mt-2 text-xl font-bold text-on-surface">
                    {maquina.nombre}
                  </h3>

                  <div className="mt-4 space-y-3 rounded-lg border border-[#D5E2EF] bg-white p-4">
                    <p>
                      <strong>Código:</strong> {maquina.codigo}
                    </p>

                    <p>
                      <strong>Nombre:</strong> {maquina.nombre}
                    </p>

                    <p>
                      <strong>Tag:</strong> {maquina.tag}
                    </p>

                    <p>
                      <strong>Línea:</strong> {maquina.linea || 'No informada'}
                    </p>

                    <p>
                      <strong>Área:</strong> {maquina.area || 'No informada'}
                    </p>

                    <p>
                      <strong>Estado:</strong> {maquina.estado || 'No informado'}
                    </p>
                  </div>
                </div>
              )}
              <div className="mt-5">
                <h3 className="mb-2 font-semibold">
                  Repuestos afectados (opcional)
                </h3>

                <SelectorCatalogo
                  opciones={repuestos}
                  seleccionados={repuestosSeleccionados}
                  onChange={setRepuestosSeleccionados}
                  multiple
                  disabled={!maquina || consultando || enviando}
                  placeholder="Seleccionar repuestos"
                />

                {maquina && repuestos.length === 0 && (
                  <p className="mt-2 text-sm text-slate-500">
                    Esta máquina no tiene repuestos asociados.
                  </p>
                )}
              </div>
            </section>

            {/* Descripción de la falla */}
            <section className="rounded-xl border border-[#D5E2EF] bg-white p-5 shadow-sm sm:p-6">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold text-on-surface">
                  DESCRIPCIÓN DE LA FALLA
                </h2>

                <span className="text-sm font-medium text-on-surface-variant">
                  {descripcion.length} / 250
                </span>
              </div>

              <label
                htmlFor="descripcion"
                className="mb-2 block text-base font-semibold"
              >
                ¿Qué problema detectaste?
              </label>

              <textarea
                id="descripcion"
                value={descripcion}
                onChange={(evento) =>
                  setDescripcion(evento.target.value)
                }
                minLength={5}
                maxLength={250}
                disabled={enviando}
                placeholder="Ejemplo: La máquina se detuvo durante el envasado..."
                className="min-h-36 w-full rounded-lg border border-outline bg-surface-container-low px-4 py-3 text-base text-on-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:opacity-60"
                required
              />

              <p className="mt-2 text-sm text-on-surface-variant">
                Usá al menos 5 caracteres para describir la falla.
              </p>

              <label
                htmlFor="turno"
                className="mb-2 mt-5 block text-base font-semibold"
              >
                Turno de trabajo
              </label>

              <select
                id="turno"
                value={turno}
                onChange={(evento) =>
                  setTurno(evento.target.value as Turno)
                }
                disabled={enviando}
                className="min-h-12 w-full rounded-lg border border-outline bg-white px-4 py-3 text-base text-on-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:opacity-60"
                required
              >
                <option value="mañana">Mañana</option>
                <option value="tarde">Tarde</option>
                <option value="noche">Noche</option>
              </select>
            </section>
          </div>

          {/* Registro fotográfico */}
          <section className="rounded-xl border border-[#D5E2EF] bg-white p-5 shadow-sm sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-bold text-on-surface">
                REGISTRO FOTOGRÁFICO
              </h2>

              <span className="text-sm font-semibold text-on-surface-variant">
                Opcional · hasta 3
              </span>
            </div>

            <p className="mt-3 rounded-lg border border-[#D5E2EF] bg-surface-container-low p-3 text-sm text-on-surface-variant">
              Adjuntá hasta 3 fotografías JPG, PNG o WEBP de hasta 5 MB cada una. Se guardarán con la incidencia.
            </p>

            <label
              htmlFor="fotos"
              className="mb-2 mt-4 block text-base font-semibold"
            >
              Seleccionar fotografías
            </label>

            <input
              id="fotos"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              disabled={enviando}
              onChange={(evento) => {
                if (
                  evento.target.files &&
                  evento.target.files.length > 3
                ) {
                  setError('Podés seleccionar hasta 3 fotografías.')
                  setFotos([])
                  evento.target.value = ''
                  return
                }

                seleccionarFotos(evento.target.files)
                evento.target.value = ''
              }}
              className="min-h-12 w-full rounded-lg border border-outline bg-white p-3 text-base text-on-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            />

            {fotos.map((foto, indice) => (
              <div
                key={`${foto.name}-${indice}`}
                className="mt-2 flex items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white p-3"
              >
                <VistaPreviaFoto foto={foto} />
                <span className="min-w-0 flex-1 break-all text-sm">
                  {foto.name}
                </span>

                <button
                  type="button"
                  onClick={() => eliminarFoto(indice)}
                  disabled={enviando}
                  className="shrink-0 rounded-lg border border-red-300 px-3 py-2 text-sm font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
                >
                  Eliminar
                </button>
              </div>
            ))}
          </section>

          {/* Validaciones previas */}
          <section className="rounded-xl border border-[#B8D7EB] bg-surface-container-low p-5">
            <h2 className="font-bold text-primary">
              ANTES DE REGISTRAR
            </h2>

            <p className="mt-2 text-base text-on-surface-variant">
              Verificá el código de la máquina, la descripción y el turno.
              El sistema devolverá el identificador del reporte
              cuando se guarde.
            </p>
          </section>

          {error && (
            <div
              role="alert"
              className="rounded-lg border border-[#A61B1B] bg-[#FFF0EE] p-4 text-base font-medium text-[#A61B1B]"
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={
              enviando ||
              consultando ||
              !maquina ||
              maquina.codigo !== codigoMaquina.trim()
            }
            className="min-h-14 w-full rounded-lg bg-primary px-5 py-3 text-lg font-bold text-white shadow-sm hover:bg-[#004B76] disabled:cursor-not-allowed disabled:bg-slate-400"
          >
            {enviando
              ? 'Guardando incidencia...'
              : 'Reportar incidencia'}
          </button>
        </form>

        {/* Resultado del registro */}
        {resultado && (
          <section
            role="status"
            className="rounded-xl border border-[#A8D7BC] bg-[#E7F6ED] p-5 shadow-sm sm:p-6"
          >
            <h2 className="text-xl font-bold text-[#14633D]">
              ✓ Incidencia registrada correctamente
            </h2>

            <p className="mt-2 text-base text-[#14633D]">
              El reporte fue registrado. Estos son los datos
              confirmados por el servidor.
            </p>

            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <p>
                <strong>ID:</strong> {resultado.id}
              </p>

              {resultado.codigo && (
                <p>
                  <strong>Código:</strong> {resultado.codigo}
                </p>
              )}

              <p>
                <strong>Estado:</strong> {resultado.estado}
              </p>

              <p>
                <strong>Máquina:</strong> {resultado.codigo_maquina}
              </p>

              <p>
                <strong>Turno:</strong> {resultado.turno}
              </p>
              <p>
                <strong>Fotografías guardadas:</strong> {resultado.fotos.length}
              </p>

              <p>
                <strong>Fecha y hora:</strong>{' '}
                {new Date(resultado.fecha_hora).toLocaleString(
                  'es-AR',
                  {
                    dateStyle: 'short',
                    timeStyle: 'medium',
                  }
                )}
              </p>

              <p className="sm:col-span-2">
                <strong>Descripción:</strong> {resultado.descripcion}
              </p>
            </div>
          </section>
        )}
      </div>
    </main>
  )
}
