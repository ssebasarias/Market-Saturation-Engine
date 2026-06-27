import { NavLink, Route, Routes, Navigate } from 'react-router-dom'
import { Gem, FlaskConical, LayoutDashboard, Activity } from 'lucide-react'
import Overview from './views/Overview.jsx'
import GoldMine from './views/GoldMine.jsx'
import MatchLab from './views/MatchLab.jsx'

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
        </div>
        <span className="nav-spacer" />
        <span className="nav-pill"><span className="dot" />live · real data</span>
      </nav>
      <Routes>
        <Route path="/" element={<Navigate to="/overview" replace />} />
        <Route path="/overview" element={<Overview />} />
        <Route path="/gold-mine" element={<GoldMine />} />
        <Route path="/lab" element={<MatchLab />} />
      </Routes>
    </div>
  )
}
