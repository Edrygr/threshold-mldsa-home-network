#!/usr/bin/env python3
"""Pilot: 50 signatures (p44, IPv4) for 3 scenarios, each preceded by an echo RTT measurement.
Scenarios: lan (ws direct to the VM LAN IP, connection open), cf-open (wss via Cloudflare, one connection reused),
cf-new (wss via Cloudflare, new connection for every signature)."""
import subprocess, csv, statistics as st, collections, json, sys, datetime, os
SC=[('lan','ws://COSIGNER_HOST:8787','open'),('cf-open','wss://cosigner.example.com','open'),('cf-new','wss://cosigner.example.com','new')]
OUT=os.environ.get('PILOT_OUT','raw-net/pilot-cable'); N=50
def pct(v,p):
    v=sorted(v);k=(len(v)-1)*p/100;f=int(k);c=min(f+1,len(v)-1);return v[f]+(v[c]-v[f])*(k-f)
def run(args,log):
    r=subprocess.run(['./netclient-mac']+args,capture_output=True,text=True); open(log,'w').write(r.stdout+r.stderr); return r.stdout
res={}
print('started',datetime.datetime.now().isoformat(timespec='seconds'))
for name,url,conn in SC:
    if os.path.exists(f'{OUT}/sign-{name}.log'):
        res[name]=(open(f'{OUT}/echo-{name}.log').read(),open(f'{OUT}/sign-{name}.log').read()); continue
    e=run(['-mode','echo','-url',url,'-conn',conn,'-sizes','32,5888,4608','-count','50','-warmup','5','-out',f'{OUT}/echo-{name}.csv'],f'{OUT}/echo-{name}.log')
    s=run(['-mode','sign','-url',url,'-conn',conn,'-p','44','-count',str(N),'-warmup','3','-out',f'{OUT}/sign-{name}.csv'],f'{OUT}/sign-{name}.log')
    res[name]=(e,s)
def rows(f): return list(csv.DictReader(open(f)))
lines=['| Scenario | Valid signatures | median total | p95 total | mean attempts | echo RTT 32 B (median / p95) | colo (cf-ray) |','|---|---|---|---|---|---|---|']
model=['| Scenario | measured median | model A: compute + 3 x attempts x RTT32 | A / measured | model B: size-matched echo RTTs | B / measured | measured p95 | model B p95 |','|---|---|---|---|---|---|---|---|']
extra=[]
for name,url,conn in SC:
    S=rows(f'{OUT}/sign-{name}.csv'); E=rows(f'{OUT}/echo-{name}.csv')
    ok=sum(1 for r in S if r['ok']=='true'); tot=[float(r['total_us']) for r in S]; att=[int(r['attempts']) for r in S]
    rtt={sz:[float(r['rtt_us']) for r in E if r['size']==sz] for sz in ('32','5888','4608')}
    conns=[float(r['connect_us']) for r in E if r['size']=='32'] if conn=='new' else []
    rays=collections.Counter(r['cf_ray'].split('-')[-1] for r in S if r['cf_ray']) 
    fam=collections.Counter(r['family'] for r in S)
    lines.append(f"| {name} | {ok}/{len(S)} (+3 warm-up, none invalid: {'yes' if 'invalid signatures: 0 of' in res[name][1] else 'NO'}) | {st.median(tot)/1000:.1f} ms | {pct(tot,95)/1000:.1f} ms | {st.mean(att):.2f} | {st.median(rtt['32'])/1000:.1f} / {pct(rtt['32'],95)/1000:.1f} ms | {dict(rays) if rays else 'n/a (LAN)'} {dict(fam)} |")
    r32=st.median(rtt['32']); rsum=sum(st.median(rtt[k]) for k in ('32','5888','4608'))
    setup=(st.median(conns)+r32) if conn=='new' else 0
    mA=[float(r['mac_compute_us'])+float(r['server_compute_us'])+3*int(r['attempts'])*r32+setup for r in S]
    mB=[float(r['mac_compute_us'])+float(r['server_compute_us'])+int(r['attempts'])*rsum+setup for r in S]
    model.append(f"| {name} | {st.median(tot)/1000:.1f} ms | {st.median(mA)/1000:.1f} ms | {st.median(mA)/st.median(tot):.2f} | {st.median(mB)/1000:.1f} ms | {st.median(mB)/st.median(tot):.2f} | {pct(tot,95)/1000:.1f} ms | {pct(mB,95)/1000:.1f} ms |")
    extra.append(f"- {name}: echo RTT median by size: 32 B {st.median(rtt['32'])/1000:.1f} ms, 5888 B {st.median(rtt['5888'])/1000:.1f} ms, 4608 B {st.median(rtt['4608'])/1000:.1f} ms"+(f"; connect+upgrade median {st.median(conns)/1000:.1f} ms" if conns else '')+f"; median per-signature compute (Mac + cosigner) {st.median([float(r['mac_compute_us'])+float(r['server_compute_us']) for r in S])/1000:.2f} ms; median attempts {st.median(att):.0f}")
txt='\n'.join(['## Pilot results (p44, IPv4 forced, 50 signatures per scenario)','',*lines,'','### Model check (median measured vs predicted)','',*model,'','Model A = per-signature measured compute + 3 round trips x attempts x RTT(32 B echo) (+ connection set-up for cf-new); model B replaces 3 x RTT32 by the sum of the echo RTTs at the real round sizes (32 + 5888 + 4608 bytes).','',*extra])
open(f'{OUT}/pilot-summary.md','w').write(txt); print(txt)
