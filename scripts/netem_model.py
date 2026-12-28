#!/usr/bin/env python3
"""J10: fit a simple cost model to the netem grid and test it on real paths (Uruguay). Pure python (no numpy).
Per signature (all attempts): total_ms = c0 + A*cA + A*kR*RTT + kB*8*(bytes_tx+bytes_rx)/(BW*1000)
  A = attempts (rejection sampling; each attempt = 3 network rounds), RTT = added RTT (ms), BW in Mbit/s (unshaped = 1000), bytes over all attempts.
Fit on open-connection, lossless cells (20 cells + unshaped). Then: predict held-out cells (loss, new connection) and Uruguay."""
import csv, glob, re, collections, statistics as st, json
D = 'raw-net'
def rows(pattern, route_rx):
    for f in glob.glob(pattern):
        m = re.search(route_rx, f)
        if not m: continue
        for r in csv.DictReader(open(f)):
            if r['ok'] == 'true' and r['total_us']: yield m, r
def solve(A, b):
    n = len(b); M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for i in range(n):
        p = max(range(i, n), key=lambda j: abs(M[j][i])); M[i], M[p] = M[p], M[i]
        for j in range(n):
            if j != i:
                f = M[j][i] / M[i][i]; M[j] = [x - f * y for x, y in zip(M[j], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]
def feats(r, rtt, bw):
    A = float(r['attempts']); by = float(r['bytes_tx']) + float(r['bytes_rx'])
    return [1.0, A, A * rtt, 8 * by / ((bw if bw else 1000) * 1000)]
# fit
cells = collections.defaultdict(list); X = []; y = []
for m, r in rows(f'{D}/netem/chunks/*.csv', r'p44-lan(-new)?-n([\d.]+)-b([\d.]+)-l([\d.]+)'):
    new, rtt, bw, loss = m.group(1), float(m.group(2)), float(m.group(3)), float(m.group(4))
    key = (bool(new), rtt, bw, loss); cells[key].append((r, rtt, bw)); 
fit_keys = [k for k in cells if not k[0] and k[3] == 0]
n4 = 4; AtA = [[0.0] * n4 for _ in range(n4)]; Aty = [0.0] * n4; N = 0
for k in fit_keys:
    for r, rtt, bw in cells[k]:
        f = feats(r, rtt, bw); t = float(r['total_us']) / 1000; N += 1
        for i in range(n4):
            Aty[i] += f[i] * t
            for j in range(n4): AtA[i][j] += f[i] * f[j]
coef = solve(AtA, Aty); names = ['c0_ms', 'cA_ms_per_attempt', 'kR_rounds_per_attempt', 'kB_bandwidth_factor']
print('fit on', N, 'signatures:', dict(zip(names, [round(c, 3) for c in coef])))
def predict_mean(rowlist, rtt, bw, extra=0.0):
    return st.mean(sum(c * f for c, f in zip(coef, feats(r, rtt, bw))) + extra for r in rowlist)
out = []
def med(v): v = sorted(v); return v[len(v) // 2]
def rep(label, kind, key, rowlist, rtt, bw, extra=0.0):
    obs = st.mean(float(r['total_us']) / 1000 for r in rowlist); pr = predict_mean(rowlist, rtt, bw, extra)
    out.append(dict(label=label, kind=kind, rtt=rtt, bw=bw, n=len(rowlist), observed_mean_ms=round(obs, 1), predicted_mean_ms=round(pr, 1), error_pct=round(100 * (pr - obs) / obs, 1)))
# connection-setup cost for new-connection signatures: extra = e0 + e1*RTT, fit on the netem new-connection cells (0, 5, 50, 200 ms)
ex_x = []; ex_y = []
for k in sorted(cells):
    if k[0]:
        rl = [r for r, _, _ in cells[k]]; ex_x.append(k[1]); ex_y.append(st.mean(float(r['total_us']) / 1000 for r in rl) - predict_mean(rl, k[1], k[2]))
mxx, myy = st.mean(ex_x), st.mean(ex_y); e1 = sum((x - mxx) * (y - myy) for x, y in zip(ex_x, ex_y)) / sum((x - mxx) ** 2 for x in ex_x); e0 = myy - e1 * mxx
print('new-connection extra = %.1f ms + %.2f x RTT' % (e0, e1))
out.clear()
for k in sorted(cells):
    rl = [r for r, _, _ in cells[k]]
    if k in fit_keys: rep(f'open rtt{k[1]:g} bw{k[2]:g}', 'fit', k, rl, k[1], k[2])
    elif k[3] > 0: rep(f'open rtt{k[1]:g} bw{k[2]:g} loss{k[3]:g}%', 'held-out loss', k, rl, k[1], k[2])
    else: rep(f'new-conn rtt{k[1]:g} bw{k[2]:g} (extra fitted on these cells)', 'new-conn (fitted extra)', k, rl, k[1], k[2], e0 + e1 * k[1])
# Uruguay (real path): ICMP to the VM is blocked, so no ping RTT exists. RTT-equivalent is calibrated on the TCP+WebSocket connect time of
# new-connection signatures: connect_us is measured in the netem new-connection cells (5/50/200 ms), fit connect = a + b*RTT, invert for Uruguay.
def med(v): v = sorted(v); return v[len(v) // 2]
cx = []; cy = []
for k in cells:
    if k[0] and k[1] > 0: cx.append(k[1]); cy.append(med([float(r['connect_us']) / 1000 for r, _, _ in cells[k]]))
mx, my = st.mean(cx), st.mean(cy); b_ = sum((x - mx) * (y - my) for x, y in zip(cx, cy)) / sum((x - mx) ** 2 for x in cx); a_ = my - b_ * mx
uy_connect = med([float(r['connect_us']) / 1000 for _, r in rows(f'{D}/uy/slot-*/in/chunks/*.csv', r'p44-uy-new')])
rtt_uy = (uy_connect - a_) / b_; print('connect(netem) = %.1f + %.2f*RTT; Uruguay connect median %.1f ms -> RTT-equivalent %.0f ms' % (a_, b_, uy_connect, rtt_uy))
for kind, rx in (('open', r'p44-uy-open'), ('new', r'p44-uy-new')):
    rl = [r for _, r in rows(f'{D}/uy/slot-*/in/chunks/*.csv', rx)]
    ex = e0 + e1 * rtt_uy if kind == 'new' else 0.0
    rep(f'Mac->Uruguay {kind} (RTT-equivalent {rtt_uy:.0f} ms)', 'real path', None, rl, rtt_uy, 0, ex)
json.dump(dict(coef=dict(zip(names, coef)), new_conn_extra=dict(e0_ms=e0, e1_per_rtt=e1), fit_signatures=N, uruguay_rtt_ms=rtt_uy, rows=out), open('netem_model.json', 'w'), indent=1)
w = csv.DictWriter(open('netem_model_check.csv', 'w'), list(out[0]), lineterminator='\n'); w.writeheader(); w.writerows(out)
for o in out: print(o)
