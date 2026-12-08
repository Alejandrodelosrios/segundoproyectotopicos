import { Link } from 'react-router-dom'
import type { RespuestaAgente as TipoRespuesta } from '../services/agent'

type Props = {
  respuesta: TipoRespuesta
}

function RespuestaAgente({ respuesta }: Props) {
  const claseEstado = respuesta.estado === 'auditado'
    ? 'badge text-bg-success'
    : respuesta.estado === 'auditoria_fallida'
      ? 'badge text-bg-danger'
      : 'badge text-bg-secondary'

  return (
    <section className="card border-0 shadow-sm mb-4">
      <div className="card-body p-4">
        <h2 className="h5">Respuesta del agente</h2>
        <p className="text-break" style={{ whiteSpace: 'pre-wrap' }}>{respuesta.mensaje}</p>

        <div className="d-flex flex-wrap align-items-center gap-2 mb-3">
          <span>Estado:</span>
          <span className={claseEstado}>{respuesta.estado}</span>
          <span>Herramientas usadas:</span>
          {respuesta.herramientas_usadas.length === 0
            ? <span>ninguna</span>
            : respuesta.herramientas_usadas.map((herramienta) => (
              <span key={herramienta} className="badge text-bg-info">{herramienta}</span>
            ))}
        </div>

        {respuesta.archivo !== null && (
          <p className="small text-secondary">
            Archivo: {respuesta.archivo.nombre_original} · {respuesta.archivo.filas_validas} filas válidas de {respuesta.archivo.filas_totales}
          </p>
        )}

        <p className="mb-0">
          Ejecución: <code>{respuesta.run_id}</code>
          <Link className="btn btn-outline-primary btn-sm ms-2" to={`/ejecucion/${respuesta.run_id}`}>
            Ver registro de ejecución
          </Link>
        </p>
      </div>
    </section>
  )
}

export default RespuestaAgente
