#!/usr/bin/env python3
"""Mac (block ac, load 0) vs VM (block vm) compute comparison, same harness/definitions.
Reads factorial/ac + factorial_vm/vm ; baselines/baseline-output.txt + baselines/baseline-output-vm.txt -> compare_vm.md"""
import csv,gzip,re,collections,statistics as st
def pct(v,p):
    v=sorted(v);k=(len(v)-1)*p/100;f=int(k);c=min(f+1,len(v)-1);return v[f]+(v[c]-v[f])*(k-f)
def fm(x): return f'{x/1000:.2f} ms' if x>=1000 else f'{x:.0f} µs'
def load(d,load0=True):
    runs={r['run_id']:r for r in csv.DictReader(open(d+'/runs.csv'))}
    cell=collections.defaultdict(lambda:collections.defaultdict(list)); nruns=collections.Counter()
    for r in runs.values():
        if r['load']=='0': nruns[(r['config'],int(r['p']))]+=1
    with gzip.open(d+'/iterations.csv.gz','rt') as fh:
        for r in csv.DictReader(fh):
            ri=runs.get(r['run_id'])
            if not ri or ri['load']!='0': continue
            k=(ri['config'],int(ri['p']))
            if k[0] not in ('2-of-2','2-of-3'): continue
            c=cell[k]; c['att'].append(int(r['attempts'])); c['mac'].append(float(r['mac_side_us'])); c['cos'].append(float(r['cosigner_side_us'])); c['ver'].append(float(r['verify_us'])); c['kg'].append(float(r['keygen_us']))
    return cell,nruns
M,mn=load('factorial/ac'); V,vn=load('factorial_vm/vm')
S=lambda v:(st.mean(v),st.median(v),pct(v,95),pct(v,99))
out=['| Config | Machine | runs x sigs | Mac-side(*) mean | median | p95 | p99 | cosigner-side mean | attempts mean | P(1st attempt) | attempts p95 / p99 |','|---|---|---|---|---|---|---|---|---|---|---|']
ratios=['| Config | VM / Mac mean | VM / Mac median | VM / Mac p95 | VM / Mac p99 |','|---|---|---|---|---|']
for k in sorted(M, key=lambda x:(x[0],x[1])):
    for name,C,n in (('Mac (M4, plugged in)',M,mn),('VM (Xeon E5-2670 v3, 2 vCPU)',V,vn)):
        c=C[k]; a=c['att']; s=S(c['mac'])
        out.append(f"| {k[0]} p{k[1]} | {name} | {n[k]} x 200 | {fm(s[0])} | {fm(s[1])} | {fm(s[2])} | {fm(s[3])} | {fm(st.mean(c['cos']))} | {st.mean(a):.2f} | {100*a.count(1)/len(a):.0f}% | {pct(a,95):.0f} / {pct(a,99):.0f} |")
    sm,sv=S(M[k]['mac']),S(V[k]['mac']); ratios.append(f"| {k[0]} p{k[1]} | "+" | ".join(f'{b/a:.2f}x' for a,b in zip(sm,sv))+" |")
B={}
for tag,f in (('Mac','baselines/baseline-output.txt'),('VM','baselines/baseline-output-vm.txt')):
    d=collections.defaultdict(list)
    for l in open(f):
        m=re.match(r'Benchmark(\w+)/(\w+)-\d+\s+\d+\s+([\d.]+) ns/op',l)
        if m: d[(m.group(1),m.group(2))].append(float(m.group(3))/1000)
    B[tag]={k:st.median(v) for k,v in d.items()}
bl=['| Operation | Mac (M4) | VM (Xeon) | VM / Mac |','|---|---|---|---|']
for alg in ('ECDSAP256','MLDSA44','MLDSA65','MLDSA87'):
    for op in ('keygen','sign','verify'):
        a,b=B['Mac'][(alg,op)],B['VM'][(alg,op)]; bl.append(f"| {alg} {op} | {fm(a)} | {fm(b)} | {b/a:.2f}x |")
open('compare_vm.md','w').write('\n'.join(['(*) Mac-side = attempts x (Party 0 rounds 1-3 + Combine), same definition on both machines; on the VM the harness also runs everything in one process, so this is the per-signature compute a party that also combines would spend on that machine.','',*out,'','VM / Mac ratios of the Mac-side statistics:','',*ratios,'','Single-party baselines (median of 10 `go test -bench` runs, mean time per operation):','',*bl]))
print(open('compare_vm.md').read())
