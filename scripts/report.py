import csv,collections,statistics as st,re
R=list(csv.DictReader(open('results.csv')))
def pct(v,p):
    v=sorted(v);k=(len(v)-1)*p/100;f=int(k);c=min(f+1,len(v)-1);return v[f]+(v[c]-v[f])*(k-f)
def f(x):
    return f'{x/1000:.2f} ms' if x>=1000 else f'{x:.0f} µs'
g=collections.defaultdict(list)
for r in R:g[(int(r['p']),int(r['t']),int(r['n']))].append(r)
sizes={44:(1312,2420),65:(1952,3309),87:(2592,4627)}
out=[]
def col(v,k):return [float(x[k]) for x in v]
summ={}
for p in (44,65,87):
    out.append(f'### ML-DSA-{p}\n')
    out.append('| Config | Keygen (median / p95) | Sign, all parties sequential (median / mean / p95) | Sign, critical path (median / mean / p95) | Verify (median / p95) | Avg attempts (max) | Bytes/party R1+R2+R3 | PK / Sig |')
    out.append('|---|---|---|---|---|---|---|---|')
    for (pp,t,n),v in sorted(g.items()):
        if pp!=p:continue
        kg,sc,sp,ve=col(v,'keygen_us'),col(v,'sign_cpu_us'),col(v,'sign_critpath_us'),col(v,'verify_us')
        at=[int(x['attempts']) for x in v]
        b=(int(v[0]['bytes_r1']),int(v[0]['bytes_r2']),int(v[0]['bytes_r3']))
        out.append(f'| {t}-of-{n} | {f(st.median(kg))} / {f(pct(kg,95))} | {f(st.median(sc))} / {f(st.mean(sc))} / {f(pct(sc,95))} | {f(st.median(sp))} / {f(st.mean(sp))} / {f(pct(sp,95))} | {f(st.median(ve))} / {f(pct(ve,95))} | {st.mean(at):.2f} ({max(at)}) | {b[0]}+{b[1]}+{b[2]} = {sum(b)} | {sizes[p][0]} / {sizes[p][1]} |')
        summ[(p,t,n)]=(st.mean(sc),st.mean(sp),st.median(ve),st.median(kg))
    out.append('')
# run-to-run variance
out.append('### Run-to-run variance (sign time, all parties sequential, per run of 1000: median | mean)\n')
out.append('| Config | Run 1 | Run 2 | Run 3 | Spread (max-min)/center |'); out.append('|---|---|---|---|---|')
for (pp,t,n),v in sorted(g.items(),key=lambda x:(x[0][1],x[0][2],x[0][0])):
    m=[st.median(col([x for x in v if x['run']==str(k)],'sign_cpu_us')) for k in (1,2,3)]; mm=[st.mean(col([x for x in v if x['run']==str(k)],'sign_cpu_us')) for k in (1,2,3)]
    out.append(f'| {t}-of-{n} p{pp} | {f(m[0])} / {f(mm[0])} | {f(m[1])} / {f(mm[1])} | {f(m[2])} / {f(mm[2])} | median {(max(m)-min(m))/st.median(m)*100:.0f}%, mean {(max(mm)-min(mm))/st.mean(mm)*100:.1f}% |')
open('tables.md','w').write('\n'.join(out))
# baselines
B=collections.defaultdict(list)
for l in open('baselines/baseline-output.txt'):
    m=re.match(r'Benchmark(\w+)/(\w+)-\d+\s+\d+\s+([\d.]+) ns/op',l)
    if m:B[(m.group(1),m.group(2))].append(float(m.group(3))/1000)
cmp=['| Level | Scheme | Keygen | Sign | Verify | Sig size |','|---|---|---|---|---|---|']
e=lambda k:st.median(B[('ECDSAP256',k)])
cmp.append(f'| (classical) | ECDSA P-256 | {f(e("keygen"))} | {f(e("sign"))} | {f(e("verify"))} | ~72 B |')
for p in (44,65,87):
    s=lambda k:st.median(B[(f'MLDSA{p}',k)])
    cmp.append(f'| {p} | single-party ML-DSA | {f(s("keygen"))} | {f(s("sign"))} | {f(s("verify"))} | {sizes[p][1]} B |')
    for (t,n) in ((2,2),(2,3)):
        sc,sp,ve,kg=summ[(p,t,n)]
        cmp.append(f'| {p} | threshold {t}-of-{n} (local; sign = mean) | {f(kg)} | {f(sc)} seq / {f(sp)} crit.path | {f(ve)} | {sizes[p][1]} B |')
open('compare.md','w').write('\n'.join(cmp))
print('\n'.join(cmp)); print(); print(open('tables.md').read())
