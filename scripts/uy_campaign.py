#!/usr/bin/env python3
"""Uruguay campaign (2026-12-21 .. 2026-12-24): 15 slots, one every 4 h, in BOTH directions.
  in : client on the Mac (home Wi-Fi, AC, low-power mode ON) -> cosigner on the Uruguay VM (plain ws, public DNS name)
  out: client on the Uruguay VM -> cosigner at home through route b (Cloudflare proxy) and route c (DNS-only direct)
Every slot: ~84 sign blocks of 50 (p44) + 4 blocks of p65/p87 + 24 login blocks + 6 echo blocks, shuffled, then published.
Target: >= 10,000 p44 signatures per condition (6 conditions) over the 15 slots. Slot metrics (ping, traceroute, mtr, networkQuality,
Wi-Fi radio, load, power, NTP) at the start and end of every slot -> raw-net/uy/slot_metrics.csv.
Runs as root (power setting); every measurement runs as the normal user. Stop: touch raw-net/uy/STOP."""
import csv, datetime as dt, os, random, re, subprocess, time
R = '$HOME/research/threshold-mldsa/bench-results'; D = f'{R}/raw-net/uy'; os.chdir(R)
PY = 'python3'; AS = ['sudo', '-u', 'USER', '-H']
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=20', '-o', 'ServerAliveInterval=15', 'REMOTE_SSH_HOST']
UYU = 'ws://REMOTE_SSH_HOST.duckdns.org:8787'; UYNAME = 'REMOTE_SSH_HOST.duckdns.org'; UYTOK = '$HOME/.mldsa-lab-token-remote'
B = 'wss://cosigner-cf.example.com'; C = 'wss://cosigner.example.com'; CNAME = 'cosigner.example.com'
IN = [('uy-open', UYU, 'open'), ('uy-new', UYU, 'new')]
LAN = 'ws://COSIGNER_HOST:8787'
LOCAL = [('lan', LAN, 'open'), ('b-open', B, 'open'), ('b-new', B, 'new'), ('c-open', C, 'open'), ('c-new', C, 'new')]
OUT = [('b-open', B, 'open'), ('b-new', B, 'new'), ('c-open', C, 'open'), ('c-new', C, 'new')]
SLOTS = 15; CADENCE = dt.timedelta(hours=4); MAXRUN = dt.timedelta(hours=3, minutes=40)
now = dt.datetime.now
def sh(c, t=90):
    try: return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t).stdout
    except subprocess.TimeoutExpired: return ''
def log(*a): print(now().strftime('%F %T'), *a, flush=True)
def stop(): return os.path.exists(f'{D}/STOP')
def u(p): subprocess.run(['chown', '-R', 'USER:staff', p])
def run_user(cmd, t):
    try: return subprocess.run(AS + cmd, capture_output=True, text=True, timeout=t)
    except subprocess.TimeoutExpired: return subprocess.CompletedProcess(cmd, 124, '', 'timeout')
def remote(cmd, t=480): return run_user(SSH + [cmd], t)
def ac(): return 'AC Power' in sh('pmset -g batt')
def home(): return 'gateway: HOME_GATEWAY' in sh('route -n get default')
def lpm(): m = re.search(r'lowpowermode\s+(\d)', sh('pmset -g')); return m.group(1) if m else '?'
def num(rx, s, g=1):
    m = re.search(rx, s); return m.group(g) if m else ''

# ---------------- metrics ----------------
def metrics(slot, phase, sd):
    md = f'{sd}/metrics'; os.makedirs(md, exist_ok=True); row = {'slot': slot, 'phase': phase, 'time': now().isoformat(timespec='seconds')}
    def save(n, t): open(f'{md}/{phase}-{n}.txt', 'w').write(t); return t
    p = save('ping-mac-uy', sh(f'ping -c 20 -i 0.5 -q {UYNAME}', 60))
    row.update(ping_in_min=num(r'= ([\d.]+)/', p), ping_in_avg=num(r'= [\d.]+/([\d.]+)/', p), ping_in_max=num(r'= [\d.]+/[\d.]+/([\d.]+)/', p), ping_in_loss=num(r'([\d.]+)% packet loss', p))
    t = save('traceroute-mac-uy', sh(f'traceroute -n -q 2 -m 25 -w 2 {UYNAME} 2>&1', 120))
    hops = re.findall(r'^\s*(\d+)\s', t, re.M); row['hops_in'] = hops[-1] if hops else ''
    q = save('networkquality-mac', sh('networkQuality -v -M 12', 60))
    row.update(nq_down_mbps=num(r'Downlink capacity:\s*([\d.]+)', q), nq_up_mbps=num(r'Uplink capacity:\s*([\d.]+)', q), nq_rpm=num(r'Responsiveness:.*?\(?(\d+)\s*RPM', q))
    vm = save('vm-state', remote('cat /proc/loadavg; nproc; vmstat 1 3 | tail -1; timedatectl show -p NTPSynchronized; uptime -p; '
        f'ping -c 20 -i 0.5 -q {CNAME} | tail -2; mtr -rwnc 20 {CNAME} 2>&1 | tail -8', 150).stdout)
    row.update(vm_load1=num(r'^([\d.]+)', vm), vm_idle_pct=num(r'\s(\d+)\s+\d+\s+\d+\s+\d+\s*$', vm.split('\n')[2] if len(vm.split('\n')) > 2 else ''),
               vm_ntp=num(r'NTPSynchronized=(\w+)', vm), ping_uy_home_avg=num(r'= [\d.]+/([\d.]+)/', vm), ping_uy_home_loss=num(r'([\d.]+)% packet loss', vm),
               mtr_uy_home_loss=num(r'(\d+\.\d)%', vm.split('mtr')[-1] if 'mtr' in vm else vm.split('\n')[-3] if vm else ''))
    w = save('wifi', sh('wdutil info 2>&1 | egrep -i "RSSI|Noise|Tx Rate|Channel  |SSID" | grep -vi supported', 30))
    row.update(wifi_rssi=num(r'RSSI\s*:\s*(-?\d+)', w), wifi_noise=num(r'Noise\s*:\s*(-?\d+)', w), wifi_txrate=num(r'Tx Rate\s*:\s*([\d.]+)', w), wifi_channel=num(r'Channel\s*:\s*(\S+)', w))
    pm = sh('pmset -g batt'); save('mac-power', pm + sh('pmset -g therm') + sh('uptime'))
    row.update(mac_load1=round(os.getloadavg()[0], 2), power='AC' if 'AC Power' in pm else 'Battery', battery_pct=num(r'(\d+)%', pm), lowpower=lpm())
    new = not os.path.exists(f'{D}/slot_metrics.csv')
    with open(f'{D}/slot_metrics.csv', 'a', newline='') as h:
        wr = csv.DictWriter(h, list(row), lineterminator='\n')
        if new: wr.writeheader()
        wr.writerow(row)
    u(D); log('metrics', phase, 'ping_in_avg', row['ping_in_avg'], 'nq', row['nq_down_mbps'], row['nq_up_mbps'], 'power', row['power'])

# ---------------- blocks ----------------
def block(sd, side, kind, route, url, conn, x, n, seq):
    d = f'{sd}/{side}/chunks'; os.makedirs(d, exist_ok=True); u(sd)
    tag = {'sign': f'p{x}-{route}', 'login': f'login-{x}-{route}', 'echo': f'echo-{route}-{x}'}[kind]
    f = f'{d}/{seq:05d}-{tag}.csv'; s = now(); rl = ''
    if side in ('in', 'local'):
        tf = ['-token-file', UYTOK] if side == 'in' else []
        NC = './netclient-mac-uy' if side == 'in' else './netclient-mac'
        if kind == 'sign': cmd = [NC, '-mode', 'sign', '-url', url, '-conn', conn, '-p', str(x), '-count', str(n), '-warmup', '1', *tf, '-out', f]
        elif kind == 'login': cmd = ['./loginclient', '-url', url, '-conn', conn, '-alg', x, '-count', str(n), *tf, '-out', f]
        else: cmd = [NC, '-mode', 'echo', '-url', url, '-conn', conn, '-sizes', '32,1024', '-count', str(n), '-warmup', '2', '-gap', '300ms' if x == 'spaced' else '0', *tf, '-out', f]
        r = run_user(cmd, 480); out = r.stdout; rc = r.returncode
        rl = sh('true')
    else:
        cl = {'sign': f'./netclient -mode sign -url {url} -conn {conn} -p {x} -count {n} -warmup 1',
              'login': f'./loginclient -url {url} -conn {conn} -alg {x} -count {n}',
              'echo': f'./netclient -mode echo -url {url} -conn {conn} -sizes 32,1024 -count {n} -warmup 2 -gap {"300ms" if x == "spaced" else "0"}'}[kind]
        r = remote(f'cd ~/mldsa && {cl} -out out/c.csv 2>&1; echo RC=$?; cat /proc/loadavg', 520); out = r.stdout
        rc = int(num(r'RC=(\d+)', out) or 1) if r.returncode == 0 else r.returncode
        rl = num(r'(?:RC=\d+\s+)([\d.]+)', out)
        g = remote('cat ~/mldsa/out/c.csv; rm -f ~/mldsa/out/c.csv', 60)
        if g.returncode == 0 and g.stdout: open(f, 'w').write(g.stdout)
    if kind == 'echo': inv = 0
    else:
        m = re.search(r'invalid (?:signatures|logins): (\d+) of', out); inv = int(m.group(1)) if m else -1
    rows = sum(1 for _ in open(f)) - 1 if os.path.exists(f) else 0
    exp = n * 2 if kind == 'echo' else n
    pm = sh('pmset -g batt'); mf = f'{sd}/{side}/meta.csv'; new = not os.path.exists(mf)
    with open(mf, 'a', newline='') as h:
        w = csv.writer(h, lineterminator='\n')
        if new: w.writerow(['seq', 'route', 'p', 'n', 'start', 'end', 'rows', 'invalid', 'rc', 'load1', 'remote_load1', 'power', 'lowpower'])
        w.writerow([seq, tag.replace(f'p{x}-', '') if kind == 'sign' else tag, x if kind == 'sign' else 44, n, s.isoformat(timespec='seconds'), now().isoformat(timespec='seconds'),
                    rows, inv, rc, round(os.getloadavg()[0], 2), rl, 'AC' if 'AC Power' in pm else 'Battery', lpm()])
    ok = rc == 0 and inv == 0 and rows == exp
    if not ok: open(f'{d}/FAIL-{seq:05d}-{tag}.log', 'w').write((out or '')[-4000:] + (r.stderr or '')[-2000:])
    return ok

def publish(msg):
    uid = sh('id -u USER').strip(); sock = sh(f'launchctl asuser {uid} launchctl getenv SSH_AUTH_SOCK').strip()
    try:
        r = subprocess.run(AS + ['env', f'SSH_AUTH_SOCK={sock}', 'PATH=/opt/homebrew/bin:/usr/bin:/bin', 'nice', PY, f'{R}/publish.py', msg], capture_output=True, text=True, timeout=900)
        log('publish rc', r.returncode, r.stdout.strip()[-250:], r.stderr.strip()[-250:])
    except subprocess.TimeoutExpired: log('publish timeout')

def preflight():
    if not ac(): return 'Mac not on AC power'
    if not home(): return 'Mac not on the home Wi-Fi route'
    if sh('pgrep -x "netclient-mac|netclient-mac-uy|loginclient"').strip(): return 'another measurement running'
    h = sh(f'curl -s -m10 -o /dev/null -w "%{{http_code}}" -H "Authorization: Bearer $(cat {UYTOK})" {UYU.replace("ws://", "http://")}/healthz', 20)
    if h.strip() != '200': return f'Uruguay cosigner healthz {h!r}'
    if remote('echo up', 40).stdout.strip() != 'up': return 'Uruguay VM ssh failed'
    return ''

def plan_for(i):
    plan = []
    for side, conds in (('in', IN), ('out', OUT)):
        for rt, url, conn in conds:
            plan += [(side, 'sign', rt, url, conn, 44, 50)] * 14
            plan += [(side, 'login', rt, url, conn, a, 50) for a in ('mldsa', 'ecdsa') for _ in range(2)]
    if i >= 5: plan += [('local', 'sign', rt, url, conn, 44, 50) for rt, url, conn in LOCAL for _ in range(20)]
    plan += [('in', 'sign', 'uy-open', UYU, 'open', p, 50) for p in (65, 87)] + [('out', 'sign', 'b-open', B, 'open', p, 50) for p in (65, 87)]
    plan += [('in', 'echo', 'uy-open', UYU, 'open', m, 100 if m == 'burst' else 30) for m in ('burst', 'spaced')]
    plan += [('out', 'echo', r_, u_, 'open', m, 100 if m == 'burst' else 30) for r_, u_, _ in (OUT[0], OUT[2]) for m in ('burst', 'spaced')]
    # the login/ecdsa plan entries use alg as x; echo entries use mode as x
    random.Random(2112 + i).shuffle(plan); return plan

def run_slot(i, t0):
    slot = f'{t0:%Y%m%d-%H%M}'; sd = f'{D}/slot-{slot}'; os.makedirs(sd, exist_ok=True); u(D)
    why = preflight()
    if why:
        log('slot skipped', slot, why); open(f'{D}/skips.csv', 'a').write(f'{slot},{why}\n'); return
    log('slot start', slot); sh('pmset -c lowpowermode 1'); seq = {'in': 0, 'out': 0, 'local': 0}; bad = 0; t_end = now() + MAXRUN; nb = 0; nfail = 0
    try:
        metrics(slot, 'start', sd)
        for (side, kind, rt, url, conn, x, n) in plan_for(i):
            if now() >= t_end or stop(): log('slot time/stop reached'); break
            if not ac() or not home():
                time.sleep(60)
                if not ac() or not home(): log('lost AC/home route: slot aborted'); break
            seq[side] += 1; ok = block(sd, side, kind, rt, url, conn, x, n, seq[side]); nb += 1; bad = 0 if ok else bad + 1; nfail += (not ok)
            if not ok: time.sleep(20)
            if bad >= 15: log('15 consecutive failures: slot aborted'); break
        metrics(slot, 'end', sd)
    finally:
        sh('pmset -c lowpowermode 0'); u(D)
    log('slot done', slot, 'blocks', nb, 'failed', nfail)
    publish(f'data: Uruguay campaign slot {slot}')

if __name__ == '__main__':
    os.makedirs(D, exist_ok=True); u(D)
    caf = subprocess.Popen(['caffeinate', '-i', '-s', '-w', str(os.getpid())])
    first = dt.datetime(2026, 12, 21, 16, 30)
    slots = [first + k * CADENCE for k in range(SLOTS)]
    try:
        for i, t0 in enumerate(slots):
            if os.path.isdir(f'{D}/slot-{t0:%Y%m%d-%H%M}') or t0 + CADENCE < now(): continue  # already run or missed
            log('next slot', i + 1, 'of', SLOTS, t0)
            while now() < t0 and not stop(): time.sleep(20)
            if stop(): break
            run_slot(i, t0)
    finally:
        sh('pmset -c lowpowermode 0'); log('uy campaign finished; AC lowpowermode 0')
