# hotspot-5g (v0.2)

Network: Phone hotspot over Wi-Fi to a US mobile carrier (5G, full signal); client OUTSIDE the home network, same metro area as the home server.  
Client: MacBook Pro Apple M4, AC power, Low Power Mode off.  
Routes: B = Cloudflare proxied -> home reverse proxy -> VM. C = DNS only -> home reverse proxy -> VM, so route C crosses the carrier network, the internet and the HOME ISP UPLINK/WAN edge. open = one connection reused; new = a new connection per signature. No lan route (not reachable from outside).

Signatures: 3600, failed verification: 0.

## Latency per route (ms, total time of one signature, ML-DSA-44 2-of-2)

| Route | n | median | mean | p95 | p99 | max | mean attempts |
|---|---|---|---|---|---|---|---|
| b-open | 900 | 357.0 | 551.3 | 1342.6 | 1846.3 | 2573 | 1.92 |
| b-new | 900 | 743.5 | 1035.3 | 1961.9 | 8121.6 | 8710 | 1.82 |
| c-open | 900 | 326.0 | 536.0 | 1244.1 | 2034.4 | 6185 | 1.82 |
| c-new | 900 | 791.2 | 936.1 | 1748.4 | 2821.2 | 8633 | 1.87 |

## Where the time goes (medians, ms)

| Route | Mac compute | co-signer compute | network wait (3 rounds) | connect (median) | network share of total |
|---|---|---|---|---|---|
| b-open | 1.87 | 2.39 | 356.0 | 0.0 | 99% |
| b-new | 1.84 | 1.80 | 321.2 | 294.8 | 100% |
| c-open | 1.87 | 1.88 | 324.8 | 0.0 | 99% |
| c-new | 1.79 | 2.38 | 406.8 | 264.6 | 99% |

## Variation between the 3 runs (median ms)

| Route | run 1 | run 2 | run 3 |
|---|---|---|---|
| b-open | 343.5 | 318.4 | 490.3 |
| b-new | 730.2 | 838.5 | 734.9 |
| c-open | 319.8 | 306.4 | 383.6 |
| c-new | 729.8 | 809.4 | 797.5 |

## Cloudflare edge (colo) per route

- b-open: LAX=900
- b-new: LAX=900
- c-open: none (not through Cloudflare)=900
- c-new: none (not through Cloudflare)=900

## Chunk attempts and connection failures (a chunk = 25 signatures; a failed attempt is repeated)

| Route | chunk attempts | failed attempts | failed share | causes |
|---|---|---|---|---|
| b-open | 37 | 1 | 3% | reset_or_eof_during_handshake 1 |
| b-new | 36 | 0 | 0% | - |
| c-open | 36 | 0 | 0% | - |
| c-new | 68 | 32 | 47% | connect_timeout 25, reset_or_eof_during_handshake 7 |

Invalid signatures in the chunks that completed: 0. A failed attempt means the connection to the co-signer could not be completed; it is not a signature error.

## Echo probes taken between chunks (RTT ms)

| Route | size | n | median | p95 |
|---|---|---|---|---|
| b-open | 32 B | 180 | 75.4 | 109.0 |
| b-open | 4608 B | 180 | 99.9 | 162.2 |
| b-open | 5888 B | 180 | 100.2 | 144.4 |
| c-open | 32 B | 165 | 72.5 | 135.3 |
| c-open | 4608 B | 165 | 94.1 | 140.0 |
| c-open | 5888 B | 165 | 96.0 | 130.9 |

## Echo series at start / ~75% / end (median RTT ms, 30 samples; 32 B / 6 KB / 16 KB)

| Route | moment | 32 B | 6144 B | 16384 B |
|---|---|---|---|---|
| b-open | start | 84.3 | 115.2 | 208.8 |
| b-open | at75pct | 75.7 | 90.0 | 180.1 |
| b-open | end | 74.1 | 106.7 | 187.6 |
| c-open | start | 75.0 | 99.6 | 169.3 |
| c-open | at75pct | 80.4 | 108.0 | 173.3 |
| c-open | end | 95.9 | 114.3 | 176.0 |

## networkQuality (Apple), capacity Mbit/s

| Moment | uplink | downlink |
|---|---|---|
| start | 25.2 | 65.4 |
| at75pct | 33.5 | 30.7 |
| end | 16.9 | 56.3 |

## Wi-Fi link of the client

| Moment | PHY | channel | signal/noise (dBm) | tx rate (Mbit/s) |
|---|---|---|---|---|
| start | 802.11ax | 6 (2GHz, 20MHz) | -26 / -83 | 229 |
| at75pct | 802.11ax | 6 (2GHz, 20MHz) | -32 / -83 | 229 |
| end | 802.11ax | 6 (2GHz, 20MHz) | -32 / -84 | 229 |

Caveats: no CPU loggers (not reachable from outside); route C-new had many connection failures (see failures.csv); one phone, one carrier, one hour; another VM on the same host stayed suspended.
