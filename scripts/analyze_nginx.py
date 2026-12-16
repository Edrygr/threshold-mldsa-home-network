#!/usr/bin/env python3
"""Analysis of the nginx-routes campaign (raw-net/nginx-routes). Writes raw-net/nginx-routes/analysis.md.
Routes: lan (reference, direct to the VM), b-open/b-new (Cloudflare proxied -> home nginx -> VM),
c-open/c-new (DNS only -> home nginx -> VM; from inside the house this is NAT hairpin, not the ISP uplink)."""
import csv, glob, os, re, statistics as st, collections
D = 'raw-net/nginx-routes'; OUT = f'{D}/analysis.md'
ORDER = ['lan', 'b-open', 'b-new', 'c-open', 'c-new']
def q(v, p):
    v = sorted(v); k = (len(v) - 1) * p; f = int(k); c = min(f + 1, len(v) - 1); return v[f] + (v[c] - v[f]) * (k - f)
rows = collections.defaultdict(list); byrun = collections.defaultdict(lambda: collections.defaultdict(list)); bad = 0; colos = collections.Counter()
for f in glob.glob(f'{D}/camp/chunks/r*-p44-*.csv'):
    m = re.match(r'r(\d+)-p(\d+)-(.+)-c(\d+)\.csv', os.path.basename(f)); run, p, sc, _ = m.groups()
    for r in csv.DictReader(open(f)):
        if r['ok'] != 'true': bad += 1
        rows[sc].append(r); byrun[sc][run].append(float(r['total_us']) / 1000); colos[(sc, (r['cf_ray'].split('-')[-1] if '-' in r['cf_ray'] else ''))] += 1
out = []
def add(s=''): out.append(s)
n = sum(len(v) for v in rows.values())
add('# Nginx routes, home Wi-Fi (ML-DSA-44, 2-of-2)\n')
add(f'Signatures: {n}, failed verification: {bad}.\n')
add('## Latency per route (ms, total time of one signature)\n')
add('| Route | n | median | mean | p95 | p99 | max | mean attempts |\n|---|---|---|---|---|---|---|---|')
for sc in ORDER:
    t = [float(r['total_us']) / 1000 for r in rows[sc]]; a = [int(r['attempts']) for r in rows[sc]]
    add(f'| {sc} | {len(t)} | {st.median(t):.1f} | {st.mean(t):.1f} | {q(t,.95):.1f} | {q(t,.99):.1f} | {max(t):.0f} | {st.mean(a):.2f} |')
add('\n## Where the time goes (medians, ms)\n')
add('| Route | Mac compute | co-signer compute | network wait (3 rounds) | connect (median) | network share of total |\n|---|---|---|---|---|---|')
for sc in ORDER:
    g = lambda k: st.median(float(r[k]) for r in rows[sc]) / 1000
    mac, srv = g('mac_compute_us'), g('server_compute_us'); net = st.median((float(r['net_r1_us']) + float(r['net_r2_us']) + float(r['net_r3_us'])) / 1000 for r in rows[sc])
    tot = g('total_us'); add(f'| {sc} | {mac:.2f} | {srv:.2f} | {net:.1f} | {g("connect_us"):.1f} | {100*(tot-mac-srv)/tot:.0f}% |')
add('\n## Variation between the 3 runs (median ms)\n\n| Route | run 1 | run 2 | run 3 |\n|---|---|---|---|')
for sc in ORDER: add(f'| {sc} | ' + ' | '.join(f'{st.median(byrun[sc][r]):.1f}' for r in ('1', '2', '3')) + ' |')
add('\n## Cloudflare edge (cf-ray colo) per route\n')
for sc in ORDER: add(f'- {sc}: ' + ', '.join(f'{k[1] or "none (no Cloudflare)"}={v}' for k, v in colos.items() if k[0] == sc))
b = {sc: sum(int(r['bytes_tx']) for r in rows[sc]) / len(rows[sc]) / 1024 for sc in ORDER}
add(f'\nBytes per signature (mean tx, KiB, includes retries): ' + ', '.join(f'{sc} {v:.1f}' for sc, v in b.items()))
# echo: probes inside the campaign + start/end records
E = collections.defaultdict(list)
for f in glob.glob(f'{D}/camp/probes/probe-*-*.csv'):
    sc = re.match(r'probe-\d+-(.+)\.csv', os.path.basename(f)).group(1)
    for r in csv.DictReader(open(f)): E[(sc, int(r['size']))].append(float(r['rtt_us']) / 1000)
add('\n## Echo probes taken between chunks during the campaign (RTT ms, 15 samples x 25 probes)\n')
add('| Route | size | n | median | p95 |\n|---|---|---|---|---|')
for sc in ('lan', 'b-open', 'c-open'):
    for sz in (32, 4608, 5888):
        v = E[(sc, sz)]; add(f'| {sc} | {sz} B | {len(v)} | {st.median(v):.1f} | {q(v,.95):.1f} |')
add('\n## Echo series at start and end (RTT median ms, 30 samples; 32 B / 6 KB / 16 KB)\n')
add('| Route | moment | 32 B | 6144 B | 16384 B |\n|---|---|---|---|---|')
for sc in ('lan', 'b-open', 'c-open'):
    for mom in ('start', 'end'):
        fs = glob.glob(f'{D}/records/echo-series/echo-{mom}-*-{sc}.csv')
        if not fs: continue
        d = collections.defaultdict(list)
        for r in csv.DictReader(open(fs[0])): d[int(r['size'])].append(float(r['rtt_us']) / 1000)
        add(f'| {sc} | {mom} | ' + ' | '.join(f'{st.median(d[s]):.1f}' for s in (32, 6144, 16384)) + ' |')
add('\n(The start series may be disturbed by an overlapping premature record, see NOTES.md; the end series and the in-campaign probes are the reference.)')
add('\n## networkQuality (Apple), capacity Mbit/s\n\n| Moment | uplink | downlink |\n|---|---|---|')
for f in sorted(glob.glob(f'{D}/records/network-quality/nq-*.txt')):
    t = open(f).read(); u = re.search(r'Uplink capacity:\s*([\d.]+)', t); d = re.search(r'Downlink capacity:\s*([\d.]+)', t)
    add(f'| {os.path.basename(f).split("-")[1]} | {u.group(1) if u else "?"} | {d.group(1) if d else "?"} |')
open(OUT, 'w').write('\n'.join(out) + '\n'); print('\n'.join(out))
