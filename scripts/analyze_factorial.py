#!/usr/bin/env python3
"""Aggregate factorial/<block>/{runs.csv,iterations.csv.gz} -> factorial_summary.csv + tables_factorial.md"""
import csv, gzip, glob, os, re, sys, collections, statistics as st, math
def pct(v,p):
    v=sorted(v);k=(len(v)-1)*p/100;f=int(k);c=min(f+1,len(v)-1);return v[f]+(v[c]-v[f])*(k-f)
def fm(x):
    return f'{x/1000:.2f} ms' if x>=1000 else f'{x:.0f} µs'
blocks=sorted(d for d in glob.glob('factorial/*') if os.path.isdir(d) and os.path.exists(d+'/runs.csv'))
runs=[]; 
for b in blocks: runs+=list(csv.DictReader(open(b+'/runs.csv')))
info={r['run_id']:r for r in runs}
cell=collections.defaultdict(lambda:collections.defaultdict(list))  # (block,t,n,p,load) -> metric -> list
for b in blocks:
    with gzip.open(b+'/iterations.csv.gz','rt') as fh:
        for r in csv.DictReader(fh):
            ri=info.get(r['run_id'])
            if not ri: continue
            k=(ri['block'],int(ri['t']),int(ri['n']),int(ri['p']),int(ri['load']))
            c=cell[k]
            c['att'].append(int(r['attempts']))
            for m,col in (('seq','sign_seq_us'),('crit','sign_crit_us'),('mac','mac_side_us'),('cos','cosigner_side_us'),('ver','verify_us'),('kg','keygen_us')): c[m].append(float(r[col]))
            c['bytes']=int(r['bytes_per_attempt'])
runmeans=collections.defaultdict(lambda:collections.defaultdict(list))
for r in runs:
    k=(r['block'],int(r['t']),int(r['n']),int(r['p']),int(r['load']))
    runmeans[k]['mac'].append(float(r['mac_mean_us'])); runmeans[k]['crit'].append(float(r['sign_crit_mean_us'])); runmeans[k]['seq'].append(float(r['sign_seq_mean_us']))
    runmeans[k]['hot'].append(int(r['thermal_warn']))
rows=[]
for k in sorted(cell):
    c=cell[k]; b,t,n,p,load=k
    d=dict(block=b,config=f'{t}-of-{n}',p=p,load=load,runs=len(runmeans[k]['mac']),iters=len(c['att']))
    for m in ('mac','cos','seq','crit','ver','kg'):
        d[f'{m}_mean']=st.mean(c[m]); d[f'{m}_med']=st.median(c[m]); d[f'{m}_p95']=pct(c[m],95); d[f'{m}_p99']=pct(c[m],99)
    a=c['att']; d['att_mean']=st.mean(a); d['att_p95']=pct(a,95); d['att_p99']=pct(a,99); d['att_max']=max(a)
    for j in (1,2,3,4): d[f'P_att{j}']=a.count(j)/len(a)
    d['P_att5plus']=sum(1 for x in a if x>=5)/len(a)
    rm=runmeans[k]['mac']; sd=st.stdev(rm) if len(rm)>1 else 0
    d['mac_runmean_cv_pct']=100*sd/st.mean(rm); d['mac_mean_ci95_half_us']=1.99*sd/math.sqrt(len(rm))
    d['bytes_per_attempt']=c['bytes']; d['thermal_warn_runs']=sum(runmeans[k]['hot'])
    rows.append(d)
with open('factorial_summary.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows([{k:(round(v,3) if isinstance(v,float) else v) for k,v in r.items()} for r in rows])
out=[]
for b in blocks:
    bn=os.path.basename(b); R=[r for r in rows if r['block']==bn]
    if not R: continue
    nr=sum(r['runs'] for r in R)
    out.append(f'## Block `{bn}` ({nr} runs, {sum(r["iters"] for r in R)} signatures)\n')
    for load in (0,4):
        out.append(f'### Load = {load} busy processes (normal priority)\n')
        out.append('| Config | Mac side mean / median / p95 / p99 | Total, parallel parties (critical path) mean / p95 / p99 | Total, sequential mean / p95 | Cosigner side mean / p95 | Verify med | Keygen med |')
        out.append('|---|---|---|---|---|---|---|')
        for r in R:
            if r['load']!=load: continue
            out.append(f"| {r['config']} p{r['p']} | {fm(r['mac_mean'])} / {fm(r['mac_med'])} / {fm(r['mac_p95'])} / {fm(r['mac_p99'])} | {fm(r['crit_mean'])} / {fm(r['crit_p95'])} / {fm(r['crit_p99'])} | {fm(r['seq_mean'])} / {fm(r['seq_p95'])} | {fm(r['cos_mean'])} / {fm(r['cos_p95'])} | {fm(r['ver_med'])} | {fm(r['kg_med'])} |")
        out.append('')
        out.append(f'Signing attempts (rejections = attempts-1), load {load}:\n')
        out.append('| Config | P(1) | P(2) | P(3) | P(4) | P(>=5) | mean | p95 | p99 | max | bytes/party/attempt | between-run CV of Mac mean | 95% CI half-width (Mac mean) |')
        out.append('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
        for r in R:
            if r['load']!=load: continue
            out.append(f"| {r['config']} p{r['p']} | {r['P_att1']*100:.1f}% | {r['P_att2']*100:.1f}% | {r['P_att3']*100:.1f}% | {r['P_att4']*100:.1f}% | {r['P_att5plus']*100:.1f}% | {r['att_mean']:.2f} | {r['att_p95']:.0f} | {r['att_p99']:.0f} | {r['att_max']} | {r['bytes_per_attempt']} | {r['mac_runmean_cv_pct']:.1f}% | ±{fm(r['mac_mean_ci95_half_us'])} |")
        out.append('')
    out.append('### Effect of load (Mac-side mean, load 4 vs load 0)\n')
    out.append('| Config | load 0 | load 4 | ratio |'); out.append('|---|---|---|---|')
    d0={(r['config'],r['p']):r for r in R if r['load']==0}; d4={(r['config'],r['p']):r for r in R if r['load']==4}
    for key in d0:
        if key in d4: out.append(f"| {key[0]} p{key[1]} | {fm(d0[key]['mac_mean'])} | {fm(d4[key]['mac_mean'])} | {d4[key]['mac_mean']/d0[key]['mac_mean']:.2f}x |")
    out.append('')
open('tables_factorial.md','w').write('\n'.join(out))
print('blocks',blocks,'cells',len(rows)); print('thermal warn runs:',sum(r['thermal_warn_runs'] for r in rows))
