#!/usr/bin/env python3
"""Connection-open probe: TCP connect + TLS handshake only (no WebSocket, no token, no signing) to the B (Cloudflare) and C (direct) hostnames,
IPv4 only, at several spacings between attempts. Purpose: find out where and under which attempt rate connection opens fail from outside the house.
Usage: connprobe.py <outdir> <attempts_per_cell> <timeout_s>. Cells = {b,c} x gaps; blocks of 10 attempts in random order. No IPs are stored."""
import socket, ssl, time, csv, random, sys, os, datetime
OUT, N, TMO = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]); os.makedirs(OUT, exist_ok=True)
HOSTS = {'b': 'cosigner-cf.example.com', 'c': 'cosigner.example.com'}; GAPS = [0.0, 0.2, 1.0, 3.0]
ctx = ssl.create_default_context()
def attempt(host, ip):
    r = {'tcp_ms': '', 'tls_ms': '', 'tcp_err': '', 'tls_err': ''}; s = socket.socket(socket.AF_INET, socket.SOCK_STREAM); s.settimeout(TMO); t0 = time.perf_counter()
    try: s.connect((ip, 443)); t1 = time.perf_counter(); r['tcp_ms'] = f'{(t1 - t0) * 1000:.1f}'
    except socket.timeout: r['tcp_err'] = 'timeout'; s.close(); return r
    except ConnectionRefusedError: r['tcp_err'] = 'refused'; s.close(); return r
    except OSError as e: r['tcp_err'] = f'os_{e.errno}'; s.close(); return r
    try: w = ctx.wrap_socket(s, server_hostname=host); r['tls_ms'] = f'{(time.perf_counter() - t1) * 1000:.1f}'; w.close()
    except socket.timeout: r['tls_err'] = 'timeout'; s.close()
    except Exception as e: r['tls_err'] = type(e).__name__; s.close()
    return r
cells = [(h, g) for h in HOSTS for g in GAPS]; plan = [c for c in cells for _ in range(N // 10)]; random.Random(int(time.time())).shuffle(plan)
w = csv.writer(open(f'{OUT}/connprobe.csv', 'a', newline='')); w.writerow(['time', 'route', 'gap_s', 'idx', 'tcp_ms', 'tls_ms', 'tcp_err', 'tls_err'])
for h, g in plan:
    ip = socket.getaddrinfo(HOSTS[h], 443, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
    for i in range(10):
        r = attempt(HOSTS[h], ip); w.writerow([datetime.datetime.now().isoformat(timespec='seconds'), h, g, i, r['tcp_ms'], r['tls_ms'], r['tcp_err'], r['tls_err']]); time.sleep(g)
print('connprobe done')
