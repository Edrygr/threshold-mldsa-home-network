# Scenario comparison (generated)

Total time per signature, ms: median / p95 (n). Always read together with the conditions below.

| Param set | Path | v0.1/home-wifi | v0.1/home-wired-pilot |
|---|---|---|---|
| ML-DSA-44 | lan | 27.2 / 99.6 (n=3000) | 5.9 / 18.2 (n=50) |
| ML-DSA-44 | cf-open | 177.7 / 717.5 (n=3000) | 302.9 / 606.8 (n=50) |
| ML-DSA-44 | cf-new | 308.7 / 797.3 (n=3000) | 595.3 / 1046.7 (n=50) |
| ML-DSA-65 | lan | 40.1 / 131.4 (n=3000) | – |
| ML-DSA-65 | cf-open | 362.3 / 1482.8 (n=3000) | – |
| ML-DSA-65 | cf-new | 702.4 / 1618.5 (n=3000) | – |
| ML-DSA-87 | lan | 33.3 / 113.9 (n=3000) | – |
| ML-DSA-87 | cf-open | 399.8 / 1520.6 (n=3000) | – |
| ML-DSA-87 | cf-new | 542.9 / 1668.6 (n=3000) | – |

## Conditions

- **v0.1/home-wifi** (2026-11-29): Wi-Fi (802.11ax, 5 GHz, 80 MHz channel 44).  in this scenario 'lan' = Wi-Fi to the VM, not cable; ip family IPv4 forced; ML-DSA-44/65/87, 2-of-2, 1000 signatures x 3 runs per configuration, blocks of 25 interleaved in random order; airdrop/handoff state not verified
- **v0.1/home-wired-pilot** (2026-11-28): Wired Gigabit Ethernet (USB adapter, 1000baseT full duplex). SMALL PILOT: ML-DSA-44 only, 50 signatures per path, taken while the TCP uplink to the internet measured ~1-1.5 Mbit/s; NOT the good-uplink wired reference scenario files sign-lan/cf-open/cf-new; echo-* and sizes-* are echo RTT series (sizes-* 32 B..16 KB x100)
