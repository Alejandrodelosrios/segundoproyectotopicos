import type { ReporteAuditoria as TipoReporte } from '../services/agent'

type Props = {
  reporte: TipoReporte
}

function ReporteAuditoria({ reporte }: Props) {
  const cifras = reporte.cifras
  const causas = Object.entries(cifras.causas)

  return (
    <section className="card border-0 shadow-sm mb-4">
      <div className="card-body p-4">
        <h2 className="h5">Reporte de auditoría</h2>

        <div className="row g-3 mb-4">
          {[
            ['Filas válidas', String(cifras.filas_validas)],
            ['MAE', cifras.mae.toFixed(2)],
            ['Predicciones exactas', `${cifras.exactas_pct.toFixed(1)}%`],
            ['Dentro de ±1 estrella', `${cifras.dentro_de_1_pct.toFixed(1)}%`],
          ].map(([titulo, valor]) => (
            <div key={titulo} className="col-6 col-md-3">
              <div className="card text-center h-100">
                <div className="card-body">
                  <div className="small text-secondary">{titulo}</div>
                  <strong>{valor}</strong>
                </div>
              </div>
            </div>
          ))}
        </div>
        <p className="small text-secondary">
          Discrepancias: {cifras.discrepancias} ({cifras.discrepancias_pct}%) · Umbral: {cifras.umbral} · Descartadas: {cifras.filas_descartadas} · Duplicados: {cifras.duplicados}
        </p>

        <h3 className="h6">Resumen</h3>
        <p>{reporte.resumen}</p>

        <h3 className="h6">Distribución real vs. predicha</h3>
        <table className="table table-sm">
          <thead><tr><th>Estrellas</th><th>Real</th><th>Predicha</th></tr></thead>
          <tbody>
            {[1, 2, 3, 4, 5].map((estrellas) => (
              <tr key={estrellas}>
                <td>{estrellas}</td>
                <td>{cifras.distribucion_real[String(estrellas)] ?? 0}</td>
                <td>{cifras.distribucion_predicha[String(estrellas)] ?? 0}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <h3 className="h6">Causas</h3>
        {causas.length === 0
          ? <p>Sin discrepancias.</p>
          : (
            <div className="d-flex flex-wrap gap-2 mb-3">
              {causas.map(([causa, cantidad]) => (
                <span key={causa} className="badge text-bg-secondary">{causa}: {cantidad}</span>
              ))}
            </div>
          )}

        <h3 className="h6">Discrepancias</h3>
        {reporte.discrepancias.length === 0
          ? <p>No se encontraron discrepancias.</p>
          : (
            <div className="table-responsive">
              <table className="table table-sm align-middle">
                <thead>
                  <tr><th>Fila</th><th>Texto</th><th>Real</th><th>Predicho</th><th>Confianza</th><th>Causa</th><th>Explicación</th></tr>
                </thead>
                <tbody>
                  {reporte.discrepancias.map((discrepancia) => (
                    <tr key={discrepancia.fila}>
                      <td>{discrepancia.fila}</td>
                      <td>{discrepancia.texto}</td>
                      <td>{discrepancia.puntaje_real}</td>
                      <td>{discrepancia.puntaje_predicho}</td>
                      <td>{(discrepancia.confianza * 100).toFixed(1)}%</td>
                      <td>{discrepancia.causa}</td>
                      <td>{discrepancia.explicacion}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

        {reporte.advertencias.length > 0 && (
          <div className="alert alert-warning">
            <ul className="mb-0">
              {reporte.advertencias.map((advertencia) => <li key={advertencia}>{advertencia}</li>)}
            </ul>
          </div>
        )}
      </div>
    </section>
  )
}

export default ReporteAuditoria
