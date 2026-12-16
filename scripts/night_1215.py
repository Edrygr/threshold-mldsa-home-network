#!/usr/bin/env python3
"""Night run 2026-12-15. Runs as root (network/power switching); every measurement runs as user USER.
Phase 1: phone (iPhone USB, en7) until 21:50: cfsweep idle1, then shuffled cycles of signing, then connprobe.
Phase 2: home Wi-Fi from 22:00 until 5000 signatures per route or 07:00. No VM changes. Stop: touch <out>/STOP."""
import csv, datetime as dt, os, random, re, subprocess, time, hashlib
R='$HOME/research/threshold-mldsa/bench-results'; D=f'{R}/raw-net/night-20261215'; os.chdir(R)
PY='python3'; AS=['sudo','-u','USER','-H']
B='wss://cosigner-cf.example.com'; C='wss://cosigner.example.com'; L='ws://COSIGNER_HOST:8787'
now=dt.datetime.now
t_cell=now().replace(hour=21,minute=50,second=0); t_wifi=now().replace(hour=22,minute=0,second=0)
t_end=(now()+dt.timedelta(days=1)).replace(hour=7,minute=0,second=0)
def sh(c,t=60):
    try: return subprocess.run(c,shell=True,capture_output=True,text=True,timeout=t).stdout
    except subprocess.TimeoutExpired: return ''
def log(*a): print(now().strftime('%F %T'),*a,flush=True)
def iface(): m=re.search(r'interface:\s*(\S+)',sh('route -n get default')); return m.group(1) if m else ''
def used():
    v=sh("netstat -ibn -I en7 | awk 'NR==2{print $7+$10}'").strip(); return int(float(v)) if v else 0
def stop(): return os.path.exists(f'{D}/STOP')
def run_user(cmd,t):
    try: return subprocess.run(AS+cmd,capture_output=True,text=True,timeout=t)
    except subprocess.TimeoutExpired: return subprocess.CompletedProcess(cmd,124,'','timeout')
u=lambda p:subprocess.run(['chown','-R','USER:staff',p])
def chunk(net,route,p,url,conn,n,seq):
    d=f'{D}/{net}/chunks'; f=f'{d}/{seq:05d}-p{p}-{route}.csv'
    s=now(); r=run_user(['./netclient-mac','-mode','sign','-url',url,'-conn',conn,'-p',str(p),'-count',str(n),'-warmup','1','-out',f],420)
    m=re.search(r'invalid signatures: (\d+) of',r.stdout); inv=int(m.group(1)) if m else -1
    rows=sum(1 for _ in open(f))-1 if os.path.exists(f) else 0
    pm=sh('pmset -g batt'); lpm=re.search(r'lowpowermode\s+(\d)',sh('pmset -g'))
    new=not os.path.exists(f'{D}/{net}/meta.csv')
    with open(f'{D}/{net}/meta.csv','a',newline='') as mf:
        w=csv.writer(mf)
        if new: w.writerow(['seq','route','p','n','start','end','rows','invalid','rc','load1','power','lowpower','iface','en7_bytes'])
        w.writerow([seq,route,p,n,s.isoformat(timespec='seconds'),now().isoformat(timespec='seconds'),rows,inv,r.returncode,round(os.getloadavg()[0],2),'AC' if 'AC Power' in pm else 'Battery',lpm.group(1) if lpm else '?',iface(),used()])
    ok=r.returncode==0 and inv==0 and rows==n
    if not ok: open(f'{d}/FAIL-{seq:05d}-p{p}-{route}.log','w').write(r.stdout[-4000:]+r.stderr[-4000:])
    return ok,rows
def netq(name): 
    open(name,'w').write('# '+now().isoformat()+'\n'+sh('networkQuality -v -M 12',60))
for x in ('cell/chunks','wifi/chunks','cell/connprobe'): os.makedirs(f'{D}/{x}',exist_ok=True)
with open(f'{D}/binaries.sha256','w') as h:
    for b in ('netclient-mac','netclient-t'): h.write(hashlib.sha256(open(b,'rb').read()).hexdigest()+'  '+b+'\n')
u(D)
caf=subprocess.Popen(['caffeinate','-i','-s','-w',str(os.getpid())])
try:
    log('phase cell start, en7 bytes',used()); start_bytes=used()
    if iface()=='en7':
        netq(f'{D}/cell/nq-start.txt')
        log('cfsweep idle1'); r=run_user(['timeout' if os.path.exists('/usr/bin/timeout') else '/usr/bin/env',*(['2400'] if os.path.exists('/usr/bin/timeout') else []),PY,'-u','sweep_cf.py','night1215-usb-idle1','25','4','1.0'],2500)
        open(f'{D}/cell/cfsweep.log','w').write(r.stdout+r.stderr); log('cfsweep rc',r.returncode,'en7 bytes',used()-start_bytes)
    seq=0; cycle=0; bad=0
    while now()<t_cell-dt.timedelta(minutes=8) and iface()=='en7' and not stop() and used()-start_bytes<3e9 and bad<20:
        cycle+=1
        plan=[('b-open',44,B,'open'),('c-open',44,C,'open'),('b-new',44,B,'new'),('c-new',44,C,'new')]*4+[(rt,p,url,'open') for p in (65,87) for rt,url in (('b-open',B),('c-open',C))]
        random.Random(1215+cycle).shuffle(plan)
        for rt,p,url,conn in plan:
            if now()>=t_cell-dt.timedelta(minutes=8) or iface()!='en7' or stop(): break
            seq+=1; ok,_=chunk('cell',rt,p,url,conn,25,seq); bad=0 if ok else bad+1
            if not ok: time.sleep(30)
        log('cell cycle',cycle,'chunks',seq,'MB',round((used()-start_bytes)/1e6))
    if iface()=='en7' and now()<t_cell and not stop():
        log('connprobe'); r=run_user([PY,'-u','connprobe.py',f'{D}/cell/connprobe','60','6'],max(60,int((t_cell-now()).total_seconds())))
        open(f'{D}/cell/connprobe.log','w').write(r.stdout+r.stderr); netq(f'{D}/cell/nq-end.txt')
    log('phase cell end, MB',round((used()-start_bytes)/1e6),'iface',iface()); u(D)
    # switch to home Wi-Fi
    sh('networksetup -setairportpower en0 on'); time.sleep(20); log('wifi on, iface',iface())
    while now()<t_wifi and not stop(): time.sleep(30)
    for i in range(20):
        if iface()=='en0' and 'gateway: HOME_GATEWAY' in sh('route -n get default'): break
        sh('networksetup -setairportpower en0 off; sleep 3; networksetup -setairportpower en0 on'); time.sleep(60)
    if 'gateway: HOME_GATEWAY' not in sh('route -n get default'): raise SystemExit('not on home network: Wi-Fi phase not run')
    netq(f'{D}/wifi/nq-start.txt')
    routes={'lan':(L,'open'),'b-open':(B,'open'),'c-open':(C,'open'),'b-new':(B,'new'),'c-new':(C,'new')}
    done={k:0 for k in routes}; seq=0; bad=0; cycle=0
    while now()<t_end and min(done.values())<5000 and not stop() and bad<20:
        cycle+=1; plan=list(routes)*4; random.Random(2215+cycle).shuffle(plan)
        for rt in plan:
            if now()>=t_end or stop(): break
            if 'gateway: HOME_GATEWAY' not in sh('route -n get default'): time.sleep(60); bad+=1; continue
            url,conn=routes[rt]; seq+=1; ok,rows=chunk('wifi',rt,44,url,conn,50,seq); bad=0 if ok else bad+1
            if ok: done[rt]+=rows
            else: time.sleep(30)
        log('wifi cycle',cycle,done)
    netq(f'{D}/wifi/nq-end.txt'); log('phase wifi end',done)
finally:
    sh('pmset -c lowpowermode 0'); log('restored AC lowpowermode=0; Wi-Fi left ON (originally off)'); u(D)
