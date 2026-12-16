import re, glob, os, csv, statistics as st, collections
def dur(s):
    m=re.fullmatch(r'([\d.]+)(ns|µs|us|ms|s)',s.strip())
    v=float(m.group(1)); return v*{'ns':1e-3,'µs':1,'us':1,'ms':1e3,'s':1e6}[m.group(2)]  # microseconds
def pct(v,p):
    v=sorted(v); k=(len(v)-1)*p/100; f=int(k); c=min(f+1,len(v)-1); return v[f]+(v[c]-v[f])*(k-f)
rows=[]
for f in sorted(glob.glob('raw/*.txt')):
    m=re.match(r'raw/(\d+)-of-(\d+)-p(\d+)-run(\d+)\.txt',f); t,n,p,k=map(int,m.groups())
    txt=open(f).read().split('=== AVERAGED')[0]
    keygen=[dur(x) for x in re.findall(r'GENERATION OF KEYS (\S+) for',txt)]
    ver=[dur(x) for x in re.findall(r'VERIFICATION (\S+) for',txt)]
    comb=re.findall(r'Avg Combine Time per Attempt \(over total: (\d+)\): (\S+)',txt)
    r=re.findall(r'Party (\d+) - Avg Round ([123]) \w+ Time: (\S+)',txt)
    byts=re.findall(r'Round ([123]): (\d+) bytes',txt)
    N=len(keygen); assert N==len(ver)==len(comb)==1000 or N==len(comb),(f,N)
    per=collections.defaultdict(lambda:[[0]*3 for _ in range(t)]); 
    rr=[[[0.0]*3 for _ in range(t)] for _ in range(N)]
    for idx,(pp,rd,d) in enumerate(r):
        it=idx//(3*t); rr[it][int(pp)][int(rd)-1]=dur(d)
    for i in range(N):
        att=int(comb[i][0]); c=dur(comb[i][1])
        cpu=att*(sum(sum(x) for x in rr[i])+c)
        par=att*(max(sum(x) for x in rr[i])+c)
        rows.append(dict(t=t,n=n,p=p,run=k,iter=i,keygen_us=keygen[i],attempts=att,sign_cpu_us=cpu,sign_critpath_us=par,verify_us=ver[i],
          r1_us=sum(x[0] for x in rr[i])/t,r2_us=sum(x[1] for x in rr[i])/t,r3_us=sum(x[2] for x in rr[i])/t,combine_us=c,
          bytes_r1=int(byts[i*3*t][1]),bytes_r2=int(byts[i*3*t+1][1]),bytes_r3=int(byts[i*3*t+2][1])))
with open('results.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(len(rows),'rows')
