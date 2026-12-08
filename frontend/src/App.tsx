import { NavLink, Route, Routes } from 'react-router-dom'
import PaginaAgente from './pages/PaginaAgente'
import PaginaAnalisis from './pages/PaginaAnalisis'
import PaginaEjecucion from './pages/PaginaEjecucion'

function App() {
  return (
    <>
      <nav className="navbar navbar-expand navbar-dark bg-dark">
        <div className="container">
          <span className="navbar-brand">Análisis de reseñas</span>
          <div className="navbar-nav">
            <NavLink end className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`} to="/">
              Agente
            </NavLink>
            <NavLink className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`} to="/analisis">
              Análisis
            </NavLink>
            <NavLink className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`} to="/ejecucion">
              Ejecución
            </NavLink>
          </div>
        </div>
      </nav>

      <Routes>
        <Route path="/" element={<PaginaAgente />} />
        <Route path="/analisis" element={<PaginaAnalisis />} />
        <Route path="/ejecucion" element={<PaginaEjecucion />} />
        <Route path="/ejecucion/:runId" element={<PaginaEjecucion />} />
      </Routes>
    </>
  )
}

export default App