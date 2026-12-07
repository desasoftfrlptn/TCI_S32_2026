
import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import SelectorCatalogo from '../components/SelectorCatalogo'
import {
  avisoError,
  boton,
  botonSecundario,
  campo,
  tarjeta,
} from '../components/estilosReservas'
import {
  listarMaquinas,
  listarRepuestos,
  listarRepuestosMaquina,
  registrarMaquina,
  actualizarAsociaciones,
  type Maquina,
  type RepuestoCatalogo,
  type RepuestoNuevo,
} from '../services/maquinasApi'

const maquinaVacia = {
  codigo: '',
  nombre: '',
  tag: '',
  tipo: '',
  linea: '',
  area: '',
  estado: '',
}

const repuestoVacio = {
  codigo: '',
  nombre: '',
  descripcion: '',
  umbral_minimo: 0,
}

export default function GestionarMaquinas() {
  const [modo, setModo] = useState<'registrar' | 'asociar'>('registrar')
  const [maquinas, setMaquinas] = useState<Maquina[]>([])
  const [repuestos, setRepuestos] = useState<RepuestoCatalogo[]>([])
  const [maquina, setMaquina] = useState(maquinaVacia)
  const [codigoMaquina, setCodigoMaquina] = useState('')
  const [existentes, setExistentes] = useState<string[]>([])
  const [asociados, setAsociados] = useState<RepuestoCatalogo[]>([])
  const [nuevos, setNuevos] = useState<RepuestoNuevo[]>([])
  const [nuevoRepuesto, setNuevoRepuesto] = useState(repuestoVacio)
  const [cargando, setCargando] = useState(true)
  const [consultando, setConsultando] = useState(false)
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  const [exito, setExito] = useState('')
  const [fichaGuardada, setFichaGuardada] = useState('')

  // Consultar las máquinas y los repuestos existentes.
  useEffect(() => {
    let vigente = true

    Promise.all([listarMaquinas(), listarRepuestos()])
      .then(([datosMaquinas, datosRepuestos]) => {
        if (vigente) {
          setMaquinas(datosMaquinas)
          setRepuestos(datosRepuestos)
        }
      })
      .catch((error: unknown) => {
        if (vigente) {
          setError(
            error instanceof Error
              ? error.message
              : 'No se pudo cargar el catálogo.',
          )
        }
      })
      .finally(() => {
        if (vigente) setCargando(false)
      })

    return () => { vigente = false }
  }, [])

  // Limpiar los datos del formulario.
  function limpiarFormulario() {
    setMaquina(maquinaVacia)
    setCodigoMaquina('')
    setExistentes([])
    setAsociados([])
    setNuevos([])
    setNuevoRepuesto(repuestoVacio)
  }

  // Cambiar entre el registro y la gestión de asociaciones.
  function cambiarModo(nuevoModo: 'registrar' | 'asociar') {
    setModo(nuevoModo)
    limpiarFormulario()
    setError('')
    setExito('')
    setFichaGuardada('')
  }

  // Consultar los repuestos asociados a la máquina seleccionada.
  async function seleccionarMaquina(codigo: string) {
    setCodigoMaquina('')
    setExistentes([])
    setAsociados([])
    setNuevos([])
    setNuevoRepuesto(repuestoVacio)
    setError('')
    setExito('')
    setFichaGuardada('')

    if (!codigo) return

    try {
      setConsultando(true)

      const asociados = await listarRepuestosMaquina(codigo)

      setAsociados(asociados)
      setCodigoMaquina(codigo)
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'No se pudieron consultar los repuestos asociados.',
      )
    } finally {
      setConsultando(false)
    }
  }

  // Agregar un repuesto nuevo a la lista pendiente de registro.
  function agregarRepuesto() {
    setError('')
    setExito('')

    const codigo = nuevoRepuesto.codigo.trim()
    const nombre = nuevoRepuesto.nombre.trim()

    if (!codigo || !nombre) {
      setError('Completá el código y el nombre del repuesto.')
      return
    }

    if (
      !Number.isInteger(nuevoRepuesto.umbral_minimo) ||
      nuevoRepuesto.umbral_minimo < 0 ||
      nuevoRepuesto.umbral_minimo > 2147483647
    ) {
      setError('El stock mínimo debe ser un número entero entre 0 y 2147483647.')
      return
    }

    if (repuestos.some((repuesto) => repuesto.codigo === codigo)) {
      setError('El código ya existe. Seleccioná el repuesto desde el catálogo.')
      return
    }

    if (nuevos.some((repuesto) => repuesto.codigo === codigo)) {
      setError('El repuesto ya fue agregado.')
      return
    }

    setNuevos([
      ...nuevos,
      {
        codigo,
        nombre,
        descripcion: nuevoRepuesto.descripcion.trim(),
        umbral_minimo: nuevoRepuesto.umbral_minimo,
      },
    ])

    setNuevoRepuesto(repuestoVacio)
  }

  // Quitar un repuesto nuevo antes de guardar.
  function quitarRepuesto(codigo: string) {
    setNuevos((items) =>
      items.filter((repuesto) => repuesto.codigo !== codigo),
    )
  }

  // Registrar la máquina o actualizar sus asociaciones.
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()

    if (guardando || consultando || cargando) return

    setError('')
    setExito('')
    setFichaGuardada('')

    if (
      modo === 'registrar' &&
      (!maquina.codigo.trim() ||
        !maquina.nombre.trim() ||
        !maquina.tag.trim() ||
        !maquina.tipo.trim())
    ) {
      setError('Completá el código, el nombre, el tipo y el TAG del ejemplar.')
      return
    }

    if (modo === 'asociar' && !codigoMaquina) {
      setError('Seleccioná una máquina.')
      return
    }

    if (modo === 'registrar' && !/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(maquina.codigo.trim())) {
      setError('El código debe comenzar con una letra o un número y solo puede incluir letras, números, guiones y guiones bajos.')
      return
    }

    if (nuevoRepuesto.codigo.trim() || nuevoRepuesto.nombre.trim() ||
        nuevoRepuesto.descripcion.trim() || nuevoRepuesto.umbral_minimo !== 0) {
      setError('Agregá el repuesto nuevo a la lista antes de guardar.')
      return
    }

    try {
      setGuardando(true)

      const asociaciones = {
        repuestos_existentes: existentes,
        repuestos_nuevos: nuevos,
      }

      if (modo === 'registrar') {
        const creada = await registrarMaquina({
          codigo: maquina.codigo.trim(),
          nombre: maquina.nombre.trim(),
          tag: maquina.tag.trim(),
          tipo: maquina.tipo.trim(),
          linea: maquina.linea.trim() || null,
          area: maquina.area.trim() || null,
          estado: maquina.estado.trim() || null,
          ...asociaciones,
        })

        setExito('Máquina registrada correctamente.')
        setFichaGuardada(creada.codigo)
      } else {
        await actualizarAsociaciones(codigoMaquina, asociaciones)

        setExito('Asociaciones actualizadas correctamente.')
        setFichaGuardada(codigoMaquina)
      }

      limpiarFormulario()

      try {
        const [datosMaquinas, datosRepuestos] = await Promise.all([
          listarMaquinas(),
          listarRepuestos(),
        ])

        setMaquinas(datosMaquinas)
        setRepuestos(datosRepuestos)
      } catch {
        setError('Los cambios se guardaron, pero no se pudo actualizar el catálogo. Recargá la pantalla.')
      }

    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'No se pudo completar la operación.',
      )
    } finally {
      setGuardando(false)
    }
  }

  const bloqueado = cargando || consultando || guardando

  const puedeAsociar =
    modo === 'registrar' || Boolean(codigoMaquina)

  const maquinaSeleccionada = maquinas.find(
    (item) => item.codigo === codigoMaquina,
  )

  return (
    <main className="min-h-screen bg-surface px-3 py-6 text-on-surface sm:px-6 sm:py-8">
      <div className="mx-auto max-w-5xl space-y-5">

        <header className={tarjeta}>
          <h1 className="text-2xl font-bold sm:text-3xl">
            Gestionar máquinas
          </h1>

          <p className="mt-2 text-on-surface-variant">
            Registrá máquinas y administrá sus repuestos compatibles.
          </p>
          <Link to="/maquinaria" className="mt-3 inline-block font-semibold text-primary underline">Ver catálogo de maquinaria</Link>
        </header>

        {error && (
          <p role="alert" className={avisoError}>
            {error}
          </p>
        )}

        {exito && (
          <div className="rounded-lg border border-green-300 bg-green-50 p-4 text-green-900">
            <p role="status" className="font-semibold">{exito}</p>
            {fichaGuardada && (
              <Link className="mt-2 inline-block underline" to={`/maquinas/${encodeURIComponent(fichaGuardada)}`}>
                Ver ficha y QR de {fichaGuardada}
              </Link>
            )}
          </div>
        )}

        {cargando && (
          <p role="status">Cargando máquinas y repuestos...</p>
        )}

        {/* Selección de la operación */}
        <div className="grid gap-3 sm:grid-cols-2">
          <button
            type="button"
            className={modo === 'registrar' ? boton : botonSecundario}
            aria-pressed={modo === 'registrar'}
            disabled={bloqueado}
            onClick={() => cambiarModo('registrar')}
          >
            Registrar máquina
          </button>

          <button
            type="button"
            className={modo === 'asociar' ? boton : botonSecundario}
            aria-pressed={modo === 'asociar'}
            disabled={bloqueado}
            onClick={() => cambiarModo('asociar')}
          >
            Gestionar asociaciones
          </button>
        </div>

        <form className="space-y-5" onSubmit={guardar}>

          {/* Datos de la máquina */}
          {modo === 'registrar' ? (
            <section className={`${tarjeta} space-y-4`}>
              <h2 className="text-lg font-bold">
                DATOS DE LA MÁQUINA
              </h2>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="maquina-codigo" className="mb-2 block font-semibold">
                    Código
                  </label>
                  <input
                    id="maquina-codigo"
                    className={campo}
                    required
                    maxLength={80}
                    disabled={bloqueado}
                    value={maquina.codigo}
                    onChange={(evento) =>
                      setMaquina({ ...maquina, codigo: evento.target.value })
                    }
                    placeholder="Ejemplo: MAQ-005"
                  />
                </div>

                <div>
                  <label htmlFor="maquina-tag" className="mb-2 block font-semibold">
                    TAG del ejemplar
                  </label>
                  <input
                    id="maquina-tag"
                    className={campo}
                    required
                    disabled={bloqueado}
                    value={maquina.tag}
                    onChange={(evento) =>
                      setMaquina({ ...maquina, tag: evento.target.value })
                    }
                    placeholder="Ejemplo: M-005"
                  />
                </div>

                <div className="sm:col-span-2">
                  <label htmlFor="maquina-nombre" className="mb-2 block font-semibold">
                    Nombre
                  </label>
                  <input
                    id="maquina-nombre"
                    className={campo}
                    required
                    disabled={bloqueado}
                    value={maquina.nombre}
                    onChange={(evento) =>
                      setMaquina({ ...maquina, nombre: evento.target.value })
                    }
                    placeholder="Nombre de la máquina"
                  />
                </div>

                <div>
                  <label htmlFor="maquina-linea" className="mb-2 block font-semibold">
                    Línea
                  </label>
                  <input
                    id="maquina-linea"
                    className={campo}
                    disabled={bloqueado}
                    value={maquina.linea}
                    onChange={(evento) =>
                      setMaquina({ ...maquina, linea: evento.target.value })
                    }
                    placeholder="Ejemplo: Línea 2"
                  />
                </div>

                <div>
                  <label htmlFor="maquina-area" className="mb-2 block font-semibold">
                    Área
                  </label>
                  <input
                    id="maquina-area"
                    className={campo}
                    disabled={bloqueado}
                    value={maquina.area}
                    onChange={(evento) =>
                      setMaquina({ ...maquina, area: evento.target.value })
                    }
                    placeholder="Ejemplo: Producción"
                  />
                </div>

                <div>
                  <label htmlFor="maquina-estado" className="mb-2 block font-semibold">
                    Estado
                  </label>
                  <input
                    id="maquina-estado"
                    className={campo}
                    disabled={bloqueado}
                    value={maquina.estado}
                    onChange={(evento) =>
                      setMaquina({ ...maquina, estado: evento.target.value })
                    }
                    placeholder="Ejemplo: Operativa"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="maquina-tipo" className="mb-2 block font-semibold">Tipo</label>
                <input
                  id="maquina-tipo"
                  className={campo}
                  required
                  disabled={bloqueado}
                  value={maquina.tipo}
                  onChange={(evento) => setMaquina({ ...maquina, tipo: evento.target.value })}
                  placeholder="Ejemplo: Envasadora"
                />
              </div>
            </section>
          ) : (
            <section className={`${tarjeta} space-y-4`}>
              <h2 className="text-lg font-bold">
                SELECCIONAR MÁQUINA
              </h2>

              <SelectorCatalogo
                opciones={maquinas}
                seleccionados={codigoMaquina ? [codigoMaquina] : []}
                onChange={(codigos) =>
                  void seleccionarMaquina(codigos[0] ?? '')
                }
                disabled={bloqueado}
                placeholder="Seleccionar una máquina"
              />

              {consultando && (
                <p role="status">Consultando asociaciones...</p>
              )}

              {!cargando && maquinas.length === 0 && (
                <p>No hay máquinas registradas.</p>
              )}

              {maquinaSeleccionada && (
                <div className="rounded-lg bg-surface-container-low p-4">
                  <p className="font-bold">{maquinaSeleccionada.codigo}</p>
                  <p className="text-sm text-on-surface-variant">
                    {maquinaSeleccionada.nombre}
                  </p>
                  <p className="mt-2 text-sm">
                    TAG: {maquinaSeleccionada.tag}
                  </p>
                </div>
              )}
            </section>
          )}

          {/* Asociación de repuestos existentes */}
          <section className={`${tarjeta} space-y-4`}>
            <h2 className="text-lg font-bold">
              REPUESTOS EXISTENTES
            </h2>

            <p className="text-sm text-on-surface-variant">
              Seleccioná los repuestos compatibles con la máquina.
            </p>

            <SelectorCatalogo
              opciones={repuestos.filter((repuesto) => !asociados.some((asociado) => asociado.codigo === repuesto.codigo))}
              seleccionados={existentes}
              onChange={setExistentes}
              multiple
              disabled={bloqueado || !puedeAsociar}
              placeholder="Buscar repuestos por código o nombre"
            />

            <p className="text-sm text-on-surface-variant">
              {existentes.length} repuestos existentes seleccionados.
            </p>

            {asociados.length > 0 && (
              <div>
                <h3 className="font-semibold">Repuestos ya asociados</h3>
                <ul className="mt-2 list-inside list-disc text-sm text-on-surface-variant">
                  {asociados.map((repuesto) => <li key={repuesto.codigo}>{repuesto.codigo} · {repuesto.nombre}</li>)}
                </ul>
              </div>
            )}
          </section>

          {/* Creación de repuestos nuevos */}
          <section className={`${tarjeta} space-y-4`}>
            <h2 className="text-lg font-bold">
              REPUESTOS NUEVOS
            </h2>

            <p className="text-sm text-on-surface-variant">
              Los repuestos nuevos se registrarán con stock físico y reservado igual a cero.
            </p>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="repuesto-codigo" className="mb-2 block font-semibold">
                  Código del repuesto
                </label>
                <input
                  id="repuesto-codigo"
                  className={campo}
                  disabled={bloqueado || !puedeAsociar}
                  value={nuevoRepuesto.codigo}
                  onChange={(evento) =>
                    setNuevoRepuesto({
                      ...nuevoRepuesto,
                      codigo: evento.target.value,
                    })
                  }
                  placeholder="Ejemplo: REP-005"
                />
              </div>

              <div>
                <label htmlFor="repuesto-nombre" className="mb-2 block font-semibold">
                  Nombre
                </label>
                <input
                  id="repuesto-nombre"
                  className={campo}
                  disabled={bloqueado || !puedeAsociar}
                  value={nuevoRepuesto.nombre}
                  onChange={(evento) =>
                    setNuevoRepuesto({
                      ...nuevoRepuesto,
                      nombre: evento.target.value,
                    })
                  }
                  placeholder="Nombre del repuesto"
                />
              </div>

              <div className="sm:col-span-2">
                <label htmlFor="repuesto-descripcion" className="mb-2 block font-semibold">
                  Descripción
                </label>
                <textarea
                  id="repuesto-descripcion"
                  className={campo}
                  rows={2}
                  disabled={bloqueado || !puedeAsociar}
                  value={nuevoRepuesto.descripcion}
                  onChange={(evento) =>
                    setNuevoRepuesto({
                      ...nuevoRepuesto,
                      descripcion: evento.target.value,
                    })
                  }
                  placeholder="Descripción opcional"
                />
              </div>

              <div>
                <label htmlFor="repuesto-umbral" className="mb-2 block font-semibold">
                  Stock mínimo
                </label>
                <input
                  id="repuesto-umbral"
                  type="number"
                  min="0"
                  max="2147483647"
                  step="1"
                  className={campo}
                  disabled={bloqueado || !puedeAsociar}
                  value={nuevoRepuesto.umbral_minimo}
                  onChange={(evento) =>
                    setNuevoRepuesto({
                      ...nuevoRepuesto,
                      umbral_minimo: Number(evento.target.value),
                    })
                  }
                />
              </div>
            </div>

            <button
              type="button"
              className={botonSecundario}
              disabled={bloqueado || !puedeAsociar}
              onClick={agregarRepuesto}
            >
              + Agregar repuesto nuevo
            </button>

            {nuevos.length > 0 && (
              <ul className="space-y-3">
                {nuevos.map((repuesto) => (
                  <li
                    key={repuesto.codigo}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-outline bg-surface-container-low p-4"
                  >
                    <div className="min-w-0 break-words">
                      <p className="font-bold">{repuesto.codigo}</p>
                      <p className="text-sm text-on-surface-variant">
                        {repuesto.nombre}
                      </p>
                      <p className="mt-1 text-sm">
                        Stock mínimo: {repuesto.umbral_minimo}
                      </p>
                    </div>

                    <button
                      type="button"
                      className={botonSecundario}
                      disabled={bloqueado}
                      onClick={() => quitarRepuesto(repuesto.codigo)}
                    >
                      Quitar
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* Confirmación de la operación */}
          <button
            type="submit"
            className={`${boton} w-full`}
            disabled={bloqueado || !puedeAsociar}
          >
            {guardando
              ? 'Guardando...'
              : modo === 'registrar'
                ? 'Registrar máquina'
                : 'Guardar asociaciones'}
          </button>

        </form>
      </div>
    </main>
  )
}
