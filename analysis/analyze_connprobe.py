#!/usr/bin/env python3
"""Summary of a connection-open probe (data/v0.3/<scenario>/connprobe.csv): TCP connect + TLS handshake only, no signing.
Usage: python3 analysis/analyze_connprobe.py data/v0.3/hotspot-5g-session2   (writes <dir>/connprobe-analysis.md)
route b = via Cloudflare (proxied), route c = straight to the home IP; gap = pause between attempts (s)."""
import csv, statistics as st, sys, collections
D = sys.argv[1].rstrip('/')
def q(v, p):
    v = sorted(v); k = (len(v) - 1) * p; f = int(k); c = min(f + 1, len(v) - 1); return v[f] + (v[c] - v[f]) * (k - f)
cell = collections.defaultdict(list)
for r in csv.DictReader(open(f'{D}/connprobe.csv')): cell[(r['route'], float(r['gap_s']))].append(r)
out = ['# Connection-open probe (TCP connect + TLS handshake, no signing)\n',
       '| Route | gap (s) | attempts | TCP failures | TLS failures | TCP median ms | TCP p95 ms | TLS median ms | TLS p95 ms |', '|---|---|---|---|---|---|---|---|---|']
for (route, gap) in sorted(cell):
    rs = cell[(route, gap)]
    tcp = [float(r['tcp_ms']) for r in rs if not r['tcp_err'] and r['tcp_ms']]; tls = [float(r['tls_ms']) for r in rs if not r['tls_err'] and r['tls_ms']]
    f1 = sum(bool(r['tcp_err']) for r in rs); f2 = sum(bool(r['tls_err']) and not r['tcp_err'] for r in rs)
    out.append(f'| {route} | {gap:g} | {len(rs)} | {f1} | {f2} | {st.median(tcp):.1f} | {q(tcp,.95):.1f} | {st.median(tls):.1f} | {q(tls,.95):.1f} |')
open(f'{D}/connprobe-analysis.md', 'w').write('\n'.join(out) + '\n'); print('\n'.join(out))
