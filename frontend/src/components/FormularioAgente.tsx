import { useRef, useState } from 'react'
import { MAX_BYTES_ARCHIVO } from '../services/agent'

type Props = {
  cargando: boolean
  onEnviar: (mensaje: string, archivo: File | null) => void
}

function FormularioAgente({ cargando, onEnviar }: Props) {
  const [mensaje, setMensaje] = useState('')
  const [archivo, setArchivo] = useState<File | null>(null)
  const [error, setError] = useState('')
  const entradaArchivo = useRef<HTMLInputElement>(null)

  function quitarArchivo() {
    setArchivo(null)
    if (entradaArchivo.current) {
      entradaArchivo.current.value = ''
    }
  }

  function enviar(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (mensaje.trim().length === 0) {
      setError('Escribe un mensaje para el agente.')
      return
    }
    if (archivo !== null && !archivo.name.toLowerCase().endsWith('.csv')) {
      setError('El archivo debe tener extensión .csv.')
      return
    }
    if (archivo !== null && archivo.size > MAX_BYTES_ARCHIVO) {
      setError('El archivo es demasiado grande.')
      return
    }

    setError('')
    onEnviar(mensaje.trim(), archivo)
  }

  return (
    <section className="card border-0 shadow-sm mb-4">
      <div className="card-body p-4">
        <form noValidate onSubmit={enviar}>
          <label htmlFor="mensaje" className="form-label">Mensaje para el agente</label>
          <textarea
            id="mensaje"
            className="form-control"
            rows={4}
            maxLength={1000}
            value={mensaje}
            disabled={cargando}
            onChange={(event) => setMensaje(event.target.value)}
          />
          <div className="form-text mb-3">Escritos: {mensaje.length}/1000.</div>

          <label htmlFor="archivo" className="form-label">Archivo CSV (opcional)</label>
          <input
            ref={entradaArchivo}
            type="file"
            id="archivo"
            className="form-control"
            accept=".csv"
            disabled={cargando}
            onChange={(event) => setArchivo(event.target.files?.[0] ?? null)}
          />
          <div className="form-text mb-3">El CSV debe tener las columnas review_text y rating.</div>

          {archivo !== null && (
            <div className="d-flex align-items-center gap-2 mb-3">
              <span className="small">
                {archivo.name} · {(archivo.size / 1024).toFixed(1)} KB
              </span>
              <button type="button" className="btn btn-outline-secondary btn-sm" onClick={quitarArchivo} disabled={cargando}>
                Quitar archivo
              </button>
            </div>
          )}

          {error && (
            <div className="alert alert-danger" role="alert">{error}</div>
          )}

          <button type="submit" className="btn btn-primary" disabled={cargando}>
            {cargando ? 'Procesando...' : 'Enviar'}
          </button>
        </form>
      </div>
    </section>
  )
}

export default FormularioAgente
