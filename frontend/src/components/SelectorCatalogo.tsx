import { useState } from 'react'
import { ChevronDown, ChevronUp, Search, X } from 'lucide-react'

type Opcion = {
  codigo: string
  nombre: string
}

type Props = {
  opciones: Opcion[]
  seleccionados: string[]
  onChange: (codigos: string[]) => void
  multiple?: boolean
  disabled?: boolean
  placeholder?: string
}

export default function SelectorCatalogo({
  opciones,
  seleccionados,
  onChange,
  multiple = false,
  disabled = false,
  placeholder = 'Seleccionar',
}: Props) {
  const [busqueda, setBusqueda] = useState('')
  const [abierto, setAbierto] = useState(false)

  const filtro = busqueda.trim().toLowerCase()

  const filtradas = opciones.filter((opcion) =>
    `${opcion.codigo} ${opcion.nombre}`
      .toLowerCase()
      .includes(filtro),
  )

  const elegidas = opciones.filter((opcion) =>
    seleccionados.includes(opcion.codigo),
  )

  // Seleccionar o quitar una opción.
  function seleccionar(codigo: string) {
    if (multiple) {
      onChange(
        seleccionados.includes(codigo)
          ? seleccionados.filter((item) => item !== codigo)
          : [...seleccionados, codigo],
      )
    } else {
      onChange([codigo])
      setAbierto(false)
      setBusqueda('')
    }
  }

  return (
    <div className="space-y-2">
      <button
        type="button"
        disabled={disabled}
        aria-expanded={abierto && !disabled}
        onClick={() => setAbierto(!abierto)}
        className="flex min-h-12 w-full items-center justify-between gap-3 rounded-lg border border-outline bg-white px-4 py-3 text-left disabled:opacity-50"
      >
        <span className="min-w-0 flex-1">
          {elegidas.length === 0 ? (
            <span className="text-slate-500">
              {placeholder}
            </span>
          ) : multiple ? (
            <span className="font-medium">
              {elegidas.length === 1
                ? '1 repuesto seleccionado'
                : `${elegidas.length} repuestos seleccionados`}
            </span>
          ) : (
            <>
              <span className="block font-bold">
                {elegidas[0].codigo}
              </span>

              <span className="block text-sm text-slate-500">
                {elegidas[0].nombre}
              </span>
            </>
          )}
        </span>

        {abierto && !disabled ? (
          <ChevronUp size={20} />
        ) : (
          <ChevronDown size={20} />
        )}
      </button>

      {abierto && !disabled && (
        <div className="rounded-lg border border-outline bg-white p-3 shadow-sm">

          {/* Buscador de códigos y nombres */}
          <div className="relative mb-3">
            <Search
              size={18}
              className="pointer-events-none absolute left-3 top-4 text-slate-500"
            />

            <input
              type="search"
              aria-label="Buscar por código o nombre"
              placeholder="Buscar por código o nombre"
              value={busqueda}
              onChange={(evento) =>
                setBusqueda(evento.target.value)
              }
              className="min-h-12 w-full rounded-lg border border-outline pl-10 pr-3"
            />
          </div>

          {/* Listado de opciones disponibles */}
          <div className="max-h-60 space-y-1 overflow-y-auto">
            {filtradas.map((opcion) => {
              const seleccionado = seleccionados.includes(
                opcion.codigo,
              )

              return (
                <button
                  key={opcion.codigo}
                  type="button"
                  aria-pressed={seleccionado}
                  onClick={() => seleccionar(opcion.codigo)}
                  className={`flex w-full items-center gap-3 rounded-lg p-3 text-left ${
                    seleccionado
                      ? 'bg-blue-50 text-primary'
                      : 'hover:bg-slate-50'
                  }`}
                >
                  {multiple && (
                    <span
                      aria-hidden="true"
                      className={`flex h-5 w-5 shrink-0 items-center justify-center rounded border ${
                        seleccionado
                          ? 'border-primary bg-primary text-white'
                          : 'border-slate-400 bg-white'
                      }`}
                    >
                      {seleccionado && '✓'}
                    </span>
                  )}

                  <span className="min-w-0 flex-1">
                    <span className="block break-words font-bold">
                      {opcion.codigo}
                    </span>

                    <span className="block break-words text-sm text-slate-500">
                      {opcion.nombre}
                    </span>
                  </span>

                  {!multiple && seleccionado && (
                    <span>✓</span>
                  )}
                </button>
              )
            })}

            {filtradas.length === 0 && (
              <p className="p-3 text-sm text-slate-500">
                No hay opciones disponibles.
              </p>
            )}
          </div>

          {/* Confirmar la selección múltiple */}
          {multiple && (
            <button
              type="button"
              onClick={() => {
                setAbierto(false)
                setBusqueda('')
              }}
              className="mt-3 w-full rounded-lg bg-primary p-3 font-bold text-white"
            >
              Confirmar selección
            </button>
          )}
        </div>
      )}

      {/* Repuestos seleccionados */}
      {multiple && elegidas.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {elegidas.map((opcion) => (
            <button
              key={opcion.codigo}
              type="button"
              disabled={disabled}
              aria-label={`Quitar ${opcion.codigo}`}
              onClick={() =>
                onChange(
                  seleccionados.filter(
                    (codigo) => codigo !== opcion.codigo,
                  ),
                )
              }
              className="flex items-center gap-2 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-sm font-semibold text-primary disabled:opacity-50"
            >
              {opcion.codigo}
              <X size={16} />
            </button>
          ))}
        </div>
      )}
    </div>
  )
}