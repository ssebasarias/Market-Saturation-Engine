/**
 * ClusterAudit.jsx — UI tipo Tinder para auditoría humana de clusters
 * Fase 7 — winner-v2
 *
 * Flujo: GET /api/admin/cluster-audit/next/ → muestra par
 *        Botones MATCH / NO MATCH / NO SE / SALTAR
 *        POST /api/admin/cluster-audit/decide/ → persiste en AIFeedback → trae siguiente par
 */
import React, { useEffect, useState, useCallback } from 'react';
import { CheckCircle2, XCircle, HelpCircle, SkipForward, ShoppingBag, Layers, RefreshCw, Info } from 'lucide-react';
import { fetchClusterAuditNext, submitClusterAuditDecision } from '../services/api';
import { authFetch } from '../services/api';
import { API_BASE_URL } from '../config/constants';

// ----------------------------------------------------------------
// Sub-componentes
// ----------------------------------------------------------------

const ProductCard = ({ product, side }) => {
    if (!product) return (
        <div style={styles.productCard}>
            <div style={{ ...styles.imagePlaceholder, fontSize: '0.9rem', color: '#64748b' }}>
                <ShoppingBag size={40} color="#374151" style={{ marginBottom: 8 }} />
                <span>Sin producto</span>
            </div>
        </div>
    );

    const priceFormatted = product.price != null
        ? `$${parseInt(product.price).toLocaleString('es-CO')}`
        : 'Sin precio';

    return (
        <div style={styles.productCard}>
            {/* Etiqueta lado */}
            <div style={{
                ...styles.sideLabel,
                background: side === 'A' ? 'rgba(99,102,241,0.15)' : 'rgba(16,185,129,0.15)',
                color: side === 'A' ? '#a5b4fc' : '#6ee7b7',
                borderColor: side === 'A' ? 'rgba(99,102,241,0.3)' : 'rgba(16,185,129,0.3)',
            }}>
                {side === 'A' ? 'Producto A' : 'Candidato B'}
            </div>

            {/* Imagen */}
            <div style={styles.imageWrapper}>
                {product.image ? (
                    <img
                        src={product.image}
                        alt={product.title}
                        style={styles.image}
                        onError={(e) => { e.target.style.display = 'none'; }}
                    />
                ) : (
                    <div style={styles.imagePlaceholder}>
                        <ShoppingBag size={40} color="#374151" />
                    </div>
                )}
            </div>

            {/* Info del producto */}
            <div style={styles.productInfo}>
                <h3 style={styles.productTitle}>{product.title || 'Sin título'}</h3>
                <div style={styles.productMeta}>
                    <span style={styles.priceTag}>{priceFormatted}</span>
                    {product.supplier && (
                        <span style={styles.supplierTag}>{product.supplier}</span>
                    )}
                </div>
                <div style={{ fontSize: '0.72rem', color: '#475569', marginTop: 4 }}>
                    ID: {product.id}
                    {product.cluster_id && (
                        <span style={{ marginLeft: 8, color: '#6366f1' }}>
                            Cluster #{product.cluster_id}
                        </span>
                    )}
                </div>
            </div>
        </div>
    );
};

const ScoreContext = ({ context }) => {
    if (!context) return null;
    const { visual_score, text_score, final_score, match_method } = context;
    const hasScores = visual_score != null || text_score != null || final_score != null;

    return (
        <div style={styles.contextPanel}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem', color: '#94a3b8', fontSize: '0.8rem' }}>
                <Info size={13} />
                <span>Scores del clusterizador</span>
            </div>
            {match_method && (
                <span style={styles.methodBadge}>{match_method}</span>
            )}
            {hasScores && (
                <div style={{ display: 'flex', gap: '1rem', marginTop: '0.5rem', flexWrap: 'wrap' }}>
                    {visual_score != null && (
                        <ScorePill label="Visual" value={visual_score} />
                    )}
                    {text_score != null && (
                        <ScorePill label="Texto" value={text_score} />
                    )}
                    {final_score != null && (
                        <ScorePill label="Final" value={final_score} color="#6366f1" />
                    )}
                </div>
            )}
        </div>
    );
};

const ScorePill = ({ label, value, color }) => {
    const pct = Math.round((value || 0) * 100);
    const c = color || (pct >= 70 ? '#10b981' : pct >= 45 ? '#f59e0b' : '#ef4444');
    return (
        <div style={{ textAlign: 'center' }}>
            <div style={{ fontSize: '0.68rem', color: '#64748b', marginBottom: 2 }}>{label}</div>
            <div style={{ fontWeight: 700, color: c, fontSize: '1rem' }}>{pct}%</div>
        </div>
    );
};

const NotesInput = ({ value, onChange }) => (
    <div style={{ marginTop: '0.75rem' }}>
        <textarea
            placeholder="Notas opcionales (p.ej. colores distintos, marca diferente...)"
            value={value}
            onChange={(e) => onChange(e.target.value)}
            rows={2}
            style={{
                width: '100%',
                background: 'rgba(255,255,255,0.04)',
                border: '1px solid rgba(255,255,255,0.1)',
                borderRadius: 8,
                color: '#e2e8f0',
                padding: '0.5rem 0.75rem',
                fontSize: '0.82rem',
                resize: 'vertical',
                fontFamily: 'inherit',
                outline: 'none',
                boxSizing: 'border-box',
            }}
        />
    </div>
);

// ----------------------------------------------------------------
// Hook de estadísticas del día (consulta /api/cluster-lab/stats/)
// ----------------------------------------------------------------
const useAuditStats = () => {
    const [stats, setStats] = useState({ xp_today: 0, xp_audits: 0 });

    const reload = useCallback(async () => {
        try {
            const res = await authFetch(`${API_BASE_URL}/cluster-lab/stats/`);
            if (res.ok) {
                const data = await res.json();
                setStats(data);
            }
        } catch {
            // no critical
        }
    }, []);

    useEffect(() => { reload(); }, [reload]);
    return { stats, reload };
};

// ----------------------------------------------------------------
// Componente principal
// ----------------------------------------------------------------
const ClusterAudit = () => {
    const [pair, setPair] = useState(null);        // par actual o null
    const [empty, setEmpty] = useState(false);     // sin pares pendientes
    const [loadingPair, setLoadingPair] = useState(true);
    const [submitting, setSubmitting] = useState(false);
    const [notes, setNotes] = useState('');
    const [lastResult, setLastResult] = useState(null); // feedback del último envío
    const { stats, reload: reloadStats } = useAuditStats();

    const loadNextPair = useCallback(async (dataFromResponse) => {
        if (dataFromResponse) {
            // Ya tenemos el siguiente par incrustado en la respuesta del decide
            if (dataFromResponse.empty) {
                setPair(null);
                setEmpty(true);
            } else {
                setPair(dataFromResponse);
                setEmpty(false);
            }
            setNotes('');
            return;
        }
        setLoadingPair(true);
        try {
            const data = await fetchClusterAuditNext();
            if (data.empty) {
                setPair(null);
                setEmpty(true);
            } else {
                setPair(data);
                setEmpty(false);
            }
            setNotes('');
        } catch (err) {
            console.error('Error cargando par:', err);
            setEmpty(true);
        } finally {
            setLoadingPair(false);
        }
    }, []);

    useEffect(() => {
        loadNextPair(null);
    }, [loadNextPair]);

    const handleDecision = async (matchDecision) => {
        if (!pair || submitting) return;
        const feedback = matchDecision === 'MATCH' ? 'CORRECT' : 'INCORRECT';
        setSubmitting(true);
        setLastResult(null);
        try {
            const result = await submitClusterAuditDecision({
                product_id: pair.product.id,
                candidate_id: pair.candidate.id,
                decision: feedback,
                match_decision: matchDecision,   // MATCH | NO_MATCH | UNSURE
                notes,
                source: pair.source || '',
                context: pair.context || {},
            });
            setLastResult({ ok: true, id: result.feedback_id, decision: matchDecision });
            await reloadStats();
            // El backend incrusta el siguiente par en result.next
            await loadNextPair(result.next);
        } catch (err) {
            setLastResult({ ok: false, error: err.message });
        } finally {
            setSubmitting(false);
        }
    };

    const handleSkip = () => loadNextPair(null);

    // ----------------------------------------------------------------
    // Render
    // ----------------------------------------------------------------
    return (
        <div style={styles.container}>
            {/* Header con métricas */}
            <div style={styles.header}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    <Layers size={28} color="#6366f1" />
                    <div>
                        <h1 style={styles.pageTitle}>Auditoria de Clusters</h1>
                        <p style={styles.pageSubtitle}>Confirma si dos productos son el mismo. Tu feedback entrena el Decider.</p>
                    </div>
                </div>
                <div style={styles.statsRow}>
                    <StatChip label="Auditados hoy" value={stats.xp_today || 0} color="#6366f1" />
                    <StatChip label="Total auditados" value={stats.xp_audits || 0} color="#10b981" />
                </div>
            </div>

            {/* Feedback del ultimo envio */}
            {lastResult && (
                <div style={{
                    ...styles.feedbackBanner,
                    background: lastResult.ok ? 'rgba(16,185,129,0.12)' : 'rgba(239,68,68,0.12)',
                    borderColor: lastResult.ok ? 'rgba(16,185,129,0.3)' : 'rgba(239,68,68,0.3)',
                }}>
                    {lastResult.ok ? (
                        <span style={{ color: '#6ee7b7' }}>
                            Decision guardada correctamente (ID #{lastResult.id}).
                            {lastResult.decision === 'MATCH' && ' Registrado como MATCH.'}
                            {lastResult.decision === 'NO_MATCH' && ' Registrado como NO MATCH.'}
                            {lastResult.decision === 'UNSURE' && ' Registrado como NO SE.'}
                        </span>
                    ) : (
                        <span style={{ color: '#fca5a5' }}>Error: {lastResult.error}</span>
                    )}
                </div>
            )}

            {/* Estado: cargando */}
            {loadingPair && (
                <div style={styles.emptyState}>
                    <RefreshCw size={40} color="#6366f1" style={{ animation: 'spin 1s linear infinite' }} />
                    <p>Cargando siguiente par...</p>
                    <style>{`@keyframes spin { 100% { transform: rotate(360deg); } }`}</style>
                </div>
            )}

            {/* Estado: sin pares */}
            {!loadingPair && empty && (
                <div style={styles.emptyState}>
                    <CheckCircle2 size={52} color="#10b981" style={{ marginBottom: '1rem' }} />
                    <h2 style={{ color: '#fff', marginBottom: '0.5rem' }}>Todo auditado por ahora</h2>
                    <p style={{ color: '#64748b', maxWidth: 400, textAlign: 'center' }}>
                        No hay pares pendientes de auditoria. Cuando el clusterizador genere nuevos candidatos en zona gris apareceran aqui.
                    </p>
                    <button
                        onClick={() => loadNextPair(null)}
                        style={{ ...styles.btnPrimary, marginTop: '1.5rem' }}
                    >
                        <RefreshCw size={16} />
                        Revisar de nuevo
                    </button>
                </div>
            )}

            {/* Par de productos */}
            {!loadingPair && !empty && pair && (
                <div style={styles.auditArea}>
                    {/* Etiqueta de fuente */}
                    {pair.source && (
                        <div style={{ textAlign: 'center', marginBottom: '0.5rem' }}>
                            <span style={styles.sourceBadge}>
                                {pair.source === 'membership' ? 'NEEDS_AUDIT membership' : 'Decision Log zona gris'}
                                {' — '}
                                <span style={{ opacity: 0.7 }}>{pair.pair_id}</span>
                            </span>
                        </div>
                    )}

                    {/* Tarjetas side by side */}
                    <div style={styles.cardsRow}>
                        <ProductCard product={pair.product} side="A" />

                        <div style={styles.vsColumn}>
                            <div style={styles.vsBadge}>VS</div>
                            <ScoreContext context={pair.context} />
                        </div>

                        <ProductCard product={pair.candidate} side="B" />
                    </div>

                    {/* Notas */}
                    <div style={{ maxWidth: 700, margin: '0 auto', padding: '0 1rem' }}>
                        <NotesInput value={notes} onChange={setNotes} />
                    </div>

                    {/* Pregunta central */}
                    <div style={styles.questionRow}>
                        <span style={styles.questionText}>Son el mismo producto?</span>
                    </div>

                    {/* Botones de decision */}
                    <div style={styles.buttonsRow}>
                        <DecisionButton
                            icon={<CheckCircle2 size={22} />}
                            label="MATCH"
                            sublabel="Son el mismo"
                            color="#10b981"
                            hoverColor="rgba(16,185,129,0.15)"
                            borderColor="rgba(16,185,129,0.4)"
                            disabled={submitting}
                            onClick={() => handleDecision('MATCH')}
                        />
                        <DecisionButton
                            icon={<XCircle size={22} />}
                            label="NO MATCH"
                            sublabel="Son distintos"
                            color="#ef4444"
                            hoverColor="rgba(239,68,68,0.15)"
                            borderColor="rgba(239,68,68,0.4)"
                            disabled={submitting}
                            onClick={() => handleDecision('NO_MATCH')}
                        />
                        <DecisionButton
                            icon={<HelpCircle size={22} />}
                            label="NO SE"
                            sublabel="Zona gris"
                            color="#f59e0b"
                            hoverColor="rgba(245,158,11,0.15)"
                            borderColor="rgba(245,158,11,0.4)"
                            disabled={submitting}
                            onClick={() => handleDecision('UNSURE')}
                        />
                        <DecisionButton
                            icon={<SkipForward size={20} />}
                            label="SALTAR"
                            sublabel="Sin decision"
                            color="#64748b"
                            hoverColor="rgba(100,116,139,0.1)"
                            borderColor="rgba(100,116,139,0.25)"
                            disabled={submitting}
                            onClick={handleSkip}
                        />
                    </div>

                    {submitting && (
                        <div style={{ textAlign: 'center', color: '#94a3b8', fontSize: '0.85rem', marginTop: '0.5rem' }}>
                            Guardando decision...
                        </div>
                    )}
                </div>
            )}
        </div>
    );
};

// ----------------------------------------------------------------
// DecisionButton
// ----------------------------------------------------------------
const DecisionButton = ({ icon, label, sublabel, color, hoverColor, borderColor, disabled, onClick }) => {
    const [hovered, setHovered] = useState(false);
    return (
        <button
            onClick={onClick}
            disabled={disabled}
            onMouseEnter={() => setHovered(true)}
            onMouseLeave={() => setHovered(false)}
            style={{
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: '0.3rem',
                padding: '1rem 1.5rem',
                background: hovered ? hoverColor : 'rgba(255,255,255,0.03)',
                border: `2px solid ${hovered ? color : borderColor}`,
                borderRadius: 12,
                color,
                cursor: disabled ? 'not-allowed' : 'pointer',
                opacity: disabled ? 0.5 : 1,
                transition: 'all 0.18s',
                minWidth: 110,
                fontFamily: 'inherit',
                transform: hovered && !disabled ? 'translateY(-2px)' : 'none',
                boxShadow: hovered && !disabled ? `0 4px 20px ${color}30` : 'none',
            }}
        >
            {icon}
            <span style={{ fontWeight: 700, fontSize: '0.9rem' }}>{label}</span>
            <span style={{ fontSize: '0.7rem', color: '#64748b', fontWeight: 400 }}>{sublabel}</span>
        </button>
    );
};

const StatChip = ({ label, value, color }) => (
    <div style={{
        background: 'rgba(255,255,255,0.04)',
        border: '1px solid rgba(255,255,255,0.08)',
        borderRadius: 8,
        padding: '0.4rem 0.9rem',
        textAlign: 'center',
    }}>
        <div style={{ fontWeight: 700, fontSize: '1.2rem', color }}>{value}</div>
        <div style={{ fontSize: '0.7rem', color: '#64748b', marginTop: 1 }}>{label}</div>
    </div>
);

// ----------------------------------------------------------------
// Estilos
// ----------------------------------------------------------------
const styles = {
    container: {
        padding: '1.5rem 2rem',
        maxWidth: 1200,
        margin: '0 auto',
        color: '#fff',
        minHeight: '60vh',
    },
    header: {
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'flex-start',
        marginBottom: '1.5rem',
        flexWrap: 'wrap',
        gap: '1rem',
    },
    pageTitle: {
        fontSize: '1.6rem',
        fontWeight: 700,
        color: '#f1f5f9',
        margin: 0,
    },
    pageSubtitle: {
        color: '#64748b',
        fontSize: '0.88rem',
        margin: '0.2rem 0 0',
    },
    statsRow: {
        display: 'flex',
        gap: '0.75rem',
        alignItems: 'center',
    },
    feedbackBanner: {
        borderRadius: 8,
        border: '1px solid',
        padding: '0.6rem 1rem',
        marginBottom: '1rem',
        fontSize: '0.85rem',
    },
    emptyState: {
        textAlign: 'center',
        padding: '4rem 2rem',
        color: '#94a3b8',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
    },
    auditArea: {
        display: 'flex',
        flexDirection: 'column',
        gap: '1rem',
    },
    sourceBadge: {
        background: 'rgba(99,102,241,0.1)',
        border: '1px solid rgba(99,102,241,0.25)',
        borderRadius: 20,
        padding: '0.25rem 0.75rem',
        fontSize: '0.72rem',
        color: '#94a3b8',
    },
    cardsRow: {
        display: 'flex',
        gap: '1rem',
        alignItems: 'flex-start',
        justifyContent: 'center',
        flexWrap: 'wrap',
    },
    productCard: {
        flex: '1 1 280px',
        maxWidth: 380,
        background: 'rgba(255,255,255,0.03)',
        border: '1px solid rgba(255,255,255,0.08)',
        borderRadius: 14,
        overflow: 'hidden',
        position: 'relative',
    },
    sideLabel: {
        position: 'absolute',
        top: 10,
        left: 10,
        borderRadius: 20,
        border: '1px solid',
        padding: '0.2rem 0.6rem',
        fontSize: '0.72rem',
        fontWeight: 600,
        zIndex: 1,
    },
    imageWrapper: {
        width: '100%',
        height: 220,
        background: '#111827',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        overflow: 'hidden',
    },
    image: {
        width: '100%',
        height: '100%',
        objectFit: 'contain',
    },
    imagePlaceholder: {
        width: '100%',
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        color: '#374151',
    },
    productInfo: {
        padding: '0.9rem 1rem',
    },
    productTitle: {
        fontSize: '0.95rem',
        fontWeight: 600,
        color: '#f1f5f9',
        margin: '0 0 0.5rem',
        lineHeight: 1.35,
    },
    productMeta: {
        display: 'flex',
        gap: '0.5rem',
        alignItems: 'center',
        flexWrap: 'wrap',
    },
    priceTag: {
        fontWeight: 700,
        fontSize: '1rem',
        color: '#10b981',
    },
    supplierTag: {
        fontSize: '0.75rem',
        color: '#64748b',
        background: 'rgba(255,255,255,0.05)',
        borderRadius: 4,
        padding: '0.1rem 0.4rem',
    },
    vsColumn: {
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'flex-start',
        paddingTop: '4rem',
        gap: '1rem',
        minWidth: 80,
    },
    vsBadge: {
        background: 'rgba(99,102,241,0.15)',
        border: '2px solid rgba(99,102,241,0.4)',
        borderRadius: '50%',
        width: 48,
        height: 48,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontWeight: 800,
        fontSize: '0.9rem',
        color: '#a5b4fc',
        letterSpacing: 1,
    },
    contextPanel: {
        background: 'rgba(255,255,255,0.03)',
        border: '1px solid rgba(255,255,255,0.08)',
        borderRadius: 8,
        padding: '0.7rem',
        maxWidth: 160,
        textAlign: 'center',
    },
    methodBadge: {
        background: 'rgba(99,102,241,0.1)',
        border: '1px solid rgba(99,102,241,0.25)',
        borderRadius: 4,
        padding: '0.15rem 0.5rem',
        fontSize: '0.68rem',
        color: '#a5b4fc',
    },
    questionRow: {
        textAlign: 'center',
        marginTop: '0.5rem',
    },
    questionText: {
        fontSize: '1.15rem',
        fontWeight: 600,
        color: '#e2e8f0',
    },
    buttonsRow: {
        display: 'flex',
        gap: '1rem',
        justifyContent: 'center',
        flexWrap: 'wrap',
        marginTop: '0.5rem',
        paddingBottom: '2rem',
    },
    btnPrimary: {
        display: 'flex',
        alignItems: 'center',
        gap: '0.5rem',
        padding: '0.6rem 1.2rem',
        background: 'rgba(99,102,241,0.15)',
        border: '1px solid rgba(99,102,241,0.4)',
        borderRadius: 8,
        color: '#a5b4fc',
        cursor: 'pointer',
        fontFamily: 'inherit',
        fontSize: '0.9rem',
        fontWeight: 600,
    },
};

export default ClusterAudit;
