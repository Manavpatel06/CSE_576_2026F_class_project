"""RQ1 report statistics (Table 1): conditions, agreement over distinct trace pairs,
flip rate, with 95% point-level bootstrap intervals (5,000 resamples).
Usage: python rq1_report_stats.py .   (directory holding traces.jsonl and scores.jsonl)"""
import json, math, random, sys, csv, itertools
from collections import defaultdict
D = sys.argv[1]
tr = {(t['id'], t['draw']): t for t in map(json.loads, open(f'{D}/traces.jsonl'))}
sc = [json.loads(l) for l in open(f'{D}/scores.jsonl')]
P = lambda lp: {k: math.exp(v) for k, v in lp.items()}

def build(drop):
    pts = defaultdict(lambda: {'draws': []})
    for s in sc:
        if s['kind'] == 'draw':
            if drop and tr[(s['id'], s['draw'])]['truncated']: continue
            pts[s['id']]['draws'].append(s)
    for s in sc:
        if s['kind'] in ('ctx', 'stored_R') and s['id'] in pts: pts[s['id']][s['kind']] = s
    return dict(pts)

def stats(pt):
    d = pt['draws']; n = len(d); ps = [P(x['logp']) for x in d]
    same = sum(sum(v*v for v in p.values()) for p in ps) / n                 # two calls after the SAME trace
    pairs = [(i, j) for i in range(n) for j in range(n) if i != j]
    indep = sum(sum(ps[i][a]*ps[j][a] for a in ps[i]) for i, j in pairs) / len(pairs)  # after two independent traces
    tops = [x['top_tool'] for x in d]
    flip = sum(tops[i] != tops[j] for i, j in pairs) / len(pairs)
    return dict(n=n, same=same, indep=indep, gap=same-indep, flip=flip,
                gold_draws=sum(x['top_is_gt'] for x in d), split=len(set(tops)) > 1,
                ctx_p=pt['ctx']['p_gt'], ctx_top1=pt['ctx']['top_is_gt'],
                st_p=pt['stored_R']['p_gt'], st_top1=pt['stored_R']['top_is_gt'],
                dr_p=sum(x['p_gt'] for x in d), dr_top1=sum(x['top_is_gt'] for x in d))

def boot(rows, f, B=5000, seed=0):
    rng = random.Random(seed); est = f(rows); vals = []
    for _ in range(B):
        vals.append(f([rows[rng.randrange(len(rows))] for _ in rows]))
    vals.sort(); return est, vals[int(.025*B)], vals[int(.975*B)-1]

for drop in (False, True):
    pts = build(drop); S = [stats(p) for p in pts.values()]
    print('=== drop truncated' if drop else '=== all traces', len(S), 'points', sum(s['n'] for s in S), 'traces')
    m = lambda k: (lambda R: sum(r[k] for r in R) / len(R))
    tw = lambda k: (lambda R: sum(r[k] for r in R) / sum(r['n'] for r in R))
    for name, f in [('ctx P', m('ctx_p')), ('ctx top1', m('ctx_top1')), ('stored P', m('st_p')), ('stored top1', m('st_top1')),
                    ('sampled P (trace-wtd)', tw('dr_p')), ('sampled top1 (trace-wtd)', tw('dr_top1')),
                    ('agree same', m('same')), ('agree indep', m('indep')), ('gap', m('gap')), ('flip(top tool)', m('flip')),
                    ('delta sampled-ctx (point mean)', lambda R: sum(r['dr_p']/r['n'] - r['ctx_p'] for r in R)/len(R)),
                    ('delta stored-ctx', lambda R: sum(r['st_p'] - r['ctx_p'] for r in R)/len(R))]:
        e, lo, hi = boot(S, f); print(f'  {name:32s} {e:.6f} [{lo:.6f}, {hi:.6f}]')
    allg = sum(s['gold_draws'] == s['n'] for s in S); none = sum(s['gold_draws'] == 0 for s in S)
    print('  all draws gold', allg, 'some', len(S)-allg-none, 'none', none, 'split(2+ tools)', sum(s['split'] for s in S))
    print('  draws per point', sorted(s['n'] for s in S))

print('=== check: report definition of "independent traces" = sum_a mean_p(a)^2 (self-pairs included)')
for drop in (False, True):
    pts = build(drop); vals = []
    for p in pts.values():
        ps = [P(x['logp']) for x in p['draws']]; n = len(ps)
        vals.append(sum((sum(q[a] for q in ps)/n)**2 for a in ps[0]))
    print('  drop' if drop else '  all ', round(sum(vals)/len(vals), 4))
