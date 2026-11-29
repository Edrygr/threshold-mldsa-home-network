#!/usr/bin/env python3
"""Tables for ONE network scenario. Same tables and the same conditions columns for every scenario.
Usage: analyze_scenario.py data/v0.1/home-wifi [label]  -> writes <dir>/analysis.md"""
import csv,glob,os,re,sys,statistics as st,collections
D=sys.argv[1].rstrip('/'); C=D; R=D; OUT=D+'/analysis'; LABEL=sys.argv[2] if len(sys.argv)>2 else os.path.basename(D)
def q(v,p):
    v=sorted(v); k=(len(v)-1)*p; f=int(k); c=min(f+1,len(v)-1); return v[f]+(v[c]-v[f])*(k-f)
rows=collections.defaultdict(list)   # (p,scenario)->list of dict
byrun=collections.defaultdict(list)
for f in glob.glob(f'{C}/chunks/*.csv'):
    m=re.match(r'r(\d+)-p(\d+)-(.+)-c(\d+)\.csv',os.path.basename(f)); run,p,sc,_=m.groups()
    for r in csv.DictReader(open(f)):
        r={k:(float(v) if k not in('ok','cf_colo','family') else v) for k,v in r.items()}; r['run']=int(run)
        rows[(int(p),sc)].append(r); byrun[(int(p),sc,int(run))].append(r)
SC=['lan','cf-open','cf-new']; L=[]; add=L.append
tot=sum(len(v) for v in rows.values()); bad=sum(1 for v in rows.values() for r in v if r['ok']!='true')
add(f'# {LABEL}\n\nSignatures: {tot}, failed verification: {bad}.\n')
add('## Latency per configuration (ms, total time of one signature)\n')
add('| Param | Scenario | n | median | mean | p95 | p99 | max | mean attempts | p95 attempts |\n|---|---|---|---|---|---|---|---|---|---|')
for p in (44,65,87):
  for sc in SC:
    v=rows.get((p,sc));
    if not v: continue
    t=[r['total_us']/1000 for r in v]; a=[r['attempts'] for r in v]
    add(f'| ML-DSA-{p} | {sc} | {len(v)} | {st.median(t):.1f} | {st.mean(t):.1f} | {q(t,.95):.1f} | {q(t,.99):.1f} | {max(t):.0f} | {st.mean(a):.2f} | {q(a,.95):.0f} |')
add('\n## Where the time goes (medians, ms)\n')
add('| Param | Scenario | Mac compute | co-signer compute | network wait (3 rounds) | connect (median) | network share of total |\n|---|---|---|---|---|---|---|')
for p in (44,65,87):
  for sc in SC:
    v=rows.get((p,sc))
    if not v: continue
    mc=st.median(r['mac_compute_us'] for r in v)/1000; sc_=st.median(r['server_compute_us'] for r in v)/1000
    nw=[(r['net_r1_us']+r['net_r2_us']+r['net_r3_us'])/1000 for r in v]; cn=st.median(r['connect_us'] for r in v)/1000
    sh=st.median((r['net_r1_us']+r['net_r2_us']+r['net_r3_us'])/r['total_us'] for r in v)
    add(f'| ML-DSA-{p} | {sc} | {mc:.2f} | {sc_:.2f} | {st.median(nw):.1f} | {cn:.1f} | {sh*100:.0f}% |')
add('\n## Variation between the 3 runs (median ms)\n\n| Param | Scenario | run 1 | run 2 | run 3 |\n|---|---|---|---|---|')
for p in (44,65,87):
  for sc in SC:
    m=[st.median(r['total_us']/1000 for r in byrun[(p,sc,k)]) if byrun.get((p,sc,k)) else float('nan') for k in (1,2,3)]
    add(f'| ML-DSA-{p} | {sc} | '+' | '.join(f'{x:.1f}' for x in m)+' |')
add('\n## Bytes per signature (mean, tx/rx) and edge\n')
for p in (44,65,87):
  v=rows[(p,'cf-open')]; add(f'- ML-DSA-{p}: tx {st.mean(r["bytes_tx"] for r in v)/1024:.1f} KiB, rx {st.mean(r["bytes_rx"] for r in v)/1024:.1f} KiB per signature (mean, includes retries)')
colo=collections.Counter(r['cf_colo'].split('-')[-1] for v in rows.values() for r in v if r['cf_colo']); add(f'- Cloudflare edge (cf-ray): {dict(colo)}')
# echo series
add('\n## Echo series (median RTT ms, 30 samples each; start / ~75% / end)\n\n| Path | Size | start | 75% | end | pooled median | pooled p95 |\n|---|---|---|---|---|---|---|')
E={}
for sc in ('lan','cf-open'):
  for size in ('32','6144','16384'):
    per=[];allv=[]
    for lab in ('start','at75pct','end'):
        f=glob.glob(f'{R}/echo-series/echo-{lab}-*-{sc}.csv')
        v=[float(r['rtt_us'])/1000 for r in csv.DictReader(open(f[0])) if r['size']==size] if f else []
        per.append(st.median(v) if v else float('nan')); allv+=v
    E[(sc,int(size))]=st.median(allv)
    add(f'| {"Wi-Fi to VM" if sc=="lan" else "Cloudflare"} | {size} B | '+' | '.join(f'{x:.1f}' for x in per)+f' | {st.median(allv):.1f} | {q(allv,.95):.1f} |')
cf=lambda s:E[('cf-open',s)]
slope=(cf(16384)-cf(6144))/((16384-6144)/1024)
add(f'\nCloudflare echo: {slope:.1f} ms per extra KiB (6 KiB to 16 KiB). If that extra time were all the uplink, it would imply about {8.192/slope*1000/1000:.2f} Mbit/s of effective upload (an upper bound on interpretation; the cause of the size dependence on this path is still open).')
# model, p44 only
add('\n## Model check (ML-DSA-44): measured median vs compute + attempts x RTTs\n\n| Scenario | measured median | model A (3 x RTT32) | model B (RTT 32 + 5888 + 4608 B, interpolated from echo) |\n|---|---|---|---|')
def rtt(sc,size):
    xs=[(32,E[(sc,32)]),(6144,E[(sc,6144)]),(16384,E[(sc,16384)])]
    for (a,ya),(b,yb) in zip(xs,xs[1:]):
        if size<=b: return ya+(yb-ya)*(size-a)/(b-a)
    return xs[-1][1]
for sc in SC:
    v=rows[(44,sc)]; t=st.median(r['total_us']/1000 for r in v); at=st.mean(r['attempts'] for r in v)
    comp=st.mean((r['mac_compute_us']+r['server_compute_us'])/1000 for r in v)
    e=lambda s:E[('lan' if sc=='lan' else 'cf-open',s)] if s in (32,) else rtt('lan' if sc=='lan' else 'cf-open',s)
    A=comp+3*at*e(32)*1; B=comp+at*(e(32)+rtt('lan' if sc=='lan' else 'cf-open',5888)+rtt('lan' if sc=='lan' else 'cf-open',4608))
    if sc=='cf-new': A+=st.median(r['connect_us'] for r in v)/1000*0; 
    add(f'| {sc} | {t:.1f} | {A:.1f} ({A/t:.2f}x) | {B:.1f} ({B/t:.2f}x) |')
add('\n(cf-new opens a new connection per signature; connection setup is included in measured total only if reported by the client, model does not add it.)')
# networkQuality
add('\n## Connection measured by Apple networkQuality (capacity, Mbit/s)\n\n| Moment | uplink | downlink |\n|---|---|---|')
for r in csv.DictReader(open(f'{D}/network_quality.csv')): add(f"| {r['moment']} | {float(r['uplink_mbps']):.1f} | {float(r['downlink_mbps']):.1f} |")
add('\n## Wi-Fi link\n\n| Moment | PHY | channel | signal / noise (dBm) | tx rate (Mbit/s) |\n|---|---|---|---|---|')
if os.path.exists(f'{D}/wifi.csv'):
    for r in csv.DictReader(open(f'{D}/wifi.csv')): add(f"| {r['moment']} | {r['phy_mode']} | {r['channel']} | {r['signal_dbm']} / {r['noise_dbm']} | {r['tx_rate_mbps']} |")
add('\n## CPU during the campaign (sampled every 5 s)\n')
for r in csv.DictReader(open(f'{D}/cpu_summary.csv')): add(f"- {r['machine']}: mean {r['mean_pct']}%, p95 {r['p95_pct']}%, max {r['max_pct']}% (n={r['samples_5s']})")
mac=[float(r['mac_load1']) for r in csv.DictReader(open(f'{D}/meta.csv'))]
add(f'- Mac 1-min load average at block start: mean {st.mean(mac):.2f}, p95 {q(mac,.95):.2f}')
open(OUT+'.md','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
