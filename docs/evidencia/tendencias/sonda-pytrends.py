"""Sonda mínima de pytrends (1–3 peticiones)."""
import time, traceback
from pytrends.request import TrendReq

t0 = time.time()
try:
    pt = TrendReq(hl="es-CO", tz=300, timeout=(10, 25))
    print("init ok", round(time.time() - t0, 1), "s; cookies:", list(pt.cookies.keys()) if hasattr(pt.cookies, "keys") else pt.cookies)
    pt.build_payload(["cepillo alisador"], geo="CO", timeframe="today 12-m")
    print("payload ok; widgets:", [w.get("id") for w in pt.interest_over_time_widget and [pt.interest_over_time_widget] or []])
    df = pt.interest_over_time()
    print("iot rows:", len(df), df.tail(3).to_string() if len(df) else "")
except Exception as e:
    print("ERR", type(e).__name__, str(e)[:300])
    resp = getattr(e, "response", None)
    if resp is not None:
        print("status", resp.status_code, resp.headers.get("Retry-After"))
print("total", round(time.time() - t0, 1), "s")
