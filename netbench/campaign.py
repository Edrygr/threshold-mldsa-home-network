#!/usr/bin/env python3
"""Network campaign: ML-DSA-44/65/87 x {lan, cf-open, cf-new}, IPv4 forced, 2-of-2, Mac = party 0, VM = cosigner.
Usage: campaign.py <runs> <sigs_per_config_per_run> <chunk> <probe_every>   (env CAMP_OUT = output dir)
Design: in every run each of the 9 configurations is split into chunks of <chunk> signatures; ALL chunks of the run
(9 x sigs/chunk) are shuffled into one random order (seed 1000+run), so scenarios are interleaved. Between chunks (never
during one) an echo probe at the real round sizes (32/5888/4608 B) is taken every <probe_every> chunks on the LAN and
Cloudflare paths. Host (Proxmox) and VM CPU are logged every 5 s by read-only SSH loops. Resumable."""
import subprocess, os, sys, csv, random, time, datetime, re, signal
RUNS,PER,CHUNK,PROBE_EVERY=map(int,sys.argv[1:5])
OUT=os.environ.get('CAMP_OUT','raw-net/camp'); os.makedirs(OUT+'/chunks',exist_ok=True); os.makedirs(OUT+'/probes',exist_ok=True)
# Required environment: COSIGNER_LAN_URL (e.g. ws://COSIGNER_HOST:8787), COSIGNER_CF_URL (e.g. wss://cosigner.example.com),
# COSIGNER_SSH (user@host of the co-signer, read-only checks), HOST_SSH (user@host of the virtualization host, read-only CPU log),
# SSH_KEY, and optionally COSIGNER_JUMP / HOST_JUMP (ProxyJump), EXPECT_MAC_IP.
E_=os.environ
SC={'lan':(E_['COSIGNER_LAN_URL'],'open'),'cf-open':(E_['COSIGNER_CF_URL'],'open'),'cf-new':(E_['COSIGNER_CF_URL'],'new')}
PS=[44,65,87]; MAC_IP=E_.get('EXPECT_MAC_IP','')
O=['-q','-o','BatchMode=yes','-o','IdentitiesOnly=yes','-i',os.path.expanduser(E_['SSH_KEY'])]
HOST_CMD='''while :; do echo "T $(date +%s.%N)"; head -1 /proc/stat; cat /proc/loadavg; for f in /run/qemu-server/*.pid; do id=$(basename $f .pid); p=$(cat $f 2>/dev/null) && [ -r /proc/$p/stat ] && echo "V $id $(awk '{print $14+$15}' /proc/$p/stat)"; done; sleep 5; done'''
VM_CMD='''while :; do echo "T $(date +%s.%N)"; head -1 /proc/stat; cat /proc/loadavg; for u in cosigner cloudflared; do for p in $(pgrep -x $u); do echo "P $u $p $(awk '{print $14+$15}' /proc/$p/stat)"; done; done; sleep 5; done'''
def sh(c): return subprocess.run(c,shell=True,capture_output=True,text=True).stdout
def macstate():
    b=sh('pmset -g batt'); lpm=re.search(r'lowpowermode\s+(\d)',sh('pmset -g'))
    return ('AC' if 'AC Power' in b else 'Battery'), (lpm.group(1) if lpm else '?')
def default_iface():
    return (re.search(r'interface:\s*(\S+)',sh('route -n get default')) or [None,''])[1]
def port_name(dev):
    m=re.search(r'Hardware Port: (.*)\nDevice: '+re.escape(dev)+r'\b',sh('networksetup -listallhardwareports'))
    return m.group(1) if m else '?'
def netcheck():
    """Abort unless the default route is a wired interface, and the Mac IP equals the IP allowed by the VM firewall."""
    dev=default_iface(); name=port_name(dev)
    if 'wi-fi' in name.lower() or 'airport' in name.lower():
        if not os.environ.get('ALLOW_WIFI'): raise SystemExit(f'Default route is {dev} ({name}) = Wi-Fi: this campaign must run over a cable. Aborting.')
    ip=sh(f'ipconfig getifaddr {dev}').strip()
    r=subprocess.run(['ssh',*O,*(['-o','ProxyJump='+E_['COSIGNER_JUMP']] if E_.get('COSIGNER_JUMP') else []),E_['COSIGNER_SSH'],'sudo ufw status | grep -E "8787/tcp"'],capture_output=True,text=True).stdout
    if ip not in r: raise SystemExit(f'Mac IP {ip} ({dev}) is not allowed for port 8787 by the VM firewall ({r.strip()!r}). Aborting.')
    return dev,name
loggers=[]
def start_loggers():
    for name,args in (('host-cpu.log',['ssh',*O,*(['-o','ProxyJump='+E_['HOST_JUMP']] if E_.get('HOST_JUMP') else []),E_['HOST_SSH'],HOST_CMD]),('vm-cpu.log',['ssh',*O,*(['-o','ProxyJump='+E_['COSIGNER_JUMP']] if E_.get('COSIGNER_JUMP') else []),E_['COSIGNER_SSH'],VM_CMD])):
        loggers.append(subprocess.Popen(args,stdout=open(f'{OUT}/{name}','a'),stderr=subprocess.DEVNULL))
def stop_loggers():
    for p in loggers:
        try: p.terminate()
        except Exception: pass
def probe(seq):
    for sc in ('lan','cf-open'):
        url,conn=SC[sc]; f=f'{OUT}/probes/probe-{seq:05d}-{sc}.csv'
        subprocess.run(['./netclient-mac','-mode','echo','-url',url,'-conn',conn,'-sizes','32,5888,4608','-count','15','-warmup','2','-out',f],capture_output=True)
meta_path=f'{OUT}/meta.csv'; new=not os.path.exists(meta_path)
mf=open(meta_path,'a',newline=''); mw=csv.writer(mf)
if new: mw.writerow(['seq','run','p','scenario','chunk','start','end','rows','invalid','rc','attempts_try','mac_load1','power','lowpower','iface'])
netcheck(); start_loggers(); signal.signal(signal.SIGTERM,lambda *a:(_ for _ in ()).throw(KeyboardInterrupt()))
t0=time.time(); consecutive_fail=0; seq=0; total=RUNS*len(PS)*len(SC)*(PER//CHUNK)
try:
    for run in range(1,RUNS+1):
        plan=[(p,sc,k) for p in PS for sc in SC for k in range(PER//CHUNK)]
        random.Random(1000+run).shuffle(plan)
        for p,sc,k in plan:
            seq+=1
            f=f'{OUT}/chunks/r{run}-p{p}-{sc}-c{k:02d}.csv'
            if os.path.exists(f) and sum(1 for _ in open(f))==CHUNK+1: continue
            if seq%PROBE_EVERY==1 or seq==1: netcheck(); probe(seq)
            url,conn=SC[sc]; ok=False
            for tryn in (1,2):
                s=datetime.datetime.now(); load=os.getloadavg()[0]; pw=macstate()+(default_iface(),)
                r=subprocess.run(['./netclient-mac','-mode','sign','-url',url,'-conn',conn,'-p',str(p),'-count',str(CHUNK),'-warmup','1','-out',f],capture_output=True,text=True)
                m=re.search(r'invalid signatures: (\d+) of',r.stdout); inv=int(m.group(1)) if m else -1
                rows=sum(1 for _ in open(f))-1 if os.path.exists(f) else 0
                mw.writerow([seq,run,p,sc,k,s.isoformat(timespec='seconds'),datetime.datetime.now().isoformat(timespec='seconds'),rows,inv,r.returncode,tryn,round(load,2),*pw]); mf.flush()
                if r.returncode==0 and inv==0 and rows==CHUNK: ok=True; break
                open(f'{OUT}/chunks/FAIL-r{run}-p{p}-{sc}-c{k:02d}-try{tryn}.log','w').write(r.stdout+r.stderr)
                if os.path.exists(f): os.remove(f)
            consecutive_fail=0 if ok else consecutive_fail+1
            if consecutive_fail>=5: raise SystemExit('5 consecutive chunk failures: aborting')
            if seq%20==0: print(f'{OUT}: {seq}/{total} chunks, elapsed {(time.time()-t0)/60:.1f} min',flush=True)
finally:
    stop_loggers(); mf.close()
print(f'{OUT}: FINISHED {seq}/{total} chunks in {(time.time()-t0)/60:.1f} min',flush=True)
