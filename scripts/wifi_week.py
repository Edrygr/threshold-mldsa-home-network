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

def login(net,route,alg,url,conn,n,seq):
    d=f'{D}/{net}/chunks'; f=f'{d}/{seq:05d}-login-{alg}-{route}.csv'; s=now()
    r=run_user(['./loginclient','-url',url,'-conn',conn,'-alg',alg,'-count',str(n),'-out',f],420)
    m=re.search(r'invalid logins: (\d+) of',r.stdout); inv=int(m.group(1)) if m else -1
    rows=sum(1 for _ in open(f))-1 if os.path.exists(f) else 0
    pm=sh('pmset -g batt'); lpm=re.search(r'lowpowermode\s+(\d)',sh('pmset -g'))
    with open(f'{D}/{net}/meta.csv','a',newline='') as mf:
        csv.writer(mf).writerow([seq,f'login-{alg}-{route}',44,n,s.isoformat(timespec='seconds'),now().isoformat(timespec='seconds'),rows,inv,r.returncode,round(os.getloadavg()[0],2),'AC' if 'AC Power' in pm else 'Battery',lpm.group(1) if lpm else '?',iface(),used()])
    ok=r.returncode==0 and inv==0 and rows==n
    if not ok: open(f'{d}/FAIL-{seq:05d}-login-{alg}-{route}.log','w').write(r.stdout[-4000:]+r.stderr[-4000:])
    return ok,rows
def publish(msg):
    uid=sh('id -u USER').strip(); sock=sh(f'launchctl asuser {uid} launchctl getenv SSH_AUTH_SOCK').strip()
    try:
        r=subprocess.run(AS+['env',f'SSH_AUTH_SOCK={sock}','PATH=/opt/homebrew/bin:/usr/bin:/bin','nice',PY,f'{R}/publish.py',msg],capture_output=True,text=True,timeout=600)
        log('publish rc',r.returncode,r.stdout.strip()[-300:],r.stderr.strip()[-300:])
    except subprocess.TimeoutExpired: log('publish timeout')
def last_seq(d):
    try: return max(int(x['seq']) for x in csv.DictReader(open(f'{d}/meta.csv')))
    except (OSError,ValueError): return 0
ROUTES=[('b-open',B,'open'),('c-open',C,'open'),('b-new',B,'new'),('c-new',C,'new')]
def cell_session(net,deadline,start_bytes,label):
    """Signing + login cycles while the phone (en7) is the default route."""
    os.makedirs(f'{D}/{net}/chunks',exist_ok=True); os.makedirs(f'{D}/{net}/connprobe',exist_ok=True); u(f'{D}/{net}')
    seq=last_seq(f'{D}/{net}'); cycle=0; bad=0; margin=dt.timedelta(minutes=10)
    while now()<deadline-margin and iface()=='en7' and not stop() and used()-start_bytes<3e9 and bad<20:
        cycle+=1
        plan=[('sign',rt,44,u_,c) for rt,u_,c in ROUTES]*4+[('sign',rt,p,u_,c) for p in (65,87) for rt,u_,c in ROUTES[:2]]
        plan+=[('login',rt,a,u_,c) for a in ('mldsa','ecdsa') for rt,u_,c in ROUTES]*2
        random.Random(3215+cycle+seq).shuffle(plan)
        for kind,rt,x,url,conn in plan:
            if now()>=deadline-margin or iface()!='en7' or stop(): break
            seq+=1
            ok,_=chunk(net,rt,x,url,conn,25,seq) if kind=='sign' else login(net,rt,x,url,conn,25,seq)
            bad=0 if ok else bad+1
            if not ok: time.sleep(30)
        log(label,'cycle',cycle,'chunks',seq,'MB',round((used()-start_bytes)/1e6))
    if iface()=='en7' and now()<deadline and not stop():
        log('connprobe'); r=run_user([PY,'-u','connprobe.py',f'{D}/{net}/connprobe','60','6'],max(60,int((deadline-now()).total_seconds())))
        open(f'{D}/{net}/connprobe.log','w').write(r.stdout+r.stderr); netq(f'{D}/{net}/nq-end.txt')
    log(label,'end, MB',round((used()-start_bytes)/1e6),'iface',iface()); u(D)


# ---- week runner: home Wi-Fi sessions Wed 16 - Sat 19 Dec at 03, 09, 15 and 21 h. Stop: touch raw-net/week/STOP
D=f'{R}/raw-net/week'; os.makedirs(D,exist_ok=True); u(D)
def stop(): return os.path.exists(f'{D}/STOP')
def home(): return 'gateway: HOME_GATEWAY' in sh('route -n get default')
slots=[dt.datetime(2026,12,d,h) for d in (16,17,18,19) for h in (3,9,15,21)]
routes={'lan':(L,'open'),'b-open':(B,'open'),'c-open':(C,'open'),'b-new':(B,'new'),'c-new':(C,'new')}
caf=subprocess.Popen(['caffeinate','-i','-s','-w',str(os.getpid())])
for k,t in enumerate(slots):
    if now()>t+dt.timedelta(minutes=30): continue
    log('next slot',t)
    while now()<t and not stop(): time.sleep(60)
    if stop(): break
    if 'status: active' in sh('ifconfig en7'): log('phone connected: slot skipped',t); continue
    if sh('pgrep -x "netclient-mac|loginclient"').strip(): log('another measurement running: slot skipped',t); continue
    if t.day==16 and t.hour<7 and 'phase wifi end' not in open(f'{R}/raw-net/night-20261215/night.log').read(): log('tonight Wi-Fi run still going: slot skipped',t); continue
    if not home(): sh('networksetup -setairportpower en0 off; sleep 3; networksetup -setairportpower en0 on'); time.sleep(30)
    if not home(): log('not on home network: slot skipped',t); continue
    net=f'slot-{t:%Y%m%d-%H}'; os.makedirs(f'{D}/{net}/chunks',exist_ok=True); u(f'{D}/{net}')
    sh('pmset -c lowpowermode 1')
    try:
        netq(f'{D}/{net}/nq-start.txt')
        plan=[(None,r) for r in routes]*10+[(a,r) for a in ('mldsa','ecdsa') for r in routes]*2
        random.Random(9000+k).shuffle(plan); seq=last_seq(f'{D}/{net}'); bad=0
        for alg,rt in plan:
            if now()>t+dt.timedelta(minutes=150) or stop() or bad>=20 or not home(): break
            url,conn=routes[rt]; seq+=1
            ok,_=login(net,rt,alg,url,conn,50,seq) if alg else chunk(net,rt,44,url,conn,50,seq)
            bad=0 if ok else bad+1
            if not ok: time.sleep(30)
        netq(f'{D}/{net}/nq-end.txt'); log('slot done',t,'chunks',seq)
    finally:
        sh('pmset -c lowpowermode 0'); u(D)
    publish(f'data: home Wi-Fi session {t:%Y-%m-%d %H}h')
log('week runner finished; AC lowpowermode',sh('pmset -g | grep lowpowermode').strip())
