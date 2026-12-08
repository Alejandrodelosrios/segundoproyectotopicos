import type { RegistroEjecucion } from '../services/agent'

type Props = {
  registro: RegistroEjecucion
}

function LineaTiempoEjecucion({ registro }: Props) {
  function claseEvento(nombre: string): string {
    if (nombre === 'run_start' || nombre === 'run_end') return 'badge text-bg-secondary'
    if (nombre === 'llm_call') return 'badge text-bg-primary'
    if (nombre === 'decision') return 'badge text-bg-success'
    if (nombre.includes('error') || nombre.includes('fallo')) return 'badge text-bg-danger'
    return 'badge text-bg-info'
  }

  return (
    <section>
      <h2 className="h5">
        Ejecución <code>{registro.run_id}</code> · {registro.eventos.length} eventos
      </h2>
      <ol className="list-group list-group-numbered">
        {registro.eventos.map((evento, indice) => {
          const resto: Record<string, unknown> = {}
          Object.entries(evento).forEach(([clave, valor]) => {
            if (clave !== 'ts' && clave !== 'run_id' && clave !== 'evento') {
              resto[clave] = valor
            }
          })

          return (
            <li key={`${evento.ts}-${indice}`} className="list-group-item">
              <div className="d-flex justify-content-between align-items-center mb-2">
                <span className={claseEvento(evento.evento)}>{evento.evento}</span>
                <small className="text-secondary">
                  {new Date(evento.ts).toLocaleTimeString('es-BO')}
                </small>
              </div>
              <details>
                <summary>Ver detalle</summary>
                <pre className="small bg-light rounded p-2 mb-0">{JSON.stringify(resto, null, 2)}</pre>
              </details>
            </li>
          )
        })}
      </ol>
    </section>
  )
}

export default LineaTiempoEjecucion
