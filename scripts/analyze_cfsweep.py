#!/usr/bin/env python3
"""Tables for raw-net/cfsweep/<tag>: size x route (cf / direct) x mode (burst / spaced): median and p95 echo RTT (ms),
server processing time (us, from the /echot reply), RTT floor (TCP connect) and Cloudflare colos seen.
Usage: python3 analyze_cfsweep.py <tag> [<tag> ...]   -> raw-net/cfsweep/<tag>/analysis.md"""
import csv, glob, os, statistics as st, sys, collections
def q(v, p):
    v = sorted(v); k = (len(v) - 1) * p; f = int(k); c = min(f + 1, len(v) - 1); return v[f] + (v[c] - v[f]) * (k - f)
for tag in sys.argv[1:]:
    D = f'raw-net/cfsweep/{tag}'; rtt = collections.defaultdict(list); proc = collections.defaultdict(list); colos = collections.Counter(); bad = 0
    for b in csv.DictReader(open(f'{D}/blocks.csv')):
        if b['rc'] != '0': bad += 1; continue
        if b['route'] == 'cf': colos[b['colo_trace'] or '?'] += 1
        f = f"{D}/echo/{b['file']}"
        if not os.path.exists(f): continue
        for r in csv.DictReader(open(f)):
            k = (int(b['size']), b['route'], b['mode']); rtt[k].append(float(r['rtt_us']) / 1000)
            if r.get('srv_proc_ns'): proc[k].append(float(r['srv_proc_ns']) / 1000)
    out = [f'# Echo size sweep ({tag})\n', f'Blocks that failed: {bad}. Cloudflare colo from /cdn-cgi/trace per cf block: {dict(colos)}.\n',
           '| size | route | mode | n | median ms | p95 ms | max ms | server proc median us |', '|---|---|---|---|---|---|---|---|']
    for k in sorted(rtt):
        v = rtt[k]; p = proc.get(k)
        out.append(f'| {k[0]} B | {k[1]} | {k[2]} | {len(v)} | {st.median(v):.1f} | {q(v,.95):.1f} | {max(v):.0f} | {st.median(p):.1f} |' if p else f'| {k[0]} B | {k[1]} | {k[2]} | {len(v)} | {st.median(v):.1f} | {q(v,.95):.1f} | {max(v):.0f} | - |')
    out.append('\n## Step 6 -> 16 KB and spaced - burst (median ms)\n\n| route | mode | 6 KB | 16 KB | 16 KB - 6 KB |\n|---|---|---|---|---|')
    for r in ('cf', 'direct'):
        for m in ('burst', 'spaced'):
            a = rtt.get((6144, r, m)); b = rtt.get((16384, r, m))
            if a and b: out.append(f'| {r} | {m} | {st.median(a):.1f} | {st.median(b):.1f} | {st.median(b)-st.median(a):+.1f} |')
    out.append('\n| size | route | spaced - burst (median ms) |\n|---|---|---|')
    for s in (32, 1024, 6144, 16384):
        for r in ('cf', 'direct'):
            a = rtt.get((s, r, 'burst')); b = rtt.get((s, r, 'spaced'))
            if a and b: out.append(f'| {s} B | {r} | {st.median(b)-st.median(a):+.1f} |')
    fl = f'{D}/rtt-floor.csv'
    if os.path.exists(fl):
        t = collections.defaultdict(list)
        for r in csv.DictReader(open(fl)):
            if r['ms']: t[(r['route'], r['kind'])].append(float(r['ms']))
        out.append('\n## RTT floor (ms): TCP connect to :443 / ICMP ping\n\n| route | kind | n | median | p95 |\n|---|---|---|---|---|')
        for k, v in sorted(t.items()): out.append(f'| {k[0]} | {k[1]} | {len(v)} | {st.median(v):.1f} | {q(v,.95):.1f} |')
    open(f'{D}/analysis.md', 'w').write('\n'.join(out) + '\n'); print('\n'.join(out))
