# Home network, Wi-Fi

Signatures: 27000, failed verification: 0.

## Latency per configuration (ms, total time of one signature)

| Param | Scenario | n | median | mean | p95 | p99 | max | mean attempts | p95 attempts |
|---|---|---|---|---|---|---|---|---|---|
| ML-DSA-44 | lan | 3000 | 27.2 | 40.5 | 99.6 | 146.8 | 331 | 1.80 | 4 |
| ML-DSA-44 | cf-open | 3000 | 177.7 | 291.1 | 717.5 | 1046.0 | 2191 | 1.80 | 4 |
| ML-DSA-44 | cf-new | 3000 | 308.7 | 420.1 | 797.3 | 1185.4 | 3029 | 1.79 | 4 |
| ML-DSA-65 | lan | 3000 | 40.1 | 53.0 | 131.4 | 193.3 | 341 | 1.95 | 5 |
| ML-DSA-65 | cf-open | 3000 | 362.3 | 602.1 | 1482.8 | 2309.6 | 4664 | 1.96 | 5 |
| ML-DSA-65 | cf-new | 3000 | 702.4 | 752.9 | 1618.5 | 2484.6 | 4288 | 1.94 | 5 |
| ML-DSA-87 | lan | 3000 | 33.3 | 48.9 | 113.9 | 173.1 | 333 | 1.59 | 4 |
| ML-DSA-87 | cf-open | 3000 | 399.8 | 638.1 | 1520.6 | 2181.0 | 5554 | 1.54 | 3 |
| ML-DSA-87 | cf-new | 3000 | 542.9 | 784.3 | 1668.6 | 2474.8 | 5831 | 1.54 | 3 |

## Where the time goes (medians, ms)

| Param | Scenario | Mac compute | co-signer compute | network wait (3 rounds) | connect (median) | network share of total |
|---|---|---|---|---|---|---|
| ML-DSA-44 | lan | 1.86 | 1.80 | 25.6 | 0.0 | 93% |
| ML-DSA-44 | cf-open | 1.92 | 1.89 | 176.1 | 0.0 | 99% |
| ML-DSA-44 | cf-new | 1.93 | 1.81 | 174.4 | 91.1 | 59% |
| ML-DSA-65 | lan | 3.78 | 4.30 | 36.5 | 0.0 | 88% |
| ML-DSA-65 | cf-open | 3.85 | 4.44 | 359.5 | 0.0 | 99% |
| ML-DSA-65 | cf-new | 4.04 | 4.74 | 572.8 | 91.7 | 79% |
| ML-DSA-87 | lan | 4.78 | 4.54 | 29.3 | 0.0 | 86% |
| ML-DSA-87 | cf-open | 4.78 | 4.58 | 395.7 | 0.0 | 99% |
| ML-DSA-87 | cf-new | 4.85 | 4.60 | 407.2 | 91.9 | 76% |

## Variation between the 3 runs (median ms)

| Param | Scenario | run 1 | run 2 | run 3 |
|---|---|---|---|---|
| ML-DSA-44 | lan | 30.2 | 27.2 | 24.6 |
| ML-DSA-44 | cf-open | 171.2 | 244.8 | 165.3 |
| ML-DSA-44 | cf-new | 312.0 | 350.4 | 294.3 |
| ML-DSA-65 | lan | 40.1 | 41.1 | 38.1 |
| ML-DSA-65 | cf-open | 403.8 | 401.7 | 312.7 |
| ML-DSA-65 | cf-new | 652.7 | 713.3 | 574.0 |
| ML-DSA-87 | lan | 34.8 | 32.9 | 32.8 |
| ML-DSA-87 | cf-open | 411.7 | 406.6 | 390.0 |
| ML-DSA-87 | cf-new | 556.4 | 552.9 | 525.7 |

## Bytes per signature (mean, tx/rx) and edge

- ML-DSA-44: tx 18.6 KiB, rx 18.6 KiB per signature (mean, includes retries)
- ML-DSA-65: tx 43.7 KiB, rx 43.8 KiB per signature (mean, includes retries)
- ML-DSA-87: tx 46.8 KiB, rx 46.8 KiB per signature (mean, includes retries)
- Cloudflare edge (cf-ray): {'LAS': 18000}

## Echo series (median RTT ms, 30 samples each; start / ~75% / end)

| Path | Size | start | 75% | end | pooled median | pooled p95 |
|---|---|---|---|---|---|---|
| Wi-Fi to VM | 32 B | 4.5 | 4.3 | 4.6 | 4.5 | 10.1 |
| Wi-Fi to VM | 6144 B | 6.3 | 6.6 | 6.2 | 6.3 | 9.7 |
| Wi-Fi to VM | 16384 B | 7.5 | 7.3 | 7.5 | 7.4 | 12.1 |
| Cloudflare | 32 B | 30.8 | 27.3 | 27.6 | 27.8 | 35.5 |
| Cloudflare | 6144 B | 73.4 | 68.4 | 68.5 | 70.0 | 80.1 |
| Cloudflare | 16384 B | 199.6 | 181.6 | 181.4 | 186.3 | 213.7 |

Cloudflare echo: 11.6 ms per extra KiB (6 KiB to 16 KiB). If that extra time were all the uplink, it would imply about 0.70 Mbit/s of effective upload (an upper bound on interpretation; the cause of the size dependence on this path is still open).

## Model check (ML-DSA-44): measured median vs compute + attempts x RTTs

| Scenario | measured median | model A (3 x RTT32) | model B (RTT 32 + 5888 + 4608 B, interpolated from echo) |
|---|---|---|---|
| lan | 27.2 | 29.9 (1.10x) | 35.6 (1.31x) |
| cf-open | 177.7 | 156.2 (0.88x) | 286.4 (1.61x) |
| cf-new | 308.7 | 155.0 (0.50x) | 284.1 (0.92x) |

(cf-new opens a new connection per signature; connection setup is included in measured total only if reported by the client, model does not add it.)

## Connection measured by Apple networkQuality (capacity, Mbit/s)

| Moment | uplink | downlink |
|---|---|---|
| start | 61.5 | 66.6 |
| at75pct | 65.2 | 80.7 |
| end | 44.8 | 76.1 |

## Wi-Fi link

| Moment | PHY | channel | signal / noise (dBm) | tx rate (Mbit/s) |
|---|---|---|---|---|
| start | 802.11ax | 44 (5GHz, 80MHz) | -72 / -94 | 144 |
| at75pct | 802.11ax | 44 (5GHz, 80MHz) | -68 / -94 | 144 |
| end | 802.11ax | 44 (5GHz, 80MHz) | -70 / -93 | 144 |

## CPU during the campaign (sampled every 5 s)

- virtualization host (48 threads): mean 8.0%, p95 11.4%, max 16.4% (n=2369)
- co-signer VM (2 vCPU): mean 4.4%, p95 7.9%, max 17.4% (n=2385)
- Mac 1-min load average at block start: mean 2.94, p95 4.64
