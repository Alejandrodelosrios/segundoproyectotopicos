import { useState } from 'react'
import { Link } from 'react-router-dom'
import FormularioAgente from '../components/FormularioAgente'
import RespuestaAgente from '../components/RespuestaAgente'
import ReporteAuditoria from '../components/ReporteAuditoria'
import { ErrorAgente, enviarSolicitudAgente } from '../services/agent'
import type { RespuestaAgente as TipoRespuesta } from '../services/agent'

function PaginaAgente() {
  const [respuesta, setRespuesta] = useState<TipoRespuesta | null>(null)
  const [error, setError] = useState<ErrorAgente | null>(null)
  const [cargando, setCargando] = useState(false)

  async function manejarEnvio(mensaje: string, archivo: File | null) {
    setCargando(true)
    setRespuesta(null)
    setError(null)

    try {
      const resultado = await enviarSolicitudAgente(mensaje, archivo)
      setRespuesta(resultado)
    } catch (errorCapturado: unknown) {
      if (errorCapturado instanceof ErrorAgente) {
        setError(errorCapturado)
      } else {
        setError(new ErrorAgente('Ocurrió un error inesperado.'))
      }
    } finally {
      setCargando(false)
    }
  }

  return (
    <main className="container py-4">
      <div className="row justify-content-center">
        <div className="col-12 col-lg-10">
          <header className="mb-4">
            <h1 className="h3">Agente auditor de reseñas</h1>
            <p className="text-secondary">
              Pide una predicción escribiendo una reseña, o adjunta un CSV con review_text y rating para auditar el desempeño del modelo.
            </p>
          </header>

          <FormularioAgente cargando={cargando} onEnviar={(mensaje, archivo) => void manejarEnvio(mensaje, archivo)} />

          <div aria-live="polite" aria-busy={cargando}>
            {cargando && (
              <div className="d-flex align-items-center gap-3 mb-4">
                <div className="spinner-border" role="status"><span className="visually-hidden">Cargando</span></div>
                <span>El agente está trabajando, una auditoría puede tardar unos segundos.</span>
              </div>
            )}

            {error && (
              <div className="alert alert-danger" role="alert">
                {error.message}
                {error.runId && (
                  <Link className="btn btn-outline-danger btn-sm ms-2" to={`/ejecucion/${error.runId}`}>
                    Ver registro de ejecución
                  </Link>
                )}
              </div>
            )}

            {respuesta && (
              <>
                <RespuestaAgente respuesta={respuesta} />
                {respuesta.reporte !== null && <ReporteAuditoria reporte={respuesta.reporte} />}
              </>
            )}
          </div>
        </div>
      </div>
    </main>
  )
}

export default PaginaAgente
