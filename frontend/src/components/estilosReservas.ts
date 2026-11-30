export const tarjeta = 'rounded-xl bg-white p-5 shadow-sm sm:p-6'
export const campo = 'min-h-12 w-full rounded-lg border border-outline bg-surface-container-low px-4 py-3 text-base focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary'
export const boton = 'min-h-12 rounded-lg bg-primary px-5 py-3 font-bold text-white hover:bg-[#004B76] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:bg-slate-400'
export const botonSecundario = 'min-h-12 rounded-lg border border-primary px-5 py-3 font-bold text-primary hover:bg-surface-container focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50'
export const avisoError = 'rounded-lg border border-red-300 bg-red-50 p-4 font-medium text-red-800'

export function mensaje(error: unknown) {
  return error instanceof Error ? error.message : 'No se pudo completar la operación.'
}
