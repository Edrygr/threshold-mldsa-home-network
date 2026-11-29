#!/usr/bin/env python3
"""Factorial benchmark of the Threshold ML-DSA local harness (upstream thbench, unmodified, normal scheduling priority).
Usage: factorial.py <block> <main_reps> <ref_reps> <iters>
Power state = block label (ac | bat | bat_lpm), set by the operator.
Factors: config x load, load = number of busy-loop processes at normal priority (0 or 4).
  main configs (priority): 2-of-2 and 2-of-3, each at ML-DSA-44/65/87   -> main_reps repetitions
  reference configs:       3-of-3 p44, 3-of-5 p44                       -> ref_reps repetitions (rep <= ref_reps)
Per repetition the two load levels are visited in random order; within a load level the cells are run in random order.
Fixed seed => reproducible plan. Resumable (runs already in runs.csv are skipped).
Per-party metrics come straight from the harness (Party 0 = the Mac, Party 1 = the cosigner; Combine is done by the Mac):
  mac_side   = attempts x (Party0 R1+R2+R3 + Combine)
  cosigner   = attempts x (Party1 R1+R2+R3)   (t>2: sum of parties 1..t-1)
  sign_seq   = attempts x (sum of all parties R1+R2+R3 + Combine)   (everything run one after another, as the harness does)
  sign_crit  = attempts x (slowest party + Combine)                 (parallel parties, zero network)"""
import sys, os, re, csv, gzip, time, random, subprocess, statistics as st, signal, datetime
block, main_reps, ref_reps, iters = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
out = f'factorial/{block}'; os.makedirs(out, exist_ok=True)
MAIN=[(2,2,44),(2,2,65),(2,2,87),(2,3,44),(2,3,65),(2,3,87)]
REF=[(3,3,44),(3,5,44)]
LOADS=[0,4]
def dur(s):
    m=re.fullmatch(r'([\d.]+)(ns|µs|us|ms|s)',s.strip()); return float(m.group(1))*{'ns':1e-3,'µs':1,'us':1,'ms':1e3,'s':1e6}[m.group(2)]
def pct(v,p):
    v=sorted(v);k=(len(v)-1)*p/100;f=int(k);c=min(f+1,len(v)-1);return v[f]+(v[c]-v[f])*(k-f)
def parse(txt,t):
    txt=txt.split('=== AVERAGED')[0]
    kg=[dur(x) for x in re.findall(r'GENERATION OF KEYS (\S+) for',txt)]
    ve=[dur(x) for x in re.findall(r'VERIFICATION (\S+) for',txt)]
    cb=re.findall(r'Avg Combine Time per Attempt \(over total: (\d+)\): (\S+)',txt)
    r=re.findall(r'Party (\d+) - Avg Round ([123]) \w+ Time: (\S+)',txt)
    by=re.findall(r'Round ([123]): (\d+) bytes',txt)
    N=len(kg); assert N==len(ve)==len(cb) and len(r)==N*3*t,(N,len(ve),len(cb),len(r))
    its=[]
    for i in range(N):
        rr=[[0.0]*3 for _ in range(t)]
        for j in range(3*t):
            pp,rd,d=r[i*3*t+j]; rr[int(pp)][int(rd)-1]=dur(d)
        att=int(cb[i][0]); c=dur(cb[i][1]); ps=[sum(x) for x in rr]
        its.append(dict(keygen=kg[i],att=att,seq=att*(sum(ps)+c),crit=att*(max(ps)+c),mac=att*(ps[0]+c),cos=att*sum(ps[1:]),
                        ver=ve[i],byt=int(by[i*3*t][1])+int(by[i*3*t+1][1])+int(by[i*3*t+2][1])))
    return its
def sh(c): return subprocess.run(c,shell=True,capture_output=True,text=True).stdout
def sysinfo():
    b=sh('pmset -g batt'); pc=re.search(r'(\d+)%',b); src='AC' if 'AC Power' in b else 'Battery'
    lpm=re.search(r'lowpowermode\s+(\d)',sh('pmset -g')); th=sh('pmset -g therm')
    hot=0 if ('No thermal warning' in th and 'No performance warning' in th) else 1
    return src,(pc.group(1) if pc else ''),(lpm.group(1) if lpm else ''),hot,round(os.getloadavg()[0],2)
rng=random.Random(20261128)
plan=[]
for rep in range(1,main_reps+1):
    lv=LOADS[:]; rng.shuffle(lv)
    for load in lv:
        cells=MAIN+(REF if rep<=ref_reps else []); cells=cells[:]; rng.shuffle(cells)
        for c in cells: plan.append((rep,load,c))
runs_csv=f'{out}/runs.csv'
fields=['run_id','block','rep','config','t','n','p','load','iters','start','end','power_src','batt_pct','lowpower','thermal_warn','loadavg_before',
 'keygen_med_us','keygen_p95_us','sign_seq_mean_us','sign_seq_med_us','sign_seq_p95_us','sign_seq_p99_us','sign_crit_mean_us','sign_crit_med_us','sign_crit_p95_us','sign_crit_p99_us',
 'mac_mean_us','mac_med_us','mac_p95_us','mac_p99_us','cosigner_mean_us','cosigner_med_us','cosigner_p95_us','verify_med_us','verify_p95_us',
 'attempts_mean','attempts_p95','attempts_p99','attempts_max','p_first_attempt','bytes_per_attempt','wall_s']
done=set(); newfile=not os.path.exists(runs_csv)
if not newfile: done={r['run_id'] for r in csv.DictReader(open(runs_csv))}
fh=open(runs_csv,'a',newline=''); w=csv.DictWriter(fh,fieldnames=fields)
if newfile: w.writeheader()
itpath=f'{out}/iterations.csv.gz'; fresh=not os.path.exists(itpath)
itfile=gzip.open(itpath,'at')
if fresh: itfile.write('run_id,iter,keygen_us,attempts,sign_seq_us,sign_crit_us,mac_side_us,cosigner_side_us,verify_us,bytes_per_attempt\n')
loadprocs=[]; curload=None
def set_load(n):
    global loadprocs,curload
    for p in loadprocs:
        try: os.killpg(p.pid,signal.SIGKILL)
        except Exception: pass
    for p in loadprocs: p.wait()
    loadprocs=[subprocess.Popen(['/bin/bash','-c','while :; do :; done'],start_new_session=True) for _ in range(n)]
    curload=n; time.sleep(3 if n else 1)
total=len(plan); n_done=0; t0=time.time()
try:
    for idx,(rep,load,(t,n,p)) in enumerate(plan,1):
        rid=f'{block}-r{rep:02d}-{t}of{n}-p{p}-L{load}'
        if rid in done: continue
        if curload!=load: set_load(load)
        while sysinfo()[3]: time.sleep(30)          # thermal guard
        src,bp,lpm,hot,la=sysinfo()
        cmd=['./thbench','type=d',f'iter={iters}',f't={t}',f'n={n}',f'p={p}']
        s=datetime.datetime.now(); ts=time.time()
        res=subprocess.run(cmd,capture_output=True,text=True)
        wall=time.time()-ts; e=datetime.datetime.now()
        try: its=parse(res.stdout,t)
        except Exception as ex:
            print('PARSE FAIL',rid,ex,flush=True); continue
        if 'verification failed' in res.stdout: print('VERIFY FAIL',rid,flush=True)
        g=lambda k:[x[k] for x in its]
        kg,at,sq,cr,mc,cs,ve=g('keygen'),g('att'),g('seq'),g('crit'),g('mac'),g('cos'),g('ver')
        R=lambda v:round(v,2)
        w.writerow(dict(run_id=rid,block=block,rep=rep,config=f'{t}-of-{n}',t=t,n=n,p=p,load=load,iters=iters,start=s.isoformat(timespec='seconds'),end=e.isoformat(timespec='seconds'),
            power_src=src,batt_pct=bp,lowpower=lpm,thermal_warn=hot,loadavg_before=la,keygen_med_us=R(st.median(kg)),keygen_p95_us=R(pct(kg,95)),
            sign_seq_mean_us=R(st.mean(sq)),sign_seq_med_us=R(st.median(sq)),sign_seq_p95_us=R(pct(sq,95)),sign_seq_p99_us=R(pct(sq,99)),
            sign_crit_mean_us=R(st.mean(cr)),sign_crit_med_us=R(st.median(cr)),sign_crit_p95_us=R(pct(cr,95)),sign_crit_p99_us=R(pct(cr,99)),
            mac_mean_us=R(st.mean(mc)),mac_med_us=R(st.median(mc)),mac_p95_us=R(pct(mc,95)),mac_p99_us=R(pct(mc,99)),
            cosigner_mean_us=R(st.mean(cs)),cosigner_med_us=R(st.median(cs)),cosigner_p95_us=R(pct(cs,95)),
            verify_med_us=R(st.median(ve)),verify_p95_us=R(pct(ve,95)),attempts_mean=round(st.mean(at),3),attempts_p95=pct(at,95),attempts_p99=pct(at,99),attempts_max=max(at),
            p_first_attempt=round(at.count(1)/len(at),3),bytes_per_attempt=its[0]['byt'],wall_s=R(wall)))
        for i,x in enumerate(its): itfile.write(f"{rid},{i},{x['keygen']:.2f},{x['att']},{x['seq']:.2f},{x['crit']:.2f},{x['mac']:.2f},{x['cos']:.2f},{x['ver']:.2f},{x['byt']}\n")
        fh.flush(); itfile.flush(); n_done+=1
        if n_done%50==0: print(f'{block}: {idx}/{total} planned, {n_done} new, elapsed {(time.time()-t0)/60:.1f} min',flush=True)
finally:
    set_load(0); fh.close(); itfile.close()
print(f'{block}: FINISHED {total} planned runs in {(time.time()-t0)/60:.1f} min',flush=True)
