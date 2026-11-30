type Props = {
  stockFisico: number
  stockReservado: number
  stockDisponible: number
}

export default function ResumenStock({ stockFisico, stockReservado, stockDisponible }: Props) {
  return (
    <dl className="mt-3 grid gap-3 rounded-lg bg-white/70 p-4 sm:grid-cols-3">
      {[
        ['Stock físico', stockFisico],
        ['Stock reservado', stockReservado],
        ['Stock disponible', stockDisponible],
      ].map(([etiqueta, valor]) => (
        <div key={etiqueta}>
          <dt className="text-sm">{etiqueta}</dt>
          <dd className="text-xl font-bold tabular-nums">{valor}</dd>
        </div>
      ))}
    </dl>
  )
}
