# hotspot-5g-session2 (v0.3)

Network: Phone hotspot over Wi-Fi to a US mobile carrier (5G); client OUTSIDE the home network, same metro area as the home server; same phone, same carrier and same Wi-Fi setup as the v0.2 hotspot test, repeated the following night (after midnight).  
Client: MacBook Pro Apple M4, AC power, Low Power Mode off.  
Routes: B = Cloudflare proxied -> home reverse proxy -> VM. C = DNS only -> home reverse proxy -> VM, so route C crosses the carrier network, the internet and the HOME ISP UPLINK/WAN edge. open = one connection reused; new = a new connection per signature. No lan route (not reachable from outside).

Signatures: 3600, failed verification: 0.

## Latency per route (ms, total time of one signature, ML-DSA-44 2-of-2)

| Route | n | median | mean | p95 | p99 | max | mean attempts |
|---|---|---|---|---|---|---|---|
| b-open | 900 | 325.4 | 516.3 | 1203.6 | 1782.2 | 2605 | 1.78 |
| b-new | 900 | 729.7 | 897.6 | 1675.7 | 2189.0 | 2637 | 1.82 |
| c-open | 900 | 344.6 | 544.0 | 1249.3 | 1777.9 | 2935 | 1.78 |
| c-new | 900 | 777.6 | 947.8 | 1677.2 | 2507.9 | 10023 | 1.76 |

## Where the time goes (medians, ms)

| Route | Mac compute | co-signer compute | network wait (3 rounds) | connect (median) | network share of total |
|---|---|---|---|---|---|
| b-open | 1.83 | 1.98 | 323.7 | 0.0 | 99% |
| b-new | 1.83 | 1.94 | 322.3 | 287.7 | 99% |
| c-open | 1.74 | 1.85 | 343.5 | 0.0 | 99% |
| c-new | 1.83 | 1.93 | 350.3 | 290.9 | 100% |

## Variation between the 3 runs (median ms)

| Route | run 1 | run 2 | run 3 |
|---|---|---|---|
| b-open | 346.2 | 333.3 | 306.3 |
| b-new | 758.7 | 707.9 | 721.5 |
| c-open | 332.4 | 355.2 | 326.1 |
| c-new | 694.8 | 803.0 | 744.3 |

## Cloudflare edge (colo) per route

- b-open: LAX=900
- b-new: LAX=900
- c-open: none (not through Cloudflare)=900
- c-new: none (not through Cloudflare)=900

## Chunk attempts and connection failures (a chunk = 25 signatures; a failed attempt is repeated)

| Route | chunk attempts | failed attempts | failed share | causes |
|---|---|---|---|---|
| b-open | 36 | 0 | 0% | - |
| b-new | 36 | 0 | 0% | - |
| c-open | 36 | 0 | 0% | - |
| c-new | 36 | 0 | 0% | - |

Invalid signatures in the chunks that completed: 0. A failed attempt means the connection to the co-signer could not be completed; it is not a signature error.

## Echo probes taken between chunks (RTT ms)

| Route | size | n | median | p95 |
|---|---|---|---|---|
| b-open | 32 B | 180 | 76.6 | 118.9 |
| b-open | 4608 B | 180 | 96.9 | 129.9 |
| b-open | 5888 B | 180 | 99.0 | 131.0 |
| c-open | 32 B | 180 | 80.4 | 116.9 |
| c-open | 4608 B | 180 | 101.7 | 155.4 |
| c-open | 5888 B | 180 | 103.5 | 137.2 |

## Echo series at start / ~75% / end (median RTT ms, 30 samples; 32 B / 6 KB / 16 KB)

| Route | moment | 32 B | 6144 B | 16384 B |
|---|---|---|---|---|
| b-open | start | 68.9 | 103.0 | 189.2 |
| b-open | at75pct | 76.9 | 93.4 | 168.7 |
| b-open | end | 76.5 | 100.9 | 178.1 |
| c-open | start | 97.0 | 123.7 | 176.6 |
| c-open | at75pct | 87.2 | 107.1 | 180.3 |
| c-open | end | 88.8 | 109.5 | 172.1 |

## networkQuality (Apple), capacity Mbit/s

| Moment | uplink | downlink |
|---|---|---|
| start | 24.3 | 45.2 |
| at75pct | 27.0 | 57.2 |
| end | 31.8 | 42.6 |

## Wi-Fi link of the client

| Moment | PHY | channel | signal/noise (dBm) | tx rate (Mbit/s) |
|---|---|---|---|---|
| start | 802.11ax | 6 (2GHz, 20MHz) | -31 / -85 | 229 |
| at75pct | 802.11ax | 6 (2GHz, 20MHz) | -29 / -85 | 229 |
| end | 802.11ax | 6 (2GHz, 20MHz) | -29 / -83 | 229 |

Caveats: no CPU loggers (not reachable from outside); one phone, one carrier, one hour; this session repeated the v0.2 hotspot test and did NOT reproduce the connection failures of route C-new (0 failed chunk attempts here against 47 percent there); the cause of those failures is not established; connprobe.csv (connection-open probe, TCP and TLS only, 100 attempts per route and gap) was taken right after the campaign, in the same session; another VM on the same host stayed suspended.
