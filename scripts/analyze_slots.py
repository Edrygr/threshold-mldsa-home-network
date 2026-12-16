#!/usr/bin/env python3
"""Time-of-day analysis of the cron slots (raw-net/timeofday/slot-*). Writes raw-net/timeofday/analysis.md.
Per slot: median / p95 ms per route (ML-DSA-44), failed chunk attempts, echo 16 KB median for b-open at start/end, networkQuality uplink."""
import csv, glob, os, re, statistics as st, collections
B = 'raw-net/timeofday'; ROUTES = ['lan', 'b-open', 'b-new', 'c-open', 'c-new']
def q(v, p):
    v = sorted(v); k = (len(v) - 1) * p; f = int(k); c = min(f + 1, len(v) - 1); return v[f] + (v[c] - v[f]) * (k - f)
rows = []
for d in sorted(glob.glob(f'{B}/slot-*')):
    sid = os.path.basename(d)[5:]; t = collections.defaultdict(list)
    for f in glob.glob(f'{d}/camp/chunks/r*-p44-*.csv'):
        sc = re.match(r'r\d+-p\d+-(.+)-c\d+\.csv', os.path.basename(f)).group(1)
        for r in csv.DictReader(open(f)): t[sc].append(float(r['total_us']) / 1000)
    if not t: continue
    meta = list(csv.DictReader(open(f'{d}/camp/meta.csv'))) if os.path.exists(f'{d}/camp/meta.csv') else []
    fails = sum(1 for m in meta if m['rc'] != '0' or m['invalid'] != '0')
    def echo(mom, sc='b-open'):
        fs = glob.glob(f'{d}/records/echo-series/echo-{mom}-*-{sc}.csv')
        if not fs: return ''
        v = [float(r['rtt_us']) / 1000 for r in csv.DictReader(open(fs[0])) if r['size'] == '16384']
        return f'{st.median(v):.0f}' if v else ''
    nq = ''
    fs = sorted(glob.glob(f'{d}/records/network-quality/nq-start-*.txt'))
    if fs:
        m = re.search(r'Uplink capacity:\s*([\d.]+)', open(fs[0]).read()); nq = m.group(1) if m else ''
    load = st.mean(float(m['mac_load1']) for m in meta) if meta else 0
    rows.append((sid, t, fails, echo('start'), echo('end'), nq, load))
out = ['# Time-of-day slots (home Wi-Fi, ML-DSA-44 2-of-2, 200 signatures per route per slot)\n',
       '| slot (local) | ' + ' | '.join(f'{r} med/p95' for r in ROUTES) + ' | failed chunks | b-open 16KB echo start/end | uplink Mbit/s | Mac load |', '|' + '---|' * (len(ROUTES) + 5)]
for sid, t, fails, e0, e1, nq, load in rows:
    cells = [f'{st.median(t[r]):.0f} / {q(t[r], .95):.0f}' if t[r] else '-' for r in ROUTES]
    out.append(f'| {sid} | ' + ' | '.join(cells) + f' | {fails} | {e0}/{e1} | {nq} | {load:.1f} |')
byh = collections.defaultdict(lambda: collections.defaultdict(list))
for sid, t, *_ in rows:
    for r in ROUTES: byh[int(sid[9:11])][r].append(st.median(t[r])) if t[r] else None
out += ['\n## Median of slot medians by hour of day (ms)\n', '| hour | slots | ' + ' | '.join(ROUTES) + ' |', '|' + '---|' * (len(ROUTES) + 2)]
for h in sorted(byh): out.append(f'| {h:02d} | {len(byh[h][ROUTES[0]])} | ' + ' | '.join(f'{st.median(byh[h][r]):.0f}' if byh[h][r] else '-' for r in ROUTES) + ' |')
open(f'{B}/analysis.md', 'w').write('\n'.join(out) + '\n'); print('\n'.join(out))
