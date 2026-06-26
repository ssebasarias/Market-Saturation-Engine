# Frontend — review & monitoring UIs

React + Vite components used to **operate** the saturation engine: browse ranked
opportunities, audit clusters, and build the evaluation set. They are included
as a portfolio showcase of the UI/UX work that supported the pipeline's training
and monitoring loop.

| File | UI |
|---|---|
| `pages/GoldMine.jsx` | The **Gold Mine**: ranked product opportunities with `winner_score` / `market_opportunity_score` breakdowns, filters, and visual search. |
| `pages/ClusterAudit.jsx` | **Tinder-style** cluster review — confirm/split near-duplicate clusters one swipe at a time. |
| `pages/ClusterLab.jsx` | A workbench for inspecting cluster composition and centroids. |
| `pages/EvalAnnotation.jsx` | The **eval-set annotation** tool: label MATCH / NO_MATCH / AMBIGUOUS pairs that feed the Decider's honest evaluation. |
| `components/system-status/WinnerPipelineCard.jsx` | Pipeline status card (stage health, queue lag, window state). |
| `services/clusterService.js` | API client for the cluster endpoints. |

> **Note:** these are extracted from a larger React app and depend on its shared
> shell (auth-aware API client, routing, layout). They are presented here for
> reading, not as a standalone runnable frontend.
