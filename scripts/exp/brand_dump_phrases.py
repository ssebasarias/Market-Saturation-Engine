"""Nombres que más niveles subirían en un volcado de score_brand_competition --dump (agente-marca). Uso: py scripts/exp/brand_dump_phrases.py <no usado> <dump.json> [N]. Solo lectura."""
import json, collections, sys, psycopg
SP = sys.argv[1]; dumpf = sys.argv[2]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 150
dump = json.load(open(dumpf, encoding='utf-8'))
env = {}
for line in open('.env', encoding='utf-8'):
    line = line.strip()
    if line and not line.startswith('#') and '=' in line:
        k, v = line.split('=', 1); env[k.strip()] = v.strip().strip('"').strip("'")
conn = psycopg.connect(host=env.get('POSTGRES_HOST', 'localhost'), port=env.get('POSTGRES_PORT', '5434'), dbname=env.get('POSTGRES_DB'), user=env.get('POSTGRES_USER'), password=env.get('POSTGRES_PASSWORD'), options='-c default_transaction_read_only=on')
cur = conn.cursor(); cur.execute("SELECT w.cluster_id, w.sat_view_m, w.n_suppliers, c.canonical_title FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id=w.cluster_id WHERE w.build_version='cv2.8' AND w.gate_passed")
info = {str(r[0]): r[1:] for r in cur.fetchall()}
lv = lambda vm: 'muy_baja' if vm == 1 else 'baja' if vm == 2 else 'media' if vm in (3, 4) else 'alta'
cnt = collections.Counter(); ex = {}
for c, row in dump.items():
    ph, n = row[0], row[1]
    if not ph or n is None or n < 3: continue
    vm, k, t = info[c]
    L = lv(vm)
    if L in ('muy_baja', 'baja') or (L == 'media' and n >= 5):
        cnt[ph] += 1; ex.setdefault(ph, []).append((n, t))
print(len(cnt), sum(cnt.values()))
for ph, k in cnt.most_common(N):
    print(f'{k:>4} {ph:<22} ', ' | '.join(f'{n}:{t[:36]}' for n, t in ex[ph][:3]))
