import json, sys
FULL = ("high", "saturated")
def lvl(n):
    return "low" if n <= 3 else "mid" if n <= 6 else "high" if n <= 12 else "saturated"
for f in sys.argv[1:]:
    d = json.load(open(f, encoding="utf-8"))
    rows = []
    for x in d["cases"]:
        bd = x["v2_breakdown"] or {}
        own = bd.get("own_suppliers", 0)
        m = bd.get("same_suppliers", 0) - own
        pa = bd.get("accepted", 0) - m
        rows.append((x["label"], x["src"], x["nota"][:26], own, m, pa))
    print("==", f.split("/")[-1], d["summary"].get("cfg_overrides"))
    for w in (1.0, 0.5, 0.0):
        h675 = [r for r in rows if r[1].startswith("H-675")]
        def sc(rs):
            pos = [r for r in rs if r[0] == "lleno"]; neg = [r for r in rs if r[0] == "poco"]
            tp = sum(1 for r in pos if lvl(r[3] + r[4] + w * r[5]) in FULL)
            tn = sum(1 for r in neg if lvl(r[3] + r[4] + w * r[5]) not in FULL)
            lost = [r[2] for r in neg if lvl(r[3] + r[4] + w * r[5]) in FULL]
            return f"{tp}/{len(pos)} llenos, {tn}/{len(neg)} fuertes (pierde {lost})"
        print(f"  peso parecido {w}: todo {sc(rows)} | H-675 {sc(h675)}")
    if "-v" in sys.argv[0:1] or True:
        for r in rows:
            print(f"   {r[0]:9} {r[2]:26} own {r[3]} mismo {r[4]:2} parecido {r[5]:2}")
