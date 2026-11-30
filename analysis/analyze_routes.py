#!/usr/bin/env python3
"""Tables for a v0.2 'routes' scenario (data/v0.2/<scenario>), from the published CSVs only.
Usage: python3 analysis/analyze_routes.py data/v0.2/home-nginx-routes
Writes <dir>/analysis.md. Route names and order come from metadata.json ("routes")."""
import csv, glob, json, os, re, statistics as st, sys, collections
D = sys.argv[1].rstrip('/'); META = json.load(open(f'{D}/metadata.json')); ORDER = META['routes']
def q(v, p):
    v = sorted(v); k = (len(v) - 1) * p; f = int(k); c = min(f + 1, len(v) - 1); return v[f] + (v[c] - v[f]) * (k - f)
rows = collections.defaultdict(list); byrun = collections.defaultdict(lambda: collections.defaultdict(list)); bad = 0; colos = collections.Counter()
for f in glob.glob(f'{D}/chunks/r*-p44-*.csv'):
    run, sc = re.match(r'r(\d+)-p\d+-(.+)-c\d+\.csv', os.path.basename(f)).groups()
    for r in csv.DictReader(open(f)):
        bad += r['ok'] != 'true'; rows[sc].append(r); byrun[sc][run].append(float(r['total_us']) / 1000); colos[(sc, r['cf_colo'])] += 1
out = []; add = out.append
add(f"# {META['scenario']} ({META['version']})\n")
add(f"Network: {META['network_type']}.  \nClient: {META['client']}.  \nRoutes: {META['route_note']}\n")
add(f"Signatures: {sum(len(v) for v in rows.values())}, failed verification: {bad}.\n")
add('## Latency per route (ms, total time of one signature, ML-DSA-44 2-of-2)\n')
add('| Route | n | median | mean | p95 | p99 | max | mean attempts |\n|---|---|---|---|---|---|---|---|')
for sc in ORDER:
    t = [float(r['total_us']) / 1000 for r in rows[sc]]; a = [int(r['attempts']) for r in rows[sc]]
    add(f'| {sc} | {len(t)} | {st.median(t):.1f} | {st.mean(t):.1f} | {q(t,.95):.1f} | {q(t,.99):.1f} | {max(t):.0f} | {st.mean(a):.2f} |')
add('\n## Where the time goes (medians, ms)\n')
add('| Route | Mac compute | co-signer compute | network wait (3 rounds) | connect (median) | network share of total |\n|---|---|---|---|---|---|')
for sc in ORDER:
    g = lambda k: st.median(float(r[k]) for r in rows[sc]) / 1000
    net = st.median((float(r['net_r1_us']) + float(r['net_r2_us']) + float(r['net_r3_us'])) / 1000 for r in rows[sc])
    mac, srv, tot = g('mac_compute_us'), g('server_compute_us'), g('total_us')
    add(f'| {sc} | {mac:.2f} | {srv:.2f} | {net:.1f} | {g("connect_us"):.1f} | {100*(tot-mac-srv)/tot:.0f}% |')
add('\n## Variation between the 3 runs (median ms)\n\n| Route | run 1 | run 2 | run 3 |\n|---|---|---|---|')
for sc in ORDER: add(f'| {sc} | ' + ' | '.join(f'{st.median(byrun[sc][r]):.1f}' for r in ('1', '2', '3')) + ' |')
add('\n## Cloudflare edge (colo) per route\n')
for sc in ORDER: add(f'- {sc}: ' + ', '.join(f'{k[1] or "none (not through Cloudflare)"}={v}' for k, v in colos.items() if k[0] == sc))
# attempts / failures
tries = collections.Counter(); fails = collections.Counter(); inv = 0
for r in csv.DictReader(open(f'{D}/meta.csv')):
    tries[r['scenario']] += 1; fails[r['scenario']] += (r['rc'] != '0' or r['invalid'] != '0'); inv += r['invalid'] not in ('0', '-1')
causes = collections.defaultdict(collections.Counter)
for r in csv.DictReader(open(f'{D}/failures.csv')): causes[r['scenario']][r['cause']] += 1
add('\n## Chunk attempts and connection failures (a chunk = 25 signatures; a failed attempt is repeated)\n')
add('| Route | chunk attempts | failed attempts | failed share | causes |\n|---|---|---|---|---|')
for sc in ORDER: add(f'| {sc} | {tries[sc]} | {fails[sc]} | {100*fails[sc]/tries[sc]:.0f}% | ' + (', '.join(f'{k} {v}' for k, v in causes[sc].items()) or '-') + ' |')
add(f'\nInvalid signatures in the chunks that completed: {inv}. A failed attempt means the connection to the co-signer could not be completed; it is not a signature error.')
# echo
E = collections.defaultdict(list); empty = 0
for f in glob.glob(f'{D}/probes/probe-*-*.csv'):
    sc = re.match(r'probe-\d+-(.+)\.csv', os.path.basename(f)).group(1)
    for r in csv.DictReader(open(f)): E[(sc, int(r['size']))].append(float(r['rtt_us']) / 1000)
add('\n## Echo probes taken between chunks (RTT ms)\n\n| Route | size | n | median | p95 |\n|---|---|---|---|---|')
for sc in [s for s in ORDER if s.endswith('open') or s == 'lan']:
    for sz in (32, 4608, 5888):
        v = E[(sc, sz)]
        if v: add(f'| {sc} | {sz} B | {len(v)} | {st.median(v):.1f} | {q(v,.95):.1f} |')
add('\n## Echo series at start / ~75% / end (median RTT ms, 30 samples; 32 B / 6 KB / 16 KB)\n\n| Route | moment | 32 B | 6144 B | 16384 B |\n|---|---|---|---|---|')
for sc in [s for s in ORDER if s.endswith('open') or s == 'lan']:
    for mom in ('start', 'at75pct', 'end'):
        fs = glob.glob(f'{D}/echo-series/echo-{mom}-*-{sc}.csv')
        if not fs: continue
        d = collections.defaultdict(list)
        for r in csv.DictReader(open(fs[0])): d[int(r['size'])].append(float(r['rtt_us']) / 1000)
        add(f'| {sc} | {mom} | ' + ' | '.join(f'{st.median(d[s]):.1f}' for s in (32, 6144, 16384)) + ' |')
add('\n## networkQuality (Apple), capacity Mbit/s\n\n| Moment | uplink | downlink |\n|---|---|---|')
for r in csv.DictReader(open(f'{D}/network_quality.csv')): add(f"| {r['moment']} | {float(r['uplink_mbps']):.1f} | {float(r['downlink_mbps']):.1f} |")
add('\n## Wi-Fi link of the client\n\n| Moment | PHY | channel | signal/noise (dBm) | tx rate (Mbit/s) |\n|---|---|---|---|---|')
for r in csv.DictReader(open(f'{D}/wifi.csv')): add(f"| {r['moment']} | {r['phy_mode']} | {r['channel']} | {r['signal_dbm']} / {r['noise_dbm']} | {r['tx_rate_mbps']} |")
if os.path.exists(f'{D}/cpu_summary.csv'):
    add('\n## CPU during the campaign\n')
    for r in csv.DictReader(open(f'{D}/cpu_summary.csv')): add(f"- {r['machine']}: mean {r['mean_pct']}%, p95 {r['p95_pct']}%, max {r['max_pct']}% (n={r['samples_5s']})")
add(f"\nCaveats: {META['caveats']}.")
open(f'{D}/analysis.md', 'w').write('\n'.join(out) + '\n'); print(f'wrote {D}/analysis.md')
