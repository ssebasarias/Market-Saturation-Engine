/**
 * EvalAnnotation.jsx — UI tipo Tinder para anotación del set de evaluación
 * Sprint 0 — winner-v2
 *
 * Flujo: GET /api/admin/eval-annotation/next/ → muestra par
 *        Botones MATCH / NO_MATCH / AMBIGUO
 *        POST /api/admin/eval-annotation/decide/ → persiste en WinnerProductsEvalPair → siguiente par
 */
import React, { useEffect, useState, useCallback } from 'react';
import { CheckCircle2, XCircle, HelpCircle, ShoppingBag, RefreshCw, Info, Weight, Tag } from 'lucide-react';
import { fetchEvalAnnotationNext, submitEvalAnnotationDecision } from '../services/api';

// ----------------------------------------------------------------
// Sub-componente: ProductCard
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

    const weightFormatted = product.weight != null
        ? `${parseFloat(product.weight).toFixed(2)} kg`
        : null;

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
                <h3 style={styles.productTitle}>{product.title || 'Sin titulo'}</h3>
                <div style={styles.productMeta}>
                    <span style={styles.priceTag}>{priceFormatted}</span>
                    {product.supplier && (
                        <span style={styles.supplierTag}>{product.supplier}</span>
                    )}
                </div>
                {/* Peso — clave para corner-cases */}
                {weightFormatted && (
                    <div style={styles.weightRow}>
                        <Weight size={12} color="#94a3b8" />
                        <span style={styles.weightText}>{weightFormatted}</span>
                    </div>
                )}
                <div style={{ fontSize: '0.72rem', color: '#475569', marginTop: 4 }}>
                    ID: {product.id}
                </div>
            </div>
        </div>
    );
};

// ----------------------------------------------------------------
// Sub-componente: PairContext (tier + fuente)
// ----------------------------------------------------------------

const PairContext = ({ difficulty_tier, candidate_source }) => {
    if (!difficulty_tier && !candidate_source) return null;

    const tierColor = {
        easy: '#10b981',
        corner_case: '#f59e0b',
        unseen: '#6366f1',
    }[difficulty_tier] || '#94a3b8';

    return (
        <div style={styles.contextPanel}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem', color: '#94a3b8', fontSize: '0.8rem' }}>
                <Info size={13} />
                <span>Contexto del par</span>
            </div>
            {difficulty_tier && (
                <div style={{ marginBottom: '0.35rem' }}>
                    <span style={{ fontSize: '0.68rem', color: '#64748b', display: 'block', marginBottom: 2 }}>Tier</span>
                    <span style={{
                        background: `${tierColor}20`,
                        border: `1px solid ${tierColor}50`,
                        borderRadius: 4,
                        padding: '0.15rem 0.5rem',
                        fontSize: '0.72rem',
                        color: tierColor,
                        fontWeight: 600,
                    }}>
                        {difficulty_tier}
                    </span>
                </div>
            )}
            {candidate_source && (
                <div>
                    <span style={{ fontSize: '0.68rem', color: '#64748b', display: 'block', marginBottom: 2 }}>Fuente</span>
                    <span style={{
                        background: 'rgba(99,102,241,0.1)',
                        border: '1px solid rgba(99,102,241,0.25)',
                        borderRadius: 4,
                        padding: '0.15rem 0.5rem',
                        fontSize: '0.68rem',
                        color: '#a5b4fc',
                    }}>
                        {candidate_source}
                    </span>
                </div>
            )}
        </div>
    );
};

// ----------------------------------------------------------------
// Sub-componente: ProgressBar
// ----------------------------------------------------------------

const ProgressBar = ({ progress }) => {
    if (!progress) return null;
    const { annotated, total, pending, by_tier } = progress;
    const pct = total > 0 ? Math.round((annotated / total) * 100) : 0;

    return (
        <div style={styles.progressContainer}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
                <span style={{ fontSize: '0.8rem', color: '#94a3b8' }}>
                    Progreso de anotacion
                </span>
                <span style={{ fontSize: '0.85rem', fontWeight: 700, color: '#f1f5f9' }}>
                    {annotated} / {total} ({pct}%)
                </span>
            </div>
            <div style={styles.progressTrack}>
                <div style={{ ...styles.progressFill, width: `${pct}%` }} />
            </div>
            {/* Desglose por tier */}
            {by_tier && Object.keys(by_tier).length > 0 && (
                <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.5rem', flexWrap: 'wrap' }}>
                    {Object.entries(by_tier).map(([tier, info]) => {
                        const tierColor = { easy: '#10b981', corner_case: '#f59e0b', unseen: '#6366f1' }[tier] || '#94a3b8';
                        const tierPct = info.total > 0 ? Math.round((info.annotated / info.total) * 100) : 0;
                        return (
                            <div key={tier} style={{ fontSize: '0.72rem', color: '#64748b', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                                <span style={{
                                    width: 8, height: 8, borderRadius: '50%',
                                    background: tierColor, display: 'inline-block', flexShrink: 0
                                }} />
                                <span style={{ color: tierColor, fontWeight: 600 }}>{tier}</span>
                                <span>{info.annotated}/{info.total} ({tierPct}%)</span>
                                <span style={{ color: '#374151' }}>· {info.pending} pendientes</span>
                            </div>
                        );
                    })}
                </div>
            )}
        </div>
    );
};

// ----------------------------------------------------------------
// Sub-componente: NotesInput
// ----------------------------------------------------------------

const NotesInput = ({ value, onChange }) => (
    <div style={{ marginTop: '0.75rem' }}>
        <textarea
            placeholder="Notas opcionales (p.ej. colores distintos, marca diferente, peso inconsistente...)"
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
                minWidth: 120,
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

// ----------------------------------------------------------------
// StatChip
// ----------------------------------------------------------------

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
// Componente principal: EvalAnnotation
// ----------------------------------------------------------------

const EvalAnnotation = () => {
    const [pair, setPair] = useState(null);
    const [empty, setEmpty] = useState(false);
    const [loadingPair, setLoadingPair] = useState(true);
    const [submitting, setSubmitting] = useState(false);
    const [notes, setNotes] = useState('');
    const [lastResult, setLastResult] = useState(null);
    const [progress, setProgress] = useState(null);

    const loadNextPair = useCallback(async (dataFromResponse) => {
        if (dataFromResponse !== undefined && dataFromResponse !== null) {
            // Siguiente par incrustado en la respuesta del decide
            if (dataFromResponse === null || dataFromResponse.empty) {
                setPair(null);
                setEmpty(true);
                if (dataFromResponse && dataFromResponse.progress) {
                    setProgress(dataFromResponse.progress);
                }
            } else {
                setPair(dataFromResponse);
                setEmpty(false);
                if (dataFromResponse.progress) {
                    setProgress(dataFromResponse.progress);
                }
            }
            setNotes('');
            return;
        }
        setLoadingPair(true);
        try {
            const data = await fetchEvalAnnotationNext();
            if (data.empty) {
                setPair(null);
                setEmpty(true);
                if (data.progress) setProgress(data.progress);
            } else {
                setPair(data);
                setEmpty(false);
                if (data.progress) setProgress(data.progress);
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
        loadNextPair(undefined);
    }, [loadNextPair]);

    const handleDecision = async (label) => {
        if (!pair || submitting) return;
        setSubmitting(true);
        setLastResult(null);
        try {
            const result = await submitEvalAnnotationDecision({
                pair_id: pair.pair_id,
                label,
                notes,
            });
            setLastResult({ ok: true, pair_id: result.pair_id, label });
            // El backend incrusta el siguiente par en result.next (null si no hay mas)
            await loadNextPair(result.next);
        } catch (err) {
            setLastResult({ ok: false, error: err.message });
        } finally {
            setSubmitting(false);
        }
    };

    const labelDisplay = {
        MATCH: 'MATCH',
        NO_MATCH: 'NO MATCH',
        AMBIGUOUS: 'AMBIGUO',
    };

    // ----------------------------------------------------------------
    // Render
    // ----------------------------------------------------------------
    return (
        <div style={styles.container}>
            {/* Header */}
            <div style={styles.header}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    <Tag size={28} color="#f59e0b" />
                    <div>
                        <h1 style={styles.pageTitle}>Anotacion de Set de Evaluacion (Sprint 0)</h1>
                        <p style={styles.pageSubtitle}>
                            Etiqueta si dos productos son el mismo. Estas anotaciones entrena y valida el Decider.
                        </p>
                    </div>
                </div>
                {progress && (
                    <div style={styles.statsRow}>
                        <StatChip label="Anotados" value={progress.annotated} color="#10b981" />
                        <StatChip label="Pendientes" value={progress.pending} color="#f59e0b" />
                        <StatChip label="Total" value={progress.total} color="#94a3b8" />
                    </div>
                )}
            </div>

            {/* Barra de progreso */}
            {progress && <ProgressBar progress={progress} />}

            {/* Feedback del ultimo envio */}
            {lastResult && (
                <div style={{
                    ...styles.feedbackBanner,
                    background: lastResult.ok ? 'rgba(16,185,129,0.12)' : 'rgba(239,68,68,0.12)',
                    borderColor: lastResult.ok ? 'rgba(16,185,129,0.3)' : 'rgba(239,68,68,0.3)',
                }}>
                    {lastResult.ok ? (
                        <span style={{ color: '#6ee7b7' }}>
                            Par #{lastResult.pair_id} guardado como{' '}
                            <strong>{labelDisplay[lastResult.label] || lastResult.label}</strong>.
                        </span>
                    ) : (
                        <span style={{ color: '#fca5a5' }}>Error: {lastResult.error}</span>
                    )}
                </div>
            )}

            {/* Estado: cargando */}
            {loadingPair && (
                <div style={styles.emptyState}>
                    <RefreshCw size={40} color="#f59e0b" style={{ animation: 'spin 1s linear infinite' }} />
                    <p>Cargando siguiente par...</p>
                    <style>{`@keyframes spin { 100% { transform: rotate(360deg); } }`}</style>
                </div>
            )}

            {/* Estado: set completo */}
            {!loadingPair && empty && (
                <div style={styles.emptyState}>
                    <CheckCircle2 size={52} color="#10b981" style={{ marginBottom: '1rem' }} />
                    <h2 style={{ color: '#fff', marginBottom: '0.5rem' }}>Set de evaluacion completo</h2>
                    <p style={{ color: '#64748b', maxWidth: 400, textAlign: 'center' }}>
                        No hay pares pendientes de anotacion. El set de evaluacion del Sprint 0 esta completo.
                    </p>
                    <button
                        onClick={() => loadNextPair(undefined)}
                        style={{ ...styles.btnSecondary, marginTop: '1.5rem' }}
                    >
                        <RefreshCw size={16} />
                        Revisar de nuevo
                    </button>
                </div>
            )}

            {/* Par de productos */}
            {!loadingPair && !empty && pair && (
                <div style={styles.auditArea}>
                    {/* ID del par */}
                    <div style={{ textAlign: 'center', marginBottom: '0.25rem' }}>
                        <span style={styles.pairIdBadge}>
                            Par #{pair.pair_id}
                        </span>
                    </div>

                    {/* Tarjetas side by side */}
                    <div style={styles.cardsRow}>
                        <ProductCard product={pair.product} side="A" />

                        <div style={styles.vsColumn}>
                            <div style={styles.vsBadge}>VS</div>
                            <PairContext
                                difficulty_tier={pair.difficulty_tier}
                                candidate_source={pair.candidate_source}
                            />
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
                            label="AMBIGUO"
                            sublabel="No estoy seguro"
                            color="#f59e0b"
                            hoverColor="rgba(245,158,11,0.15)"
                            borderColor="rgba(245,158,11,0.4)"
                            disabled={submitting}
                            onClick={() => handleDecision('AMBIGUOUS')}
                        />
                    </div>

                    {submitting && (
                        <div style={{ textAlign: 'center', color: '#94a3b8', fontSize: '0.85rem', marginTop: '0.5rem' }}>
                            Guardando etiqueta...
                        </div>
                    )}
                </div>
            )}
        </div>
    );
};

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
        marginBottom: '1rem',
        flexWrap: 'wrap',
        gap: '1rem',
    },
    pageTitle: {
        fontSize: '1.5rem',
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
    progressContainer: {
        background: 'rgba(255,255,255,0.03)',
        border: '1px solid rgba(255,255,255,0.07)',
        borderRadius: 10,
        padding: '0.85rem 1rem',
        marginBottom: '1rem',
    },
    progressTrack: {
        height: 8,
        background: 'rgba(255,255,255,0.08)',
        borderRadius: 4,
        overflow: 'hidden',
    },
    progressFill: {
        height: '100%',
        background: 'linear-gradient(90deg, #f59e0b, #10b981)',
        borderRadius: 4,
        transition: 'width 0.4s ease',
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
    pairIdBadge: {
        background: 'rgba(245,158,11,0.1)',
        border: '1px solid rgba(245,158,11,0.25)',
        borderRadius: 20,
        padding: '0.25rem 0.75rem',
        fontSize: '0.72rem',
        color: '#fcd34d',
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
    weightRow: {
        display: 'flex',
        alignItems: 'center',
        gap: '0.3rem',
        marginTop: '0.4rem',
    },
    weightText: {
        fontSize: '0.78rem',
        color: '#94a3b8',
        fontWeight: 500,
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
        background: 'rgba(245,158,11,0.15)',
        border: '2px solid rgba(245,158,11,0.4)',
        borderRadius: '50%',
        width: 48,
        height: 48,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontWeight: 800,
        fontSize: '0.9rem',
        color: '#fcd34d',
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
    btnSecondary: {
        display: 'flex',
        alignItems: 'center',
        gap: '0.5rem',
        padding: '0.6rem 1.2rem',
        background: 'rgba(245,158,11,0.1)',
        border: '1px solid rgba(245,158,11,0.35)',
        borderRadius: 8,
        color: '#fcd34d',
        cursor: 'pointer',
        fontFamily: 'inherit',
        fontSize: '0.9rem',
        fontWeight: 600,
    },
};

export default EvalAnnotation;
