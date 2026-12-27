#!/usr/bin/env python3
"""Network-emulation campaign (J07-J09, started 2026-12-27): the Mac signs against the home cosigner VM over the LAN route while the VM
adds a controlled delay / rate limit / loss to TCP port 8787 only (tc netem, see netem.sh; temporary, dead-man reset, authorised by the user 2026-12-26).
Cells: RTT added {5,20,50,100,200} ms x rate {1,5,25,100} Mbit/s (open connection); loss {0.5,1,3}%/direction at 50 ms / 25 Mbit/s;
new-connection-per-signature at 5/50/200 ms / 25 Mbit/s; unshaped LAN reference (open + new). Every cell x 3 repetitions x 2,000 p44 signatures
(4 blocks of 500), all repetitions in one randomised order (seed 2712). Runs as root (power setting); measurements run as the normal user.
Resumable (state.json). Stop: touch raw-net/netem/STOP. Data: raw-net/netem/{chunks,meta.csv,logs,netem_metrics.csv}."""
import csv, datetime as dt, json, os, random, re, subprocess, time
R = '$HOME/research/threshold-mldsa/bench-results'; D = f'{R}/raw-net/netem'; os.chdir(R)
PY = 'python3'; AS = ['sudo', '-u', 'USER', '-H']
VM = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-o', 'IdentitiesOnly=yes', '-i', '$HOME/.ssh/proxmox', '-o', 'ProxyJump=HYPERVISOR', 'USER@COSIGNER_HOST']
URL = 'ws://COSIGNER_HOST:8787'; BLOCK = 500; BLOCKS = 4; REPS = 3
now = dt.datetime.now
def sh(c, t=90):
    try: return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t).stdout
    except subprocess.TimeoutExpired: return ''
def log(*a): print(now().strftime('%F %T'), *a, flush=True)
def u(p): subprocess.run(['chown', '-R', 'USER:staff', p])
def run_user(cmd, t):
    try: return subprocess.run(AS + cmd, capture_output=True, text=True, timeout=t)
    except subprocess.TimeoutExpired: return subprocess.CompletedProcess(cmd, 124, '', 'timeout')
def vm(cmd, t=60): return run_user(VM + [cmd], t)
def ac(): return 'AC Power' in sh('pmset -g batt')
def home(): return 'gateway: HOME_GATEWAY' in sh('route -n get default')
def num(rx, s): m = re.search(rx, s); return m.group(1) if m else ''
def stop(): return os.path.exists(f'{D}/STOP')

CELLS = [(r, b, 0, 'open') for r in (5, 20, 50, 100, 200) for b in (1, 5, 25, 100)] + [(50, 25, l, 'open') for l in (0.5, 1, 3)] + \
        [(r, 25, 0, 'new') for r in (5, 50, 200)] + [(0, 0, 0, 'open'), (0, 0, 0, 'new')]
def key(c, rep): return f'n{c[0]}-b{c[1]}-l{c[2]}-{c[3]}-r{rep}'
def plan():
    p = [(c, rep) for c in CELLS for rep in range(1, REPS + 1)]; random.Random(2712).shuffle(p); return p

def netem(c):
    if c[0] == 0: r = vm('sudo ~/netem.sh reset')
    else: r = vm(f'sudo ~/netem.sh apply {c[0]} {c[1]} {c[2]} 40')
    return r.returncode == 0 and ('applied' in r.stdout or 'reset' in r.stdout)

def preflight():
    if not ac(): return 'Mac not on AC power'
    if not home(): return 'Mac not on the home Wi-Fi route'
    if sh('pgrep -x "netclient-mac|netclient-mac-uy|loginclient"').strip(): return 'another measurement running'
    h = sh(f'curl -s -m10 -o /dev/null -w "%{{http_code}}" -H "Authorization: Bearer $(cat $HOME/.mldsa-lab-token)" {URL.replace("ws://", "http://")}/healthz', 20)
    if h.strip() != '200': return f'cosigner healthz {h!r}'
    if vm('echo up', 40).stdout.strip() != 'up': return 'VM ssh failed'
    return ''

def metrics(tag):
    p = sh('ping -c 20 -i 0.3 -q COSIGNER_HOST', 60); v = vm('cat /proc/loadavg; tc qdisc show dev eth0 | head -1', 40).stdout; w = sh('wdutil info 2>&1 | egrep -i "RSSI|Noise|Tx Rate" | grep -vi supported', 30)
    pm = sh('pmset -g batt'); row = dict(time=now().isoformat(timespec='seconds'), tag=tag, ping_lan_avg=num(r'= [\d.]+/([\d.]+)/', p), ping_lan_max=num(r'= [\d.]+/[\d.]+/([\d.]+)/', p),
        ping_lan_loss=num(r'([\d.]+)% packet loss', p), vm_load1=num(r'^([\d.]+)', v), vm_root_qdisc=num(r'qdisc (\w+)', v), wifi_rssi=num(r'RSSI\s*:\s*(-?\d+)', w),
        wifi_txrate=num(r'Tx Rate\s*:\s*([\d.]+)', w), mac_load1=round(os.getloadavg()[0], 2), power='AC' if 'AC Power' in pm else 'Battery')
    f = f'{D}/netem_metrics.csv'; new = not os.path.exists(f)
    with open(f, 'a', newline='') as h:
        wr = csv.DictWriter(h, list(row), lineterminator='\n')
        if new: wr.writeheader()
        wr.writerow(row)
    u(D); log('metrics', tag, 'lan ping', row['ping_lan_avg'], 'rssi', row['wifi_rssi'])

def block(c, rep, b, seq):
    os.makedirs(f'{D}/chunks', exist_ok=True); os.makedirs(f'{D}/logs', exist_ok=True); u(D)
    route = 'lan-new' if c[3] == 'new' else 'lan'
    tag = f'p44-{route}-n{c[0]}-b{c[1]}-l{c[2]}-r{rep}-k{b}'; f = f'{D}/chunks/{seq:05d}-{tag}.csv'; s = now()
    ok_n = netem(c)
    if not ok_n: log('NETEM APPLY FAILED', key(c, rep)); vm('sudo ~/netem.sh reset'); return False
    time.sleep(1)
    r = run_user(['./netclient-mac-uy', '-mode', 'sign', '-url', URL, '-conn', c[3], '-p', '44', '-count', str(BLOCK), '-warmup', '1', '-out', f], 2700)
    out = r.stdout; rc = r.returncode; m = re.search(r'invalid signatures: (\d+) of', out); inv = int(m.group(1)) if m else -1
    open(f'{D}/logs/{seq:05d}-{tag}.qdisc.txt', 'w').write(vm('sudo ~/netem.sh show', 40).stdout); u(D)
    rows = sum(1 for _ in open(f)) - 1 if os.path.exists(f) else 0
    pm = sh('pmset -g batt'); mf = f'{D}/meta.csv'; new = not os.path.exists(mf)
    with open(mf, 'a', newline='') as h:
        w = csv.writer(h, lineterminator='\n')
        if new: w.writerow(['seq', 'route', 'p', 'n', 'start', 'end', 'rows', 'invalid', 'rc', 'load1', 'remote_load1', 'power', 'lowpower', 'netem_rtt_ms', 'netem_bw_mbit', 'netem_loss_pct', 'rep', 'chunk'])
        w.writerow([seq, route, 44, BLOCK, s.isoformat(timespec='seconds'), now().isoformat(timespec='seconds'), rows, inv, rc, round(os.getloadavg()[0], 2), '',
                    'AC' if 'AC Power' in pm else 'Battery', 1, c[0], c[1], c[2], rep, os.path.basename(f)])
    ok = rc == 0 and inv == 0 and rows == BLOCK
    if not ok: open(f'{D}/logs/FAIL-{seq:05d}-{tag}.log', 'w').write((out or '')[-4000:] + (r.stderr or '')[-2000:])
    u(D); return ok

def publish(msg):
    uid = sh('id -u USER').strip(); sock = sh(f'launchctl asuser {uid} launchctl getenv SSH_AUTH_SOCK').strip()
    try:
        r = subprocess.run(AS + ['env', f'SSH_AUTH_SOCK={sock}', 'PATH=/opt/homebrew/bin:/usr/bin:/bin', 'nice', PY, f'{R}/publish.py', msg], capture_output=True, text=True, timeout=900)
        log('publish rc', r.returncode, r.stdout.strip()[-250:], r.stderr.strip()[-250:])
    except subprocess.TimeoutExpired: log('publish timeout')

def main():
    os.makedirs(D, exist_ok=True); u(D); sf = f'{D}/state.json'
    st = json.load(open(sf)) if os.path.exists(sf) else {'done': [], 'seq': 0}
    log('netem campaign start; done', len(st['done']), 'of', len(plan()))
    sh('pmset -c lowpowermode 1'); since_pub = 0
    try:
        metrics('start')
        for c, rep in plan():
            k = key(c, rep)
            if k in st['done']: continue
            if stop(): log('STOP file'); break
            waited = 0
            while True:
                why = preflight()
                if not why: break
                log('waiting:', why); vm('sudo ~/netem.sh reset'); time.sleep(120); waited += 120
                if stop() or waited > 7200: break
            if why: log('giving up:', why); break
            log('cell', k, 'start')
            good = 0
            for b in range(1, BLOCKS + 1):
                st['seq'] += 1; good += bool(block(c, rep, b, st['seq']))
            vm('sudo ~/netem.sh reset'); st['done'].append(k); json.dump(st, open(sf, 'w')); u(D)
            log('cell', k, 'done', good, 'of', BLOCKS, 'blocks ok;', len(st['done']), 'cells done'); since_pub += 1
            if len(st['done']) % 6 == 0: metrics(k)
            if since_pub >= 6: publish(f'data: netem campaign ({len(st["done"])} cell-repetitions)'); since_pub = 0
        metrics('end')
    finally:
        vm('sudo ~/netem.sh reset'); sh('pmset -c lowpowermode 0'); log('netem reset on the VM; AC lowpowermode 0')
        publish('data: netem campaign (final or interrupted)')
    log('netem campaign finished; teardown of ifb0 left for the user')
main()
