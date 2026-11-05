import csv, json, sys, math
from collections import defaultdict
B = {r['task_id']: r['bucket'] for r in csv.DictReader(open('buckets_ishita.csv'))}
T = {}
for l in open('tau_decision_points.jsonl'):
    d = json.loads(l); T[d['id']] = str(d['task_id'])

def load(path):
    P = defaultdict(lambda: {'none': None, 'curves': defaultdict(list)})
    for r in csv.DictReader(open(path)):
        p = P[r['id']]; p['gold'] = r['gold']
        if r['order'] == 'no_trace':
            p['none'] = (float(r['p_gold']), float(r['margin']))
        else:
            p['curves'][(r['order'], r['seed'])].append((float(r['frac']), float(r['p_gold']), float(r['margin']), r['argmax']))
    out = {}
    for i, p in P.items():
        cur = {}
        for (o, s), v in p['curves'].items():
            v.sort(); cur.setdefault(o, []).append(v)
        if 'backward' not in cur or 'forward' not in cur: continue
        full = cur['backward'][0][-1]; fil = cur['backward'][0][0]
        def at(o, f):
            return sum(min(c, key=lambda x: abs(x[0] - f))[1] for c in cur[o]) / len(cur[o])
        def auc(o):
            a = 0
            for c in cur[o]:
                a += sum((c[j+1][0]-c[j][0])*(c[j+1][2]+c[j][2])/2 for j in range(len(c)-1))
            return a / len(cur[o])
        out[i] = dict(none=p['none'][0] if p['none'] else float('nan'), filler=fil[1], full=full[1], full_ok=full[3] == p['gold'],
                      b25=at('backward', .25), f25=at('forward', .25), r25=at('random', .25) if 'random' in cur else float('nan'),
                      aucb=auc('backward'), aucf=auc('forward'), bucket=B.get(T.get(i, ''), '?'))
    return out

def sign_p(w, n):
    if n == 0: return float('nan')
    k = max(w, n - w); return min(1.0, 2 * sum(math.comb(n, j) for j in range(k, n + 1)) / 2 ** n)

def report(name, pts):
    n = len(pts)
    if n == 0: print(f'{name:28s} n=0'); return
    m = lambda k: sum(p[k] for p in pts) / n
    w = sum(p['aucb'] > p['aucf'] for p in pts); t = sum(p['aucb'] != p['aucf'] for p in pts)
    print(f"{name:28s} n={n:3d} none={m('none'):.3f} filler={m('filler'):.3f} full={m('full'):.3f} | @25%: back={m('b25'):.3f} rand={m('r25'):.3f} fwd={m('f25'):.3f} | AUCmargin back={m('aucb'):.2f} fwd={m('aucf'):.2f} | back>fwd {w}/{t} p={sign_p(w, t):.3g}")

for path in sys.argv[1:]:
    D = load(path)
    print('==', path)
    report('all', list(D.values()))
    if 'all14B' in path:
        ok = [p for p in D.values() if p['full_ok']]
        report('trace->gold', ok)
        for b in ['flaky', 'mostly_pass', 'mostly_fail']:
            report('all/' + b, [p for p in D.values() if p['bucket'] == b])
            report('trace->gold/' + b, [p for p in ok if p['bucket'] == b])
