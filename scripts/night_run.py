#!/usr/bin/env python3
"""Night job (run by cron, hourly 01:30-04:30 local). Launches the network campaign ONLY if the connection is good.
Gates (all must hold, checked twice 3 min apart): wired default route, Mac on AC power with Low Power Mode off, Mac IP allowed by the VM
firewall, VM services active, tunnel healthy; and quality: download >= 50 Mbit/s, TCP upload >= 8 Mbit/s (curl to speed.cloudflare.com),
Cloudflare echo median <= 45 ms (32 B) and <= 50 ms (5888 B), LAN echo median (32 B) <= 2 ms.
If they pass: pilot (record only) -> suspend VM OTHER_VM_ID (only if it is running) -> campaign (3 1000 25 12) with a hard timeout -> ALWAYS resume OTHER_VM_ID.
Options: --dry-run (checks only), --now (ignore the 01:00-05:00 window)."""
import os, sys, re, csv, json, time, fcntl, signal, datetime, subprocess, statistics as st
os.environ['PATH']='/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin'
import glob
def find_agent():
    c=[os.environ.get('SSH_AUTH_SOCK','')]+glob.glob('/var/run/com.apple.launchd.*/Listeners')
    for p in c:
        if p and os.path.exists(p) and subprocess.run(['ssh-add','-l'],env={**os.environ,'SSH_AUTH_SOCK':p},capture_output=True).returncode==0: return p
    return None
_ag=find_agent()
if _ag: os.environ['SSH_AUTH_SOCK']=_ag
BASE=os.path.expanduser('~/research/threshold-mldsa/bench-results'); os.chdir(BASE)
DRY='--dry-run' in sys.argv; NOW='--now' in sys.argv
TH=dict(down=50.0,up=8.0,cf32=45.0,cf5888=50.0,lan32=2.0)
MAXRUN=4.5*3600
STATE='raw-net/night/state.json'; LOGF=f"raw-net/night/night-{datetime.date.today()}.log"
O=['-q','-o','BatchMode=yes','-o','IdentitiesOnly=yes','-i',os.path.expanduser('~/.ssh/proxmox'),'-o','ConnectTimeout=15']
def log(*a):
    s=datetime.datetime.now().strftime('%F %T')+' '+' '.join(str(x) for x in a); print(s,flush=True); open(LOGF,'a').write(s+'\n')
def sh(c,t=120):
    try: return subprocess.run(c,shell=True,capture_output=True,text=True,timeout=t).stdout
    except subprocess.TimeoutExpired: return ''
def vm(cmd,t=60): return subprocess.run(['ssh',*O,'-o','ProxyJump=HYPERVISOR','USER@COSIGNER_HOST',cmd],capture_output=True,text=True,timeout=t).stdout
def HYPERVISOR(cmd,t=60): return subprocess.run(['ssh',*O,'HYPERVISOR',cmd],capture_output=True,text=True,timeout=t).stdout
def remove_cron():
    """Unload and delete the launchd job that runs this script (success or last window)."""
    uid=os.getuid(); lab='com.example.mldsa-night'; pl=os.path.expanduser(f'~/Library/LaunchAgents/{lab}.plist')
    subprocess.run(['launchctl','bootout',f'gui/{uid}/{lab}'],capture_output=True)
    if os.path.exists(pl): os.remove(pl)
    log('launchd job',lab,'removed')
lock=open('raw-net/night/.lock','w')
try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except OSError: print('another night run is active, exiting'); sys.exit(0)
if os.path.exists(STATE) and json.load(open(STATE)).get('done') and not DRY: log('already done, nothing to do'); remove_cron(); sys.exit(0)
hour=datetime.datetime.now().hour
if not NOW and not (1<=hour<5): log('outside the 01:00-05:00 window, exiting'); sys.exit(0)
last_window=(hour==4)
log('=== night run start',('(dry run)' if DRY else ''),'=== ssh-agent socket:','found' if _ag else 'NOT FOUND (the VM/Proxmox will be unreachable)')

def hard_gates():
    problems=[]
    dev=(re.search(r'interface:\s*(\S+)',sh('route -n get default')) or [0,''])[1]
    pn=re.search(r'Hardware Port: (.*)\nDevice: '+re.escape(dev)+r'\b',sh('networksetup -listallhardwareports'))
    name=pn.group(1) if pn else '?'
    if not dev or 'wi-fi' in name.lower(): problems.append(f'default route {dev} ({name}) is not wired')
    b=sh('pmset -g batt'); 
    if 'AC Power' not in b: problems.append('Mac not on AC power')
    if re.search(r'lowpowermode\s+1',sh('pmset -g')): problems.append('Low Power Mode is on')
    ip=sh(f'ipconfig getifaddr {dev}').strip()
    rule=vm('sudo ufw status | grep 8787/tcp')
    if ip not in rule: problems.append(f'Mac IP {ip} is not allowed by the VM firewall ({rule.strip()!r})')
    act=vm('systemctl is-active mldsa-cosigner mldsa-cosigner-lan cloudflared').split()
    if act!=['active']*3: problems.append(f'VM services not all active: {act}')
    tok=open(os.path.expanduser('~/.mldsa-lab-token')).read().strip()
    code=sh(f'curl -4 -s -m 15 -o /dev/null -w "%{{http_code}}" -H "Authorization: Bearer {tok}" https://cosigner.example.com/healthz').strip()
    if code!='200': problems.append(f'tunnel health check returned {code}')
    return problems,dev
def echo_median(url,sizes,count=30):
    f='/tmp/night-echo.csv'; 
    subprocess.run(['./netclient-mac','-mode','echo','-url',url,'-conn','open','-sizes',sizes,'-count',str(count),'-warmup','3','-out',f],capture_output=True,timeout=300)
    d={}
    try:
        for r in csv.DictReader(open(f)): d.setdefault(int(r['size']),[]).append(float(r['rtt_us'])/1000)
    except Exception: return {}
    return {k:st.median(v) for k,v in d.items()}
def quality():
    r={}
    o=sh('curl -4 -sS -m 40 -o /dev/null -w "%{speed_download}" "https://speed.cloudflare.com/__down?bytes=25000000"',60).strip()
    r['down']=float(o)*8/1e6 if o else 0.0
    open('/tmp/night-up.bin','wb').write(b'\0'*2000000)
    o=sh('curl -4 -sS -m 30 -o /dev/null -w "%{speed_upload}" --data-binary @/tmp/night-up.bin "https://speed.cloudflare.com/__up"',45).strip()
    r['up']=float(o)*8/1e6 if o else 0.0
    c=echo_median('wss://cosigner.example.com','32,5888'); r['cf32']=c.get(32,1e9); r['cf5888']=c.get(5888,1e9)
    l=echo_median('ws://COSIGNER_HOST:8787','32'); r['lan32']=l.get(32,1e9)
    ok=r['down']>=TH['down'] and r['up']>=TH['up'] and r['cf32']<=TH['cf32'] and r['cf5888']<=TH['cf5888'] and r['lan32']<=TH['lan32']
    return ok,r

probs,dev=hard_gates()
if probs:
    log('HARD GATES FAILED:',probs); 
    if last_window and not DRY: remove_cron()
    sys.exit(1)
log('hard gates ok (wired interface',dev,', AC power, firewall, services, tunnel)')
for i in (1,2):
    ok,r=quality(); log(f'quality check {i}:',{k:round(v,1) for k,v in r.items()},'thresholds',TH,'->','PASS' if ok else 'FAIL')
    if not ok:
        log('connection is not good enough; not launching.'+(' Last window: giving up.' if last_window else ' Will retry at the next hour.'))
        if last_window and not DRY: remove_cron()
        sys.exit(2)
    if i==1: time.sleep(180)
if DRY: log('DRY RUN: all checks passed, would launch now'); sys.exit(0)

suspended=False
def resume():
    global suspended
    if suspended:
        log('resuming VM OTHER_VM_ID:',HYPERVISOR('qm resume OTHER_VM_ID 2>&1; qm status OTHER_VM_ID --verbose | grep qmpstatus').strip()); suspended=False
for s in (signal.SIGTERM,signal.SIGINT): signal.signal(s,lambda *a:(_ for _ in ()).throw(KeyboardInterrupt()))
camp=None
try:
    log('pilot (record only)'); subprocess.run([sys.executable,'pilot.py'],env={**os.environ,'PILOT_OUT':'raw-net/night/pilot'},capture_output=True,timeout=900)
    if 'qmpstatus: running' in HYPERVISOR('qm status OTHER_VM_ID --verbose'):
        log('suspending VM OTHER_VM_ID other-vm:',HYPERVISOR('qm suspend OTHER_VM_ID 2>&1; sleep 2; qm status OTHER_VM_ID --verbose | grep qmpstatus').strip()); suspended=True
    else: log('VM OTHER_VM_ID was not running; leaving it as is')
    log('launching campaign: caffeinate -i',sys.executable,'-u campaign.py 3 1000 25 12')
    camp=subprocess.Popen(['caffeinate','-i',sys.executable,'-u','campaign.py','3','1000','25','12'],stdout=open('raw-net/camp.log','a'),stderr=subprocess.STDOUT,start_new_session=True)
    t0=time.time()
    while camp.poll() is None and time.time()-t0<MAXRUN: time.sleep(30)
    if camp.poll() is None: log('timeout reached, stopping the campaign'); os.killpg(camp.pid,signal.SIGTERM); camp.wait(60)
    log('campaign process ended, exit code',camp.returncode)
    json.dump({'done':camp.returncode==0,'finished':datetime.datetime.now().isoformat(timespec='seconds'),'exit':camp.returncode},open(STATE,'w'))
finally:
    if camp and camp.poll() is None:
        try: os.killpg(camp.pid,signal.SIGTERM)
        except Exception: pass
    resume()
    if os.path.exists(STATE) and json.load(open(STATE)).get('done'): remove_cron()
log('=== night run end ===')
