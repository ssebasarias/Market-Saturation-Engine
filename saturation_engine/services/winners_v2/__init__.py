"""Winners v2 (plan-v2 phase 4): supplier saturation with explicit uncertainty.

* ``stats``    – pure statistics (prior, posterior P(S <= 2), bounds, FDR, score).
* ``config``   – every tunable parameter in one dict (decisions D-070…D-079).
* ``evidence`` – pure band rules and per-cluster aggregation of candidate pairs.
* ``pair_scores`` – attaches the calibrated ``p_same`` of ``pair_scores`` to the loaded pairs (D-148).
* ``scoring``  – loads a cluster build from the database, scores it, persists WinnerV2.

See ``docs/winners-v2.md``.
"""
