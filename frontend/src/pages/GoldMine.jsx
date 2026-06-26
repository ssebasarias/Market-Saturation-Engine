import React, { useEffect, useState, useCallback } from 'react';
import { fetchGoldMine, fetchGoldMineStats, searchVisualGoldMine, fetchCategories } from '../services/api';
import { ShoppingBag, Search, Filter, Camera, X, Users, Info, TrendingUp, AlertTriangle, CheckCircle, Globe } from 'lucide-react';
import LazyImage from '../components/common/LazyImage';
import GlassCard from '../components/common/GlassCard';
import Pagination from '../components/common/Pagination';
import CompetitorBadge from '../components/common/CompetitorBadge';
import './Dashboard.css';

// ----------------------------------------------------------------
// WinnerScoreBar: barra visual del score + tooltip del breakdown
// ----------------------------------------------------------------
const SCORE_COLORS = {
    high: '#10b981',   // verde  >= 0.70
    mid: '#f59e0b',    // amarillo >= 0.45
    low: '#ef4444',    // rojo < 0.45
};

function scoreColor(score) {
    if (score >= 0.70) return SCORE_COLORS.high;
    if (score >= 0.45) return SCORE_COLORS.mid;
    return SCORE_COLORS.low;
}

function scoreLabel(score) {
    if (score >= 0.70) return 'Alto';
    if (score >= 0.45) return 'Medio';
    return 'Bajo';
}

const BreakdownTooltip = ({ breakdown, visible }) => {
    if (!visible || !breakdown || Object.keys(breakdown).length === 0) return null;
    const entries = Object.entries(breakdown);
    return (
        <div style={{
            position: 'absolute',
            bottom: '130%',
            left: '50%',
            transform: 'translateX(-50%)',
            background: '#1e293b',
            border: '1px solid rgba(99,102,241,0.4)',
            borderRadius: 8,
            padding: '0.6rem 0.8rem',
            minWidth: 200,
            zIndex: 100,
            boxShadow: '0 8px 24px rgba(0,0,0,0.4)',
            fontSize: '0.78rem',
            color: '#e2e8f0',
            pointerEvents: 'none',
            whiteSpace: 'nowrap',
        }}>
            <div style={{ fontWeight: 700, marginBottom: '0.4rem', color: '#a5b4fc', fontSize: '0.8rem' }}>
                Desglose del Score
            </div>
            {entries.map(([k, v]) => (
                <div key={k} style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', marginBottom: 2 }}>
                    <span style={{ color: '#94a3b8', textTransform: 'capitalize' }}>
                        {k.replace(/_/g, ' ')}
                    </span>
                    <span style={{ fontWeight: 600, color: '#f1f5f9' }}>
                        {typeof v === 'number' ? (v <= 1 ? `${Math.round(v * 100)}%` : v.toFixed(1)) : String(v)}
                    </span>
                </div>
            ))}
            {/* flecha */}
            <div style={{
                position: 'absolute',
                bottom: -6,
                left: '50%',
                transform: 'translateX(-50%)',
                width: 10,
                height: 10,
                background: '#1e293b',
                border: '1px solid rgba(99,102,241,0.4)',
                borderTop: 'none',
                borderLeft: 'none',
                transform: 'translateX(-50%) rotate(45deg)',
            }} />
        </div>
    );
};

const WinnerScoreBar = ({ score, breakdown }) => {
    const [showTooltip, setShowTooltip] = useState(false);
    const pct = Math.round((score || 0) * 100);
    const color = scoreColor(score || 0);
    const label = scoreLabel(score || 0);
    const hasBreakdown = breakdown && Object.keys(breakdown).length > 0;

    return (
        <div
            style={{ position: 'relative', cursor: hasBreakdown ? 'pointer' : 'default', minWidth: 120 }}
            onMouseEnter={() => hasBreakdown && setShowTooltip(true)}
            onMouseLeave={() => setShowTooltip(false)}
        >
            {/* Etiqueta numérica + texto */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', marginBottom: 4 }}>
                <TrendingUp size={13} color={color} />
                <span style={{ fontWeight: 700, color, fontSize: '0.9rem' }}>{pct}%</span>
                <span style={{ fontSize: '0.72rem', color: '#64748b' }}>{label}</span>
                {hasBreakdown && <Info size={11} color="#64748b" style={{ marginLeft: 2 }} />}
            </div>
            {/* Barra de progreso */}
            <div style={{
                height: 6,
                background: 'rgba(255,255,255,0.06)',
                borderRadius: 3,
                overflow: 'hidden',
            }}>
                <div style={{
                    height: '100%',
                    width: `${pct}%`,
                    background: `linear-gradient(90deg, ${color}aa, ${color})`,
                    borderRadius: 3,
                    transition: 'width 0.4s ease',
                }} />
            </div>
            <BreakdownTooltip breakdown={breakdown} visible={showTooltip} />
        </div>
    );
};

// ----------------------------------------------------------------
// MarketTooltip: desglose de mercado externo (trend, ads, saturación)
// ----------------------------------------------------------------
const MARKET_FIELD_LABELS = {
    external_demand_score: 'Demanda externa',
    trend_norm: 'Tendencia (Trends)',
    ads_validation: 'Validación ads',
    external_saturation: 'Saturación externa',
    saturation_growing: 'Saturación creciendo',
};

const MarketBreakdownTooltip = ({ breakdown, visible }) => {
    if (!visible || !breakdown || Object.keys(breakdown).length === 0) return null;
    const entries = Object.entries(breakdown).filter(([k]) => k !== 'saturation_growing');
    const satGrowing = breakdown.saturation_growing;
    return (
        <div style={{
            position: 'absolute',
            bottom: '130%',
            left: '50%',
            transform: 'translateX(-50%)',
            background: '#0f172a',
            border: '1px solid rgba(139,92,246,0.4)',
            borderRadius: 8,
            padding: '0.6rem 0.8rem',
            minWidth: 210,
            zIndex: 200,
            boxShadow: '0 8px 24px rgba(0,0,0,0.5)',
            fontSize: '0.78rem',
            color: '#e2e8f0',
            pointerEvents: 'none',
            whiteSpace: 'nowrap',
        }}>
            <div style={{ fontWeight: 700, marginBottom: '0.4rem', color: '#a78bfa', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: 4 }}>
                <Globe size={11} /> Mercado externo
            </div>
            {entries.map(([k, v]) => (
                <div key={k} style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', marginBottom: 2 }}>
                    <span style={{ color: '#94a3b8' }}>{MARKET_FIELD_LABELS[k] || k.replace(/_/g, ' ')}</span>
                    <span style={{ fontWeight: 600, color: '#f1f5f9' }}>
                        {typeof v === 'number' ? (v <= 1 ? `${Math.round(v * 100)}%` : v.toFixed(1)) : String(v)}
                    </span>
                </div>
            ))}
            {satGrowing !== undefined && (
                <div style={{ marginTop: '0.3rem', paddingTop: '0.3rem', borderTop: '1px solid rgba(255,255,255,0.07)', color: satGrowing ? '#f87171' : '#34d399', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
                    {satGrowing ? <AlertTriangle size={10} /> : <CheckCircle size={10} />}
                    {satGrowing ? 'Se está saturando' : 'Saturación estable'}
                </div>
            )}
            {/* flecha */}
            <div style={{
                position: 'absolute',
                bottom: -6,
                left: '50%',
                width: 10,
                height: 10,
                background: '#0f172a',
                border: '1px solid rgba(139,92,246,0.4)',
                borderTop: 'none',
                borderLeft: 'none',
                transform: 'translateX(-50%) rotate(45deg)',
            }} />
        </div>
    );
};

// ----------------------------------------------------------------
// MarketOpportunityBar: barra del score de mercado externo
// Usa paleta cian/púrpura para distinguirse del winner_score (verde/amarillo/rojo).
// ----------------------------------------------------------------
const MARKET_SCORE_COLOR = {
    high: '#8b5cf6',   // púrpura >= 0.60
    mid: '#06b6d4',    // cian    >= 0.30
    low: '#475569',    // gris    < 0.30  (sin datos suficientes)
};

function marketScoreColor(score) {
    if (score >= 0.60) return MARKET_SCORE_COLOR.high;
    if (score >= 0.30) return MARKET_SCORE_COLOR.mid;
    return MARKET_SCORE_COLOR.low;
}

function marketScoreLabel(score) {
    if (score >= 0.60) return 'Alto';
    if (score >= 0.30) return 'Medio';
    return 'Sin datos';
}

const MarketOpportunityBar = ({ score, breakdown, isValidated, saturationGrowing }) => {
    const [showTooltip, setShowTooltip] = useState(false);
    const pct = Math.round((score || 0) * 100);
    const color = marketScoreColor(score || 0);
    const label = marketScoreLabel(score || 0);
    const hasBreakdown = breakdown && Object.keys(breakdown).length > 0;
    const noData = !score || score === 0;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
            {/* Barra de mercado */}
            <div
                style={{ position: 'relative', cursor: hasBreakdown ? 'pointer' : 'default', minWidth: 120 }}
                onMouseEnter={() => hasBreakdown && setShowTooltip(true)}
                onMouseLeave={() => setShowTooltip(false)}
            >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', marginBottom: 4 }}>
                    <Globe size={12} color={noData ? '#475569' : color} />
                    {noData ? (
                        <span style={{ fontSize: '0.72rem', color: '#475569', fontStyle: 'italic' }}>Sin validar</span>
                    ) : (
                        <>
                            <span style={{ fontWeight: 700, color, fontSize: '0.88rem' }}>{pct}%</span>
                            <span style={{ fontSize: '0.72rem', color: '#64748b' }}>{label}</span>
                        </>
                    )}
                    {hasBreakdown && !noData && <Info size={11} color="#64748b" style={{ marginLeft: 2 }} />}
                </div>
                {!noData && (
                    <div style={{
                        height: 5,
                        background: 'rgba(255,255,255,0.05)',
                        borderRadius: 3,
                        overflow: 'hidden',
                    }}>
                        <div style={{
                            height: '100%',
                            width: `${pct}%`,
                            background: `linear-gradient(90deg, ${color}88, ${color})`,
                            borderRadius: 3,
                            transition: 'width 0.4s ease',
                        }} />
                    </div>
                )}
                <MarketBreakdownTooltip breakdown={breakdown} visible={showTooltip} />
            </div>

            {/* Chip de validación + advertencia de saturación */}
            <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                {isValidated ? (
                    <span style={{
                        display: 'inline-flex', alignItems: 'center', gap: 3,
                        background: 'rgba(16,185,129,0.12)', color: '#10b981',
                        border: '1px solid rgba(16,185,129,0.25)',
                        borderRadius: 4, padding: '1px 5px', fontSize: '0.68rem', fontWeight: 600,
                    }}>
                        <CheckCircle size={9} /> Validado
                    </span>
                ) : !noData ? (
                    <span style={{
                        display: 'inline-flex', alignItems: 'center', gap: 3,
                        background: 'rgba(100,116,139,0.10)', color: '#64748b',
                        border: '1px solid rgba(100,116,139,0.2)',
                        borderRadius: 4, padding: '1px 5px', fontSize: '0.68rem',
                    }}>
                        Sin validar
                    </span>
                ) : null}

                {saturationGrowing && (
                    <span style={{
                        display: 'inline-flex', alignItems: 'center', gap: 3,
                        background: 'rgba(239,68,68,0.12)', color: '#f87171',
                        border: '1px solid rgba(239,68,68,0.25)',
                        borderRadius: 4, padding: '1px 5px', fontSize: '0.68rem', fontWeight: 600,
                    }}>
                        <AlertTriangle size={9} /> Saturandose
                    </span>
                )}
            </div>
        </div>
    );
};

// ----------------------------------------------------------------
// Componente principal GoldMine
// ----------------------------------------------------------------
const GoldMine = () => {
    const [opportunities, setOpportunities] = useState([]);
    const [loading, setLoading] = useState(false);
    const [categories, setCategories] = useState([]);

    // Filtros
    const [search, setSearch] = useState('');
    const [competitorRange, setCompetitorRange] = useState('0-1000');
    const [selectedCompetitor, setSelectedCompetitor] = useState(null);
    const [selectedCategory, setSelectedCategory] = useState('all');
    const [minPrice, setMinPrice] = useState('');
    const [maxPrice, setMaxPrice] = useState('');

    // Visual Search State
    const [visualImage, setVisualImage] = useState(null);
    const [isVisualMode, setIsVisualMode] = useState(false);

    // Paginación
    const [currentPage, setCurrentPage] = useState(1);
    const [totalResults, setTotalResults] = useState(0);
    const [competitorStats, setCompetitorStats] = useState({});
    const ITEMS_PER_PAGE = 20;

    // Cargar Categorías al inicio
    useEffect(() => {
        fetchCategories().then(setCategories).catch(() => setCategories([]));
    }, []);

    const loadData = useCallback(async (page = 1) => {
        if (isVisualMode) return;

        setLoading(true);
        try {
            const [min, max] = competitorRange.split('-').map(Number);
            const offset = (page - 1) * ITEMS_PER_PAGE;

            const params = {
                q: search,
                category: selectedCategory,
                min_comp: min,
                max_comp: max,
                limit: ITEMS_PER_PAGE,
                offset: offset,
            };

            if (minPrice && Number(minPrice) > 0) params.min_price = minPrice;
            if (maxPrice && Number(maxPrice) > 0) params.max_price = maxPrice;

            const newData = await fetchGoldMine(params);

            setOpportunities(newData);
            setCurrentPage(page);

            if (newData.length < ITEMS_PER_PAGE) {
                setTotalResults(offset + newData.length);
            } else {
                setTotalResults((page + 10) * ITEMS_PER_PAGE);
            }
        } catch {
            console.error("Failed to load gold mine");
        } finally {
            setLoading(false);
        }
    }, [search, competitorRange, selectedCategory, minPrice, maxPrice, isVisualMode]);

    useEffect(() => {
        if (!isVisualMode) {
            const timer = setTimeout(() => {
                loadData(1);
            }, 500);
            return () => clearTimeout(timer);
        }
    }, [search, competitorRange, selectedCategory, minPrice, maxPrice, isVisualMode, loadData]);

    // Cargar Estadísticas Globales
    useEffect(() => {
        if (isVisualMode) return;

        const loadStats = async () => {
            try {
                const params = { q: search, category: selectedCategory };
                if (minPrice && Number(minPrice) > 0) params.min_price = minPrice;
                if (maxPrice && Number(maxPrice) > 0) params.max_price = maxPrice;

                const globalStats = await fetchGoldMineStats(params);
                setCompetitorStats(globalStats);
            } catch {
                console.error("Error loading stats");
            }
        };

        const timer = setTimeout(loadStats, 500);
        return () => clearTimeout(timer);
    }, [search, selectedCategory, minPrice, maxPrice, isVisualMode]);

    const handleImageUpload = async (e) => {
        const file = e.target.files[0];
        if (!file) return;

        setLoading(true);
        setIsVisualMode(true);
        setVisualImage(URL.createObjectURL(file));
        setOpportunities([]);

        try {
            const results = await searchVisualGoldMine(file);
            setOpportunities(results);
            setTotalResults(results.length);
        } catch (err) {
            console.error(err);
            alert("Error en búsqueda visual");
            setIsVisualMode(false);
            setVisualImage(null);
            loadData(1);
        } finally {
            setLoading(false);
        }
    };

    const clearVisualSearch = () => {
        setVisualImage(null);
        setIsVisualMode(false);
        loadData(1);
    };

    return (
        <div className="dashboard-container">
            <div className="header-greeting">
                <h1 className="text-gradient">Gold Mine Hunter</h1>
                <p>Encuentra productos rentables. {isVisualMode ? "Modo: Busqueda Visual por IA" : "Score Ganador + validacion de mercado externo."}</p>
            </div>

            <GlassCard style={{ display: 'flex', gap: '1rem', padding: '1rem', alignItems: 'center', flexWrap: 'wrap', marginBottom: '1rem' }}>
                <div style={{ marginRight: '1rem' }}>
                    <input type="file" id="visual-upload" style={{ display: 'none' }} accept="image/*" onChange={handleImageUpload} />
                    {!isVisualMode ? (
                        <label htmlFor="visual-upload" className="btn-secondary" style={{ display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
                            <Camera size={18} />
                            <span>Visual Search</span>
                        </label>
                    ) : (
                        <button onClick={clearVisualSearch} className="btn-secondary" style={{ background: '#ef4444', borderColor: '#ef4444', color: 'white', display: 'flex', alignItems: 'center', gap: 6 }}>
                            <X size={18} />
                            <span>Limpiar imagen</span>
                        </button>
                    )}
                </div>

                {isVisualMode && visualImage && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <img src={visualImage} alt="preview" style={{ width: 42, height: 42, borderRadius: 10, objectFit: 'cover', border: '1px solid rgba(255,255,255,0.12)' }} />
                        <span style={{ color: '#94a3b8', fontSize: '0.85rem' }}>Imagen cargada</span>
                    </div>
                )}

                <div style={{ position: 'relative', flex: 1, opacity: isVisualMode ? 0.5 : 1 }}>
                    <Search size={18} style={{ position: 'absolute', left: 12, top: 10, color: '#94a3b8' }} />
                    <input
                        type="text"
                        placeholder="Buscar producto por nombre..."
                        value={search}
                        disabled={isVisualMode}
                        onChange={(e) => setSearch(e.target.value)}
                        className="glass-select"
                        style={{ width: '100%', paddingLeft: 40 }}
                    />
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginLeft: 'auto', opacity: isVisualMode ? 0.5 : 1, flexWrap: 'wrap' }}>
                    <Filter size={18} color="#94a3b8" />

                    <select value={selectedCategory} onChange={(e) => setSelectedCategory(e.target.value)} disabled={isVisualMode} className="glass-select" style={{ maxWidth: 150 }}>
                        <option value="all">Todas las Categorías</option>
                        {categories.map(c => (
                            <option key={c.id} value={c.id}>{c.name}</option>
                        ))}
                    </select>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                        <span style={{ fontSize: '0.85rem', color: '#94a3b8', marginLeft: '0.5rem' }}>Precio:</span>
                        <input type="number" placeholder="Min" value={minPrice} onChange={(e) => setMinPrice(e.target.value)} disabled={isVisualMode} className="glass-select" style={{ width: '90px', padding: '0.4rem 0.5rem', fontSize: '0.85rem' }} />
                        <span style={{ color: '#64748b' }}>-</span>
                        <input type="number" placeholder="Max" value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} disabled={isVisualMode} className="glass-select" style={{ width: '90px', padding: '0.4rem 0.5rem', fontSize: '0.85rem' }} />
                    </div>
                </div>
            </GlassCard>

            {/* Distribución de Competidores */}
            {!loading && !isVisualMode && Object.keys(competitorStats).length > 0 && (
                <GlassCard style={{ marginBottom: '1rem', padding: '0.75rem 1rem' }}>
                    <div className="custom-scrollbar" style={{ display: 'flex', overflowX: 'auto', gap: '1.5rem', alignItems: 'center', paddingBottom: '0.75rem' }}>
                        <div
                            onClick={() => { setSelectedCompetitor(null); setCompetitorRange('0-1000'); }}
                            className={`competitor-filter-item ${selectedCompetitor === null ? 'selected' : ''}`}
                        >
                            <div className="filter-icon-wrapper" style={{ borderColor: selectedCompetitor === null ? '#6366f1' : 'transparent' }}>
                                <Users size={18} color={selectedCompetitor === null ? '#6366f1' : '#94a3b8'} />
                            </div>
                            <div className="filter-text">
                                <span className="title">Todos</span>
                                <span className="subtitle">{totalResults}</span>
                            </div>
                        </div>

                        <div style={{ width: 1, height: '30px', background: 'rgba(255,255,255,0.08)' }} />

                        {Object.entries(competitorStats)
                            .sort((a, b) => Number(a[0]) - Number(b[0]))
                            .map(([competitors, count]) => {
                                const compNum = Number(competitors);
                                const isSelected = selectedCompetitor === compNum;
                                const iconColor = compNum > 5 ? '#ef4444' : (compNum > 2 ? '#f59e0b' : '#10b981');

                                return (
                                    <div
                                        key={competitors}
                                        onClick={() => { setSelectedCompetitor(compNum); setCompetitorRange(`${compNum}-${compNum}`); }}
                                        className={`competitor-filter-item ${isSelected ? 'selected' : ''}`}
                                    >
                                        <div className="filter-icon-wrapper" style={{
                                            background: isSelected ? `rgba(${compNum > 5 ? '239, 68, 68' : (compNum > 2 ? '245, 158, 11' : '16, 185, 129')}, 0.15)` : 'rgba(255,255,255,0.03)',
                                            boxShadow: isSelected ? `0 0 10px ${iconColor}40` : 'none',
                                        }}>
                                            <Users size={18} color={iconColor} />
                                        </div>
                                        <div className="filter-text">
                                            <span className="title" style={{ color: iconColor }}>{compNum} Comp.</span>
                                            <span className="subtitle">{count}</span>
                                        </div>
                                    </div>
                                );
                            })}
                    </div>
                </GlassCard>
            )}

            <GlassCard padding="0">
                {!loading && opportunities.length > 0 && (
                    <div style={{ padding: '1rem', borderBottom: '1px solid rgba(255,255,255,0.1)', color: '#94a3b8', fontSize: '0.9rem' }}>
                        Mostrando {((currentPage - 1) * ITEMS_PER_PAGE) + 1} - {Math.min(currentPage * ITEMS_PER_PAGE, totalResults)} de {totalResults}+ resultados
                    </div>
                )}

                <div style={{ overflowX: 'auto' }}>
                    <table className="glass-table">
                        <thead>
                            <tr>
                                <th>Imagen</th>
                                <th>Producto</th>
                                <th>Precio</th>
                                <th>{isVisualMode ? "Similitud" : "Score Ganador"}</th>
                                {!isVisualMode && <th>Mercado Externo</th>}
                                <th>Margen</th>
                                <th>Proveedor</th>
                                <th>Competidores</th>
                                <th>Saturacion</th>
                                <th>Accion</th>
                            </tr>
                        </thead>
                        <tbody>
                            {opportunities.map((op, idx) => (
                                <tr key={`${op.id}-${idx}`}>
                                    <td>
                                        <div style={{ width: 50, height: 50, borderRadius: 8, overflow: 'hidden', background: '#222' }}>
                                            {op.image ? (
                                                <LazyImage src={op.image} alt="" style={{ width: '100%', height: '100%' }} />
                                            ) : (
                                                <ShoppingBag size={24} style={{ margin: 12, color: '#666' }} />
                                            )}
                                        </div>
                                    </td>
                                    <td style={{ maxWidth: 260 }}>
                                        <div style={{ fontWeight: 600, color: '#fff', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{op.title}</div>
                                        <div style={{ fontSize: '0.72rem', color: '#64748b' }}>ID: {op.id}</div>
                                    </td>
                                    <td style={{ fontWeight: 'bold' }}>${parseInt(op.price || 0).toLocaleString()}</td>
                                    <td style={{ minWidth: 130 }}>
                                        {isVisualMode ? (
                                            <span className="badge" style={{ background: '#3b82f6', color: 'white' }}>{op.similarity}</span>
                                        ) : (
                                            <WinnerScoreBar
                                                score={op.winner_score || 0}
                                                breakdown={op.winner_score_breakdown || {}}
                                            />
                                        )}
                                    </td>
                                    {!isVisualMode && (
                                        <td style={{ minWidth: 140 }}>
                                            <MarketOpportunityBar
                                                score={op.market_opportunity_score || 0}
                                                breakdown={op.market_opportunity_breakdown || {}}
                                                isValidated={op.is_market_validated || false}
                                                saturationGrowing={
                                                    op.market_opportunity_breakdown &&
                                                    op.market_opportunity_breakdown.saturation_growing === true
                                                }
                                            />
                                        </td>
                                    )}
                                    <td>
                                        <span className="badge badge-success">{op.profit_margin}%</span>
                                    </td>
                                    <td style={{ fontSize: '0.85rem', color: '#cbd5e1' }}>{op.supplier}</td>
                                    <td>
                                        <CompetitorBadge count={op.competitors} />
                                    </td>
                                    <td>
                                        <span style={{ color: op.saturation === 'ALTA' ? '#ef4444' : (op.saturation === 'MEDIA' ? '#f59e0b' : '#10b981'), fontWeight: 500 }}>
                                            {op.saturation || 'BAJA'}
                                        </span>
                                    </td>
                                    <td>
                                        <button
                                            className="btn-primary"
                                            onClick={() => window.open(`https://marketplace.example.com/products/${op.id}`, '_blank')}
                                            style={{ padding: '0.4rem 0.8rem', fontSize: '0.75rem' }}
                                        >
                                            View on marketplace
                                        </button>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>

                {loading && (
                    <div style={{ textAlign: 'center', padding: '2rem', color: '#ccc' }}>
                        {isVisualMode ? "Analizando imagen..." : "Cargando datos..."}
                    </div>
                )}

                {!loading && opportunities.length === 0 && (
                    <div style={{ textAlign: 'center', padding: '3rem', color: '#94a3b8' }}>
                        {isVisualMode ? (
                            "No se encontraron productos similares visualmente."
                        ) : (
                            <div>
                                <TrendingUp size={48} color="#4b5563" style={{ marginBottom: '1rem' }} />
                                <p style={{ fontSize: '1.1rem', marginBottom: '0.5rem' }}>Aun no hay candidatos ganadores.</p>
                                <p style={{ fontSize: '0.85rem', color: '#64748b' }}>El pipeline de productos ganadores debe completar al menos un ciclo para mostrar resultados.</p>
                            </div>
                        )}
                    </div>
                )}

                {!loading && !isVisualMode && opportunities.length > 0 && (
                    <Pagination
                        currentPage={currentPage}
                        totalResults={totalResults}
                        itemsPerPage={ITEMS_PER_PAGE}
                        onPageChange={loadData}
                    />
                )}
            </GlassCard>

            <style jsx>{`
                .competitor-filter-item {
                    display: flex; flex-direction: column; align-items: center; gap: 0.25rem;
                    cursor: pointer; opacity: 0.6; padding-bottom: 0.5rem;
                    transition: all 0.2s; min-width: 70px; border-bottom: 2px solid transparent;
                }
                .competitor-filter-item.selected {
                    opacity: 1; transform: scale(1.05);
                }
                .filter-icon-wrapper {
                    width: 36px; height: 36px; border-radius: 50%;
                    display: flex; align-items: center; justify-content: center;
                    border: 2px solid transparent;
                }
                .filter-text { display: flex; flex-direction: column; align-items: center; line-height: 1.1; }
                .title { font-weight: 600; color: #fff; font-size: 0.85rem; }
                .subtitle { font-size: 0.7rem; color: #64748b; }
            `}</style>
        </div>
    );
};

export default GoldMine;
