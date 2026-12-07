import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import ResumenStock from '../components/ResumenStock'
import { avisoError, boton, botonSecundario, campo, mensaje, tarjeta } from '../components/estilosReservas'
import {
  listarMaquinas, listarRepuestosMaquina, obtenerMaquina, obtenerQrMaquina,
  type Maquina, type RepuestoAsociado,
} from '../services/maquinasApi'

export default function Maquinaria({ esEncargado }: { esEncargado: boolean }) {
  const [maquinas, setMaquinas] = useState<Maquina[] | null>(null)
  const [busqueda, setBusqueda] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    let vigente = true
    listarMaquinas()
      .then((datos) => { if (vigente) setMaquinas(datos) })
      .catch((fallo: unknown) => { if (vigente) setError(mensaje(fallo)) })
    return () => { vigente = false }
  }, [])

  const filtro = busqueda.trim().toLocaleLowerCase('es')
  const filtradas = maquinas?.filter(({ codigo, nombre }) =>
    [codigo, nombre].some((dato) => dato.toLocaleLowerCase('es').includes(filtro)),
  )

  return (
    <main className="bg-surface px-3 py-6 text-on-surface sm:px-6 sm:py-8">
      <div className="mx-auto max-w-5xl space-y-5">
        <header className={`${tarjeta} flex flex-wrap items-center justify-between gap-4`}>
          <h1 className="text-2xl font-bold sm:text-3xl">Maquinaria</h1>
          {esEncargado && <Link to="/gestionar-maquinas" className={boton}>Gestionar máquinas</Link>}
        </header>
        <section className={tarjeta} aria-label="Catálogo de maquinaria">
          <label htmlFor="buscar-maquina" className="mb-2 block font-semibold">Buscar por código o nombre</label>
          <input id="buscar-maquina" type="search" className={campo} value={busqueda}
            onChange={(evento) => setBusqueda(evento.target.value)} />

          {error && <p role="alert" className={`${avisoError} mt-4`}>{error}</p>}
          {!maquinas && !error && <p role="status" className="mt-4">Cargando máquinas…</p>}
          {maquinas?.length === 0 && <p className="mt-4">Todavía no hay máquinas registradas.</p>}
          {maquinas && maquinas.length > 0 && filtradas?.length === 0 && (
            <p role="status" className="mt-4">No se encontraron máquinas para esa búsqueda.</p>
          )}
          {filtradas && filtradas.length > 0 && (
            <ul className="mt-4 divide-y divide-outline">
              {filtradas.map((maquina) => (
                <li key={maquina.codigo}>
                  <Link to={`/maquinas/${encodeURIComponent(maquina.codigo)}`}
                    className="flex flex-wrap items-baseline justify-between gap-x-4 px-2 py-3 text-primary hover:bg-surface-container-low focus-visible:outline-primary">
                    <span className="min-w-0 break-words font-semibold">{maquina.nombre}</span>
                    <span className="break-all font-mono text-sm">{maquina.codigo}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </main>
  )
}

export function FichaMaquina({ esOperario }: { esOperario: boolean }) {
  const { codigo = '' } = useParams()
  return <DetalleMaquina key={codigo} codigo={codigo} esOperario={esOperario} />
}

function DetalleMaquina({ codigo, esOperario }: { codigo: string; esOperario: boolean }) {
  const [detalle, setDetalle] = useState<{ maquina: Maquina; repuestos: RepuestoAsociado[] } | null>(null)
  const [qr, setQr] = useState('')
  const [error, setError] = useState('')
  const [errorQr, setErrorQr] = useState('')

  useEffect(() => {
    let vigente = true
    let urlQr: string | undefined
    async function cargar() {
      try {
        const [maquina, repuestos] = await Promise.all([obtenerMaquina(codigo), listarRepuestosMaquina(codigo)])
        if (!vigente) return
        setDetalle({ maquina, repuestos })
      } catch (fallo) {
        if (vigente) setError(mensaje(fallo))
        return
      }
      try {
        const imagen = await obtenerQrMaquina(codigo)
        if (!vigente) return
        urlQr = URL.createObjectURL(imagen)
        setQr(urlQr)
      } catch (fallo) {
        if (vigente) setErrorQr(mensaje(fallo))
      }
    }
    void cargar()
    return () => {
      vigente = false
      if (urlQr) URL.revokeObjectURL(urlQr)
    }
  }, [codigo])

  return (
    <main className="bg-surface px-3 py-6 text-on-surface sm:px-6 sm:py-8">
      <div className="mx-auto max-w-5xl space-y-5">
        {!esOperario && <Link to="/maquinaria" className="inline-block font-semibold text-primary underline">Volver a Maquinaria</Link>}
        {error && <p role="alert" className={avisoError}>{error}</p>}
        {!detalle && !error && <p role="status">Cargando ficha de máquina…</p>}
        {detalle && (
          <>
            <section className={`${tarjeta} grid gap-6 sm:grid-cols-[minmax(0,1fr)_auto]`}>
              <div>
                <p className="break-all font-mono text-sm text-on-surface-variant">{detalle.maquina.codigo}</p>
                <h1 className="mt-1 break-words text-2xl font-bold sm:text-3xl">{detalle.maquina.nombre}</h1>
                <dl className="mt-4 grid gap-3 sm:grid-cols-2">
                  {[
                    ['Tipo', detalle.maquina.tipo],
                    ['TAG del ejemplar', detalle.maquina.tag],
                    ['Línea', detalle.maquina.linea],
                    ['Área', detalle.maquina.area],
                    ['Estado', detalle.maquina.estado],
                  ].map(([etiqueta, valor]) => (
                    <div className="min-w-0" key={etiqueta}>
                      <dt className="text-sm text-on-surface-variant">{etiqueta}</dt>
                      <dd className="break-words font-semibold">{valor || 'Sin especificar'}</dd>
                    </div>
                  ))}
                </dl>
                {esOperario && (
                  <Link className={`${boton} mt-4 inline-flex items-center`}
                    to={`/operario?maquina=${encodeURIComponent(codigo)}`}>Reportar incidencia</Link>
                )}
              </div>
              <div>
                <h2 className="font-semibold">Código QR</h2>
                {errorQr && <p role="alert" className={`${avisoError} mt-2`}>{errorQr}</p>}
                {!qr && !errorQr && <p role="status" className="mt-2">Cargando QR…</p>}
                {qr && (
                  <>
                    <img src={qr} alt={`Código QR de ${codigo}`} className="my-2 size-36 max-w-full" />
                    <a href={qr} className={`${botonSecundario} inline-flex items-center`} download={`qr-maquina-${codigo}.png`}>Descargar QR</a>
                  </>
                )}
              </div>
            </section>
            <section className={tarjeta}>
              <h2 className="text-lg font-bold">Repuestos compatibles</h2>
              {detalle.repuestos.length === 0 && <p className="mt-3">Esta máquina todavía no tiene repuestos asociados.</p>}
              <ul className="divide-y divide-outline">
                {detalle.repuestos.map((repuesto) => (
                  <li key={repuesto.codigo} className="py-4">
                    <h3 className="break-words font-bold">{repuesto.nombre}</h3>
                    <p className="break-all font-mono text-sm">{repuesto.codigo}</p>
                    <ResumenStock stockFisico={repuesto.stock_fisico} stockReservado={repuesto.stock_reservado}
                      stockDisponible={repuesto.stock_disponible} />
                    <p><strong>Ubicación</strong> {repuesto.ubicacion ? [repuesto.ubicacion.codigo, repuesto.ubicacion.descripcion].filter(Boolean).join(' · ') : 'Sin asignar'}</p>
                  </li>
                ))}
              </ul>
            </section>
          </>
        )}
      </div>
    </main>
  )
}
