"""Sonda cruda de los endpoints de Google Trends (≈ 6 peticiones), para ver el formato."""
import json, time
import requests

B = "https://trends.google.com/trends"
HL, TZ = "es-CO", 300
s = requests.Session()
s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36"
r = s.get(f"{B}/explore/?geo=CO", timeout=20)
print("cookie", r.status_code, list(s.cookies.keys()))


def explore(kws, time_):
    req = {"comparisonItem": [{"keyword": k, "geo": "CO", "time": time_} for k in kws], "category": 0, "property": ""}
    r = s.post(f"{B}/api/explore", params={"hl": HL, "tz": TZ, "req": json.dumps(req)}, timeout=25)
    print("explore", r.status_code, len(r.text))
    return json.loads(r.text[4:])["widgets"]


def widget(path, w):
    r = s.get(f"{B}/api/widgetdata/{path}", params={"hl": HL, "tz": TZ, "req": json.dumps(w["request"]), "token": w["token"]}, timeout=25)
    print(path, r.status_code, len(r.text))
    return json.loads(r.text[5:])


ws = explore(["cepillo alisador", "licuadora"], "today 12-m")
print([(w["id"], w.get("title")) for w in ws])
ts = widget("multiline", next(w for w in ws if w["id"] == "TIMESERIES"))
tl = ts["default"]["timelineData"]
print(len(tl), json.dumps(tl[0], ensure_ascii=False), json.dumps(tl[-1], ensure_ascii=False))
print("averages", ts["default"].get("averages"))
time.sleep(3)
rq = [w for w in ws if w["id"].startswith("RELATED_QUERIES")]
d = widget("relatedsearches", rq[0])
rl = d["default"]["rankedList"]
print("ranked lists", len(rl))
for i, lst in enumerate(rl):
    print(i, [(k["query"], k["value"], k.get("formattedValue")) for k in lst["rankedKeyword"][:8]])
time.sleep(3)
ws5 = explore(["cepillo alisador"], "today 5-y")
ts5 = widget("multiline", next(w for w in ws5 if w["id"] == "TIMESERIES"))
tl5 = ts5["default"]["timelineData"]
print("5y points", len(tl5), tl5[0]["formattedTime"], tl5[-1]["formattedTime"], tl5[-1].get("isPartial"))
