import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import LineaTiempoEjecucion from '../components/LineaTiempoEjecucion'
import { obtenerEjecucion } from '../services/agent'
import type { RegistroEjecucion } from '../services/agent'

function PaginaEjecucion() {
  const { runId } = useParams<{ runId: string }>()
  const navigate = useNavigate()
  const [textoBusqueda, setTextoBusqueda] = useState('')
  const [registro, setRegistro] = useState<RegistroEjecucion | null>(null)
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(false)

  useEffect(() => {
    let cancelado = false

    if (!runId) {
      queueMicrotask(() => {
        if (!cancelado) {
          setRegistro(null)
          setError('')
          setCargando(false)
        }
      })
      return () => {
        cancelado = true
      }
    }

    queueMicrotask(() => {
      if (!cancelado) {
        setCargando(true)
        setError('')
        setRegistro(null)
      }
    })

    void obtenerEjecucion(runId)
      .then((resultado) => {
        if (!cancelado) {
          setRegistro(resultado)
        }
      })
      .catch((errorCapturado: unknown) => {
        if (!cancelado) {
          setError(errorCapturado instanceof Error ? errorCapturado.message : 'Ocurrió un error inesperado.')
        }
      })
      .finally(() => {
        if (!cancelado) {
          setCargando(false)
        }
      })

    return () => {
      cancelado = true
    }
  }, [runId])

  function buscar(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const valor = textoBusqueda.trim()
    if (valor === '') {
      setError('Escribe un ID de ejecución.')
      return
    }
    setError('')
    navigate(`/ejecucion/${valor}`)
  }

  return (
    <main className="container py-4">
      <div className="row justify-content-center">
        <div className="col-12 col-lg-10">
          <h1 className="h3 mb-4">Registro de ejecución</h1>

          <form noValidate onSubmit={buscar} className="mb-4">
            <label htmlFor="runId" className="form-label">ID de ejecución</label>
            <div className="d-flex gap-2">
              <input
                id="runId"
                className="form-control"
                value={textoBusqueda}
                onChange={(event) => setTextoBusqueda(event.target.value)}
              />
              <button type="submit" className="btn btn-primary">Buscar</button>
            </div>
          </form>

          <div aria-live="polite" aria-busy={cargando}>
            {cargando && (
              <div className="d-flex align-items-center gap-3 mb-4">
                <div className="spinner-border" role="status"><span className="visually-hidden">Cargando</span></div>
                <span>Cargando registro...</span>
              </div>
            )}
            {error && <div className="alert alert-danger" role="alert">{error}</div>}
            {registro && <LineaTiempoEjecucion registro={registro} />}
            {!runId && !cargando && !error && (
              <p className="text-secondary">Escribe un ID de ejecución para ver su registro.</p>
            )}
          </div>
        </div>
      </div>
    </main>
  )
}

export default PaginaEjecucion
