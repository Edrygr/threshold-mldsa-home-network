#!/usr/bin/env python3
"""Pause the running Wi-Fi campaign BETWEEN blocks, record networkQuality -v, Wi-Fi state and an echo series, then resume.
SIGSTOP goes only to the campaign python process: the netclient child that is measuring finishes its block untouched,
and nothing else starts. We wait until no netclient-mac process exists, so nothing is measuring during our tests.
Usage: pause_record.py <label>"""
import subprocess, os, sys, time, signal, datetime, re
label=sys.argv[1]; W=os.environ.get('REC_DIR','raw-net/nginx-routes/records'); ts=lambda: datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
def sh(c,t=180): return subprocess.run(c,shell=True,capture_output=True,text=True,timeout=t).stdout
def campaign_pid():
    for l in sh('ps -axo pid=,comm=,args=').splitlines():
        p=l.split(None,2)
        if len(p)==3 and os.path.basename(p[2].split()[0]).lower().startswith('python') and 'campaign_nginx.py' in p[2]: return int(p[0])
pid=campaign_pid()
if not pid and label not in ('start','end'): raise SystemExit('campaign python process not found')
t0=time.time(); stamp=ts()
def resume(*a):
    try: pid and os.kill(pid,signal.SIGCONT)
    except Exception: pass
    open(f'{W}/pauses.csv','a').write(f'{label},{datetime.datetime.fromtimestamp(t0).isoformat()},{datetime.datetime.now().isoformat()}\n')
for s in (signal.SIGTERM,signal.SIGINT): signal.signal(s,lambda *a:(resume(),sys.exit(1)))
if not os.path.exists(f'{W}/pauses.csv'): open(f'{W}/pauses.csv','w').write('label,pause_start,pause_end\n')
for d in ('wifi','network-quality','echo-series','state'): os.makedirs(f'{W}/{d}',exist_ok=True)
try:
    if pid: os.kill(pid,signal.SIGSTOP)
    while subprocess.run(['pgrep','-x','netclient-mac'],capture_output=True).returncode==0:
        if time.time()-t0>150: raise SystemExit('measuring child did not finish in 150 s')
        time.sleep(0.5)
    idle=datetime.datetime.now().isoformat(); print('idle at',idle)
    wf=sh('system_profiler SPAirPortDataType',60)
    open(f'{W}/wifi/wifi-{label}-{stamp}.txt','w').write(f'# {idle} label={label}\n'+wf)
    nq=sh('networkQuality -v -M 15',120)
    open(f'{W}/network-quality/nq-{label}-{ts()}.txt','w').write(f'# {datetime.datetime.now().isoformat()} label={label} (campaign paused, nothing else measuring)\n'+nq)
    sh('mkdir -p %s/state %s/wifi %s/network-quality %s/echo-series'%(W,W,W,W))
    st=sh('date; uptime; pmset -g batt; pmset -g therm; route -n get default; networksetup -getinfo Wi-Fi | head -4; ifconfig en0 | head -8; ping -c 20 -i 0.2 $(route -n get default | awk "/gateway/{print \\$2}") | tail -4; pgrep -fl "Dropbox|Backblaze|Time Machine|backupd|Photos|iCloud" | head',60)
    open(f'{W}/state/state-{label}-{stamp}.txt','w').write(st)
    for sc,url,conn in (('lan','ws://COSIGNER_HOST:8787','open'),('b-open','wss://cosigner-cf.example.com','open'),('c-open','wss://cosigner.example.com','open')):
        subprocess.run(['./netclient-mac','-mode','echo','-url',url,'-conn',conn,'-sizes','32,6144,16384','-count','30','-warmup','2','-out',f'{W}/echo-series/echo-{label}-{stamp}-{sc}.csv'],capture_output=True)
    wf2=sh('system_profiler SPAirPortDataType',60)
    open(f'{W}/wifi/wifi-{label}-{stamp}-after.txt','w').write(wf2)
finally:
    resume()
print('resumed; paused %.0f s'%(time.time()-t0))
