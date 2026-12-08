export type EstadoAgente = 'respondido' | 'auditado' | 'auditoria_fallida'

export type ArchivoInfo = {
  archivo_id: string
  nombre_original: string
  filas_totales: number
  filas_validas: number
  filas_descartadas: number
  duplicados: number
}

export type CifrasAuditoria = {
  filas_totales: number
  filas_validas: number
  filas_descartadas: number
  duplicados: number
  mae: number
  exactas: number
  exactas_pct: number
  dentro_de_1: number
  dentro_de_1_pct: number
  discrepancias: number
  discrepancias_pct: number
  umbral: number
  distribucion_real: Record<string, number>
  distribucion_predicha: Record<string, number>
  causas: Record<string, number>
  sin_explicar: number
}

export type Discrepancia = {
  fila: number
  texto: string
  puntaje_real: number
  puntaje_predicho: number
  confianza: number
  diferencia: number
  causa: string
  explicacion: string
  cita: string
}

export type ReporteAuditoria = {
  estado: string
  resumen: string
  cifras: CifrasAuditoria
  discrepancias: Discrepancia[]
  advertencias: string[]
  archivo: ArchivoInfo
}

export type RespuestaAgente = {
  mensaje: string
  estado: EstadoAgente
  reporte: ReporteAuditoria | null
  archivo: ArchivoInfo | null
  herramientas_usadas: string[]
  run_id: string
}

export type EventoEjecucion = {
  ts: string
  run_id: string
  evento: string
  [campo: string]: unknown
}

export type RegistroEjecucion = {
  run_id: string
  eventos: EventoEjecucion[]
}

export class ErrorAgente extends Error {
  runId?: string

  constructor(mensaje: string, runId?: string) {
    super(mensaje)
    this.runId = runId
  }
}

export const MAX_BYTES_ARCHIVO = 1_000_000

export async function construirError(respuesta: Response): Promise<ErrorAgente> {
  const cuerpo: unknown = await respuesta.json().catch(() => ({}))
  let mensaje = ''
  let runId: string | undefined

  if (typeof cuerpo === 'object' && cuerpo !== null && 'detail' in cuerpo) {
    const detail: unknown = cuerpo.detail

    if (typeof detail === 'string') {
      mensaje = detail
    } else if (Array.isArray(detail)) {
      mensaje = 'La solicitud no es válida. Revisa que el mensaje tenga entre 1 y 1000 caracteres.'
    } else if (typeof detail === 'object' && detail !== null) {
      const objeto = detail as Record<string, unknown>
      if (typeof objeto.mensaje === 'string') {
        mensaje = objeto.mensaje
      }
      if (Array.isArray(objeto.problemas)) {
        const problemas = objeto.problemas.filter((problema): problema is string => typeof problema === 'string')
        if (problemas.length > 0) {
          mensaje = `${mensaje}${mensaje ? ' ' : ''}${problemas.join(' ')}`
        }
      }
      if (typeof objeto.run_id === 'string') {
        runId = objeto.run_id
      }
    }
  }

  if (!mensaje && respuesta.status === 413) {
    mensaje = 'El archivo es demasiado grande.'
  }
  if (!mensaje) {
    mensaje = `No se pudo completar la consulta. Código: ${respuesta.status}.`
  }

  return new ErrorAgente(mensaje, runId)
}

export async function enviarSolicitudAgente(mensaje: string, archivo: File | null): Promise<RespuestaAgente> {
  const datos = new FormData()
  datos.append('mensaje', mensaje)
  if (archivo !== null) {
    datos.append('archivo', archivo)
  }

  let respuesta: Response
  try {
    respuesta = await fetch('/api/v1/agent/audit', { method: 'POST', body: datos })
  } catch {
    throw new ErrorAgente('No se pudo conectar con el servicio. Comprueba que esté iniciado.')
  }

  if (!respuesta.ok) {
    throw await construirError(respuesta)
  }

  return await respuesta.json() as RespuestaAgente
}

export async function obtenerEjecucion(runId: string): Promise<RegistroEjecucion> {
  let respuesta: Response
  try {
    respuesta = await fetch(`/api/v1/agent/runs/${encodeURIComponent(runId)}`)
  } catch {
    throw new ErrorAgente('No se pudo conectar con el servicio. Comprueba que esté iniciado.')
  }

  if (respuesta.status === 404) {
    throw new ErrorAgente('No existe una ejecución con ese ID.')
  }
  if (!respuesta.ok) {
    throw await construirError(respuesta)
  }

  return await respuesta.json() as RegistroEjecucion
}
