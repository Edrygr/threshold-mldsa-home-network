#!/usr/bin/env python3
"""Side-by-side comparison of every scenario found in data/<version>/<scenario>/ that has chunks/ (network scenarios).
Same columns for every scenario: medians and p95 of total time per configuration, plus the recorded conditions.
Usage: python3 analysis/compare_scenarios.py [data_dir]  -> writes <data_dir>/COMPARISON.md"""
import csv,glob,json,os,re,sys,statistics as st
D=sys.argv[1] if len(sys.argv)>1 else 'data'
def q(v,p):
    v=sorted(v);k=(len(v)-1)*p;f=int(k);c=min(f+1,len(v)-1);return v[f]+(v[c]-v[f])*(k-f)
scen=[]
for md in sorted(glob.glob(f'{D}/*/*/metadata.json')):
    d=os.path.dirname(md)
    files=glob.glob(f'{d}/chunks/*.csv')+glob.glob(f'{d}/sign-*.csv')
    if not files: continue
    scen.append((d,json.load(open(md)),files))
cells={}
for d,meta,files in scen:
    name=f"{meta['version']}/{meta['scenario']}"
    for f in files:
        b=os.path.basename(f)
        m=re.match(r'r\d+-p(\d+)-(.+)-c\d+\.csv',b) or re.match(r'sign-(.+)\.csv',b)
        p,sc=(m.group(1),m.group(2)) if len(m.groups())==2 else ('44',m.group(1))
        cells.setdefault((int(p),sc,name),[]).extend(float(r['total_us'])/1000 for r in csv.DictReader(open(f)) if r['ok']=='true')
names=[f"{m['version']}/{m['scenario']}" for _,m,_ in scen]
L=['# Scenario comparison (generated)\n','Total time per signature, ms: median / p95 (n). Always read together with the conditions below.\n']
L.append('| Param set | Path | '+' | '.join(names)+' |'); L.append('|---|---|'+'---|'*len(names))
for p in (44,65,87):
    for sc in ('lan','cf-open','cf-new'):
        row=[]
        for n in names:
            v=cells.get((p,sc,n)); row.append(f'{st.median(v):.1f} / {q(v,.95):.1f} (n={len(v)})' if v else '–')
        if any(c!='–' for c in row): L.append(f'| ML-DSA-{p} | {sc} | '+' | '.join(row)+' |')
L.append('\n## Conditions\n')
for d,m,_ in scen: L.append(f"- **{m['version']}/{m['scenario']}** ({m['date']}): {m['network_type']}. {m.get('note','')} {m.get('scenario_note','')}".rstrip())
open(f'{D}/COMPARISON.md','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
