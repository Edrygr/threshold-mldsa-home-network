# home-nginx-routes (v0.2)

Network: Home Wi-Fi (802.11ax, 5 GHz, 80 MHz), client inside the house.  
Client: MacBook Pro Apple M4, AC power, Low Power Mode off.  
Routes: lan = Wi-Fi straight to the VM (reference). B = Cloudflare proxied (orange cloud) -> home reverse proxy -> VM. C = DNS only -> home reverse proxy -> VM. open = one connection reused; new = a new connection per signature. With the client inside the house, route C is NAT hairpin through the home router and does NOT cross the ISP uplink; route B does (client -> Cloudflare -> home public IP).

Signatures: 7500, failed verification: 0.

## Latency per route (ms, total time of one signature, ML-DSA-44 2-of-2)

| Route | n | median | mean | p95 | p99 | max | mean attempts |
|---|---|---|---|---|---|---|---|
| lan | 1500 | 29.9 | 42.2 | 101.0 | 147.6 | 278 | 1.78 |
| b-open | 1500 | 185.7 | 295.0 | 730.8 | 1095.4 | 1599 | 1.79 |
| b-new | 1500 | 441.8 | 479.5 | 914.4 | 1248.6 | 2562 | 1.81 |
| c-open | 1500 | 35.6 | 51.0 | 114.0 | 178.5 | 235 | 1.74 |
| c-new | 1500 | 81.6 | 92.1 | 162.1 | 218.8 | 296 | 1.76 |

## Where the time goes (medians, ms)

| Route | Mac compute | co-signer compute | network wait (3 rounds) | connect (median) | network share of total |
|---|---|---|---|---|---|
| lan | 1.78 | 1.75 | 28.6 | 0.0 | 88% |
| b-open | 1.87 | 1.80 | 184.4 | 0.0 | 98% |
| b-new | 1.86 | 1.99 | 252.8 | 128.3 | 99% |
| c-open | 1.79 | 1.72 | 34.0 | 0.0 | 90% |
| c-new | 1.70 | 1.86 | 34.2 | 32.9 | 96% |

## Variation between the 3 runs (median ms)

| Route | run 1 | run 2 | run 3 |
|---|---|---|---|
| lan | 33.6 | 31.5 | 27.6 |
| b-open | 172.9 | 288.7 | 172.4 |
| b-new | 393.2 | 458.3 | 358.0 |
| c-open | 37.5 | 36.4 | 33.5 |
| c-new | 75.0 | 86.7 | 81.2 |

## Cloudflare edge (colo) per route

- lan: none (not through Cloudflare)=1500
- b-open: LAS=1500
- b-new: LAS=1500
- c-open: none (not through Cloudflare)=1500
- c-new: none (not through Cloudflare)=1500

## Chunk attempts and connection failures (a chunk = 25 signatures; a failed attempt is repeated)

| Route | chunk attempts | failed attempts | failed share | causes |
|---|---|---|---|---|
| lan | 60 | 0 | 0% | - |
| b-open | 60 | 0 | 0% | - |
| b-new | 60 | 0 | 0% | - |
| c-open | 60 | 0 | 0% | - |
| c-new | 60 | 0 | 0% | - |

Invalid signatures in the chunks that completed: 0. A failed attempt means the connection to the co-signer could not be completed; it is not a signature error.

## Echo probes taken between chunks (RTT ms)

| Route | size | n | median | p95 |
|---|---|---|---|---|
| lan | 32 B | 375 | 4.5 | 8.5 |
| lan | 4608 B | 375 | 6.8 | 14.7 |
| lan | 5888 B | 375 | 6.9 | 12.7 |
| b-open | 32 B | 375 | 32.8 | 51.5 |
| b-open | 4608 B | 375 | 53.8 | 123.8 |
| b-open | 5888 B | 375 | 66.2 | 148.2 |
| c-open | 32 B | 375 | 6.3 | 12.3 |
| c-open | 4608 B | 375 | 9.0 | 15.4 |
| c-open | 5888 B | 375 | 9.4 | 16.9 |

## Echo series at start / ~75% / end (median RTT ms, 30 samples; 32 B / 6 KB / 16 KB)

| Route | moment | 32 B | 6144 B | 16384 B |
|---|---|---|---|---|
| lan | start | 5.4 | 6.6 | 7.5 |
| lan | end | 4.3 | 8.0 | 9.6 |
| b-open | start | 53.5 | 523.3 | 215.9 |
| b-open | end | 33.5 | 67.1 | 183.7 |
| c-open | start | 5.8 | 9.4 | 14.0 |
| c-open | end | 7.4 | 8.6 | 14.1 |

## networkQuality (Apple), capacity Mbit/s

| Moment | uplink | downlink |
|---|---|---|
| start | 42.4 | 57.0 |
| end | 24.7 | 50.1 |

## Wi-Fi link of the client

| Moment | PHY | channel | signal/noise (dBm) | tx rate (Mbit/s) |
|---|---|---|---|---|
| start | 802.11ax | 44 (5GHz, 80MHz) | -71 / -94 | 136 |
| end | 802.11ax | 44 (5GHz, 80MHz) | -69 / -93 | 136 |

## CPU during the campaign

- virtualization host (48 threads): mean 8.3%, p95 11.7%, max 15.4% (n=331)
- co-signer VM (2 vCPU): mean 3.2%, p95 9.2%, max 14.8% (n=334)

Caveats: a premature 'end' record (watcher bug) was discarded and a real one taken; no 75% record; the start echo series overlaps that premature record and is not reliable; another VM on the same host was suspended during the campaign.
