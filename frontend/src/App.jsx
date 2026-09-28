import { NavLink, Route, Routes, Navigate } from 'react-router-dom'
import { Gem, FlaskConical, LayoutDashboard, Activity, Trophy, FolderTree, Columns2, LayoutGrid } from 'lucide-react'
import Overview from './views/Overview.jsx'
import GoldMine from './views/GoldMine.jsx'
import MatchLab from './views/MatchLab.jsx'
import WinnersV2 from './views/v2/WinnersV2.jsx'
import Families from './views/v2/Families.jsx'
import CatalogV2 from './views/v2/CatalogV2.jsx'
import PairReview from './views/v2/PairReview.jsx'
import BuildPill from './views/v2/BuildPill.jsx'
import './views/v2/v2.css'

export default function App() {
  return (
    <div className="app">
      <nav className="nav">
        <div className="brand">
          <span className="logo"><Activity size={17} /></span>
          <div>Market Saturation Engine <small>· winner discovery</small></div>
        </div>
        <div className="nav-links">
          <NavLink to="/overview"><LayoutDashboard size={15} style={{ verticalAlign: '-2px', marginRight: 6 }} />Overview</NavLink>
          <NavLink to="/gold-mine"><Gem size={15} style={{ verticalAlign: '-2px', marginRight: 6 }} />Gold Mine</NavLink>
          <NavLink to="/lab"><FlaskConical size={15} style={{ verticalAlign: '-2px', marginRight: 6 }} />Match Lab</NavLink>
          <span className="nav-sep" aria-hidden="true">v2</span>
          <NavLink to="/v2/ganadores"><Trophy size={15} style={{ verticalAlign: '-2px', marginRight: 6 }} />Ganadores v2</NavLink>
          <NavLink to="/v2/catalogo"><LayoutGrid size={15} style={{ verticalAlign: '-2px', marginRight: 6 }} />Catálogo por tipo</NavLink>
          <NavLink to="/v2/familias"><FolderTree size={15} style={{ verticalAlign: '-2px', marginRight: 6 }} />Familias</NavLink>
          <NavLink to="/v2/revision"><Columns2 size={15} style={{ verticalAlign: '-2px', marginRight: 6 }} />Revisión de pares</NavLink>
        </div>
        <span className="nav-spacer" />
        <BuildPill />
        <span className="nav-pill"><span className="dot" />live · real data</span>
      </nav>
      <Routes>
        <Route path="/" element={<Navigate to="/overview" replace />} />
        <Route path="/overview" element={<Overview />} />
        <Route path="/gold-mine" element={<GoldMine />} />
        <Route path="/lab" element={<MatchLab />} />
        <Route path="/v2" element={<Navigate to="/v2/ganadores" replace />} />
        <Route path="/v2/ganadores" element={<WinnersV2 />} />
        <Route path="/v2/familias" element={<Families />} />
        <Route path="/v2/catalogo" element={<CatalogV2 />} />
        <Route path="/v2/revision" element={<PairReview />} />
      </Routes>
    </div>
  )
}
