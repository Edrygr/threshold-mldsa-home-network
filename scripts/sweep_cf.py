#!/usr/bin/env python3
"""Echo size sweep, Cloudflare (proxied, route B host) vs direct to the home public IP (DNS-only, route C host),
burst (back-to-back) vs spaced (1 s pause before every sample). Run from the phone hotspot (the Mac must NOT be on the home network).
Usage: python3 -u sweep_cf.py <tag> [samples_per_block=25] [blocks_per_cell=4] [gap_s=1.0] [--no-timing]
Output: raw-net/cfsweep/<tag>/{blocks.csv, echo/*.csv, rtt-floor.csv, nq-*.txt, run.log}
Blocks (one fresh connection each, 3 warm-up samples at the same gap, then N samples) are shuffled across cells so a slow
minute does not land on one cell. No IP addresses or secrets are written (the public IP is only compared in memory)."""
import csv, os, random, re, socket, subprocess, sys, time, datetime, json
tag = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else 25
BLK = int(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith('--') else 4
GAP = float(sys.argv[4]) if len(sys.argv) > 4 and not sys.argv[4].startswith('--') else 1.0
TIMING = '--no-timing' not in sys.argv
OUT = f'raw-net/cfsweep/{tag}'; os.makedirs(f'{OUT}/echo', exist_ok=True)
HOSTS = {'cf': 'cosigner-cf.example.com', 'direct': 'cosigner.example.com'}
SIZES = [32, 1024, 6144, 16384]; MODES = ['burst', 'spaced']
CLIENT = './netclient-t'
def sh(c, t=30): return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t).stdout
def log(*a):
    print(datetime.datetime.now().strftime('%H:%M:%S'), *a, flush=True)

# ---- guards: on the hotspot, not on the home network, on AC
if not os.environ.get('SWEEP_TEST'):
    gw = (re.search(r'gateway:\s*(\S+)', sh('route -n get default')) or [0, ''])[1]
    if gw == 'HOME_GATEWAY': sys.exit('Mac is on the home network (home gateway): run this from the phone hotspot. Aborting.')
    if 'AC Power' not in sh('pmset -g batt'): sys.exit('Mac is on battery. Aborting.')
    pub = re.search(r'ip=(\S+)', sh('curl -4 -s --max-time 8 https://www.cloudflare.com/cdn-cgi/trace')); home = sh('dig +short home.example.net | tail -1').strip()
    if not pub or pub.group(1) == home: sys.exit('Public IP is the home IP or unknown (not outside the house). Aborting.')
else: pass
log('guards ok: not on the home gateway, public IP differs from home, AC power; timing =', TIMING)

def colo_trace(host):
    t = sh(f'curl -4 -s --max-time 8 https://{host}/cdn-cgi/trace'); m = re.search(r'colo=(\w+)', t); return m.group(1) if m else ''
def netq(name):
    open(f'{OUT}/nq-{name}.txt', 'w').write('# ' + datetime.datetime.now().isoformat() + '\n' + sh('networkQuality -v -M 15', 60))

# ---- RTT floor: TCP connect to :443 and ICMP ping (if answered), both hosts
def floor():
    w = csv.writer(open(f'{OUT}/rtt-floor.csv', 'w', newline='')); w.writerow(['route', 'kind', 'idx', 'ms'])
    for r, h in HOSTS.items():
        ip = sh(f'dig +short -4 {h} | tail -1').strip()
        for i in range(30):
            t0 = time.perf_counter()
            try:
                s = socket.create_connection((ip, 443), timeout=5); s.close(); w.writerow([r, 'tcp_connect', i, f'{(time.perf_counter()-t0)*1000:.2f}'])
            except OSError: w.writerow([r, 'tcp_connect', i, ''])
            time.sleep(0.3)
        pg = sh(f'ping -c 10 -i 0.3 -W 1000 {ip} 2>&1', 30)
        for i, m in enumerate(re.findall(r'time=([\d.]+) ms', pg)): w.writerow([r, 'icmp', i, m])
floor(); log('rtt floor taken'); netq('start')

cells = [(r, s, m) for r in HOSTS for s in SIZES for m in MODES]
blocks = [(r, s, m, b) for (r, s, m) in cells for b in range(BLK)]
random.Random(int(time.time()) % 100000).shuffle(blocks)
bw = csv.writer(open(f'{OUT}/blocks.csv', 'w', newline='')); bw.writerow(['seq', 'start', 'route', 'size', 'mode', 'block', 'colo_trace', 'rc', 'file'])
log(f'{len(blocks)} blocks, {N} samples each, gap {GAP}s for spaced')
for k, (r, s, m, b) in enumerate(blocks, 1):
    f = f'{OUT}/echo/b{k:03d}-{r}-{s}-{m}-{b}.csv'; colo = colo_trace(HOSTS[r]) if r == 'cf' else ''
    cmd = f'{CLIENT} -mode echo -conn open -ipv4 -url wss://{HOSTS[r]} -sizes {s} -count {N} -warmup 3 -out {f}' + (' -timing' if TIMING else '') + (f' -gap {int(GAP*1000)}ms' if m == 'spaced' else '')
    t0 = datetime.datetime.now().isoformat(timespec='seconds')
    rc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=600).returncode
    bw.writerow([k, t0, r, s, m, b, colo, rc, os.path.basename(f)]); sys.stdout.flush()
    if k % 8 == 0: log(f'{k}/{len(blocks)} blocks')
netq('end'); log('done')
