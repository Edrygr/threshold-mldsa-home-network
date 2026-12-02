# Threshold ML-DSA over a home network

A research prototype and measurement study of **threshold post-quantum signing (ML-DSA) between a client device and a co-signer, over a regular home network**. The goal is to learn what it would cost, in time, for a person at home to use a passkey whose private key is never in one place and that is ready for quantum computers.

> **Experimental. Unaudited. Not for production.**
> This repository is a measurement harness and a set of preliminary results. It has not been reviewed by cryptographers, it is not a product, and it must not be used to protect anything real.
> **Signing state is single use.** Upstream states this explicitly: the state returned by `Round1` carries the commitment randomness of one signing attempt. Reusing it, or persisting and restoring it, can reveal the signer's secret share. Our harness creates fresh state for every attempt and never persists or replays round state. Do not change that.

## Built on (not our work)

The cryptographic scheme and its implementation are **not ours**. They come from:

- Paper: **"Efficient Threshold ML-DSA"** (title of the earlier/presented version: *"Efficient Threshold ML-DSA up to 6 parties"*), by **Sofía Celi, Rafaël del Pino, Thomas Espitau, Guilhem Niot and Thomas Prest**, USENIX Security Symposium 2026. <https://www.usenix.org/conference/usenixsecurity26/presentation/celi> · ePrint 2026/013 <https://eprint.iacr.org/2026/013>
- Code: <https://github.com/Threshold-ML-DSA/Threshold-ML-DSA>, which builds on Cloudflare's [CIRCL](https://github.com/cloudflare/circl) library (BSD-3-Clause).

We **do not copy** their code. `netbench/` and `baselines/` depend on the upstream implementation as a Go module, **pinned to commit `66e269e75dd8f5d722675a3d276a1aedc58bc4ef`** (5 Sep 2026; Go pseudo-version `v0.0.0-20260905090722-66e269e75dd8`), through a `replace` directive. Upstream's `go.mod` declares the module path `github.com/cloudflare/circl`, hence the `replace`.

| Theirs | Ours |
|---|---|
| The threshold ML-DSA scheme and its Go implementation (`Round1/2/3`, `Combine`, key generation) | A network harness: a WebSocket co-signer (`netbench/cmd/cosigner`) and a client (`netbench/cmd/netclient`) that run the upstream rounds across a real network |
| Their local benchmark tool (`threshold-mldsa-bench`), which we ran unmodified | The measurement methodology, the campaign orchestration, the baselines (ECDSA P-256, single-party ML-DSA) |
| | Home-network measurements and the analysis scripts that turn the CSVs into tables |

Nothing here is endorsed by, or speaks for, the upstream authors.

## Test environment (a regular home network, not a lab)

All network numbers were taken on an ordinary **home network**, not in a lab or a data center. They show what one user at home could see, including variation and spikes. In a data center, or with a better connection, they would be lower.

- **Client:** MacBook Pro, Apple M4, 24 GB, macOS 26.5, plugged in.
- **Co-signer:** a VM with 2 vCPU (Intel Xeon E5-2670 v3 host) on a **home server**, running a small Go service.
- **Path to the co-signer (v0.1):** direct (the same home network) or through a **Cloudflare Tunnel**, served from the **Las Vegas** edge (`cf-ray` colo LAS in every Cloudflare signature of the campaign). **The tunnel was removed after v0.1.**
- **Paths (v0.2):** through the home **reverse proxy** (Nginx Proxy Manager), either with the DNS record **proxied by Cloudflare** (route **B**) or **DNS only** (route **C**). Measured from **inside the house** (home Wi-Fi, 7 500 signatures) and from a **phone hotspot outside the house** (US mobile carrier, 5G, 3 600 signatures; the Mac–phone link was 2.4 GHz Wi-Fi with the phone next to the Mac). From inside the house, route C is a router NAT hairpin and does not cross the home internet connection.
- **Main scenario (v0.1): home Wi-Fi.** 802.11ax, 5 GHz, channel 44 (80 MHz), signal about −68 to −72 dBm, noise about −94 dBm. Apple `networkQuality` measured 45–65 Mbit/s up and 67–81 Mbit/s down at three moments during the 3.4 h campaign.
- **Wired pilot (v0.1):** gigabit Ethernet through a USB adapter, 50 signatures per path, ML-DSA-44 only. At the time, the TCP uplink to the internet measured only about 1–1.5 Mbit/s. This is a small pilot, **not** the good-uplink wired reference scenario, which is still to be measured.
- **IPv4 only.** The tests were forced to IPv4.
- Details per scenario: `data/<version>/<scenario>/metadata.json`, `wifi.csv`, `network_quality.csv`.
- **Latest (v0.3):** see sections 6 and 7 of [`RESULTS-PRELIMINARY.md`](RESULTS-PRELIMINARY.md): v0.2 includes a correction to a reading of v0.1; v0.3 adds a second hotspot session that replicates the latencies but not the connection failures.

## What is measured

- **Pure compute (no network):** upstream's local benchmark, both parties in one process, on the Mac (plugged in, on battery, battery + Low Power Mode) and on the VM; ML-DSA-44/65/87, 2-of-2 and 2-of-3; plus ECDSA P-256 and single-party ML-DSA baselines.
- **Home network:** a full 2-of-2 signing exchange (3 rounds per attempt, retried until the signature is valid) between the Mac and the co-signer over Wi-Fi/LAN, over Cloudflare with one open connection and over Cloudflare with a new connection per signature. 1000 signatures x 3 runs x 9 configurations, blocks of 25 interleaved in random order, every signature verified. Echo series at 32 B, 6 KB and 16 KB, `networkQuality`, Wi-Fi link data and host CPU were recorded at the start, around 75 % and at the end.

Results: [`RESULTS-PRELIMINARY.md`](RESULTS-PRELIMINARY.md). Method: [`docs/methodology.md`](docs/methodology.md).

## Reproduce

Requires Go 1.23+ and Python 3.

```bash
# build the harness (fetches the pinned upstream commit)
cd netbench && go build -o cosigner ./cmd/cosigner && go build -o netclient ./cmd/netclient

# a shared lab token (at least 32 characters) on both machines; never commit it
openssl rand -hex 32 > lab-token && chmod 600 lab-token

# co-signer (on the other machine): listens on loopback by default
./cosigner -listen 127.0.0.1:8787 -token-file ./lab-token        # add -allow-non-loopback only on a trusted LAN

# client: a signature batch, then an echo RTT series
./netclient -mode sign -url ws://COSIGNER_HOST:8787 -token-file ./lab-token -p 44 -count 100 -out out.csv
./netclient -mode echo -url ws://COSIGNER_HOST:8787 -token-file ./lab-token -sizes 32,6144,16384 -count 30 -out echo.csv

# tables from the published data (no need to rerun anything)
python3 analysis/analyze_scenario.py data/v0.1/home-wifi "Home network, Wi-Fi"
python3 analysis/compare_scenarios.py

# v0.2 route scenarios
python3 analysis/analyze_routes.py data/v0.2/home-nginx-routes
python3 analysis/analyze_routes.py data/v0.2/hotspot-5g

# v0.3 second hotspot session
python3 analysis/analyze_routes.py data/v0.3/hotspot-5g-session2
python3 analysis/analyze_connprobe.py data/v0.3/hotspot-5g-session2
```

`netbench/campaign.py` is the campaign orchestrator and `netbench/pause_record.py` records the link state between blocks; both read the co-signer URL and SSH targets from environment variables (see the top of each file). The key material used in the harness is derived from a **public test seed**; never use it for anything real.

Local compute benchmarks: build upstream's `threshold-mldsa-bench` yourself and use `analysis/run_local_benchmarks.py` (see `docs/methodology.md`); baselines: `cd baselines && go test -bench . -count=10`.

## Known limitations

- Home measurements are from one home, one ISP, one Wi-Fi, one day (2026-11-29, 10:32–13:54 PST). Network quality varied during the campaign.
- One client machine and one VM model. Single run window for the Wi-Fi campaign.
- Dependence of round-trip time on message size: in v0.2 it shows up on a non-Cloudflare path too whenever the traffic crosses the home internet connection, so it is not specific to Cloudflare; **which link limits it is still open**, not a conclusion.
- v0.2 hotspot test: one phone, one carrier, one hour, a 2.4 GHz Wi-Fi link to the phone; route C with a new connection per signature failed in 47 % of chunk attempts for a reason we did not establish (the loss is before the reverse proxy). A second session the next night (v0.3) did **not** reproduce those failures (0 of 36), so this is one observation, not yet a property of the route.
- Key generation is a trusted-dealer split from a seed, not a distributed key generation. No WebAuthn integration yet.
- Mac-side compute in the network campaign is several times higher than in the isolated local benchmark; the cause is not established.
- AirDrop/Handoff state during the Wi-Fi campaign was not verified.

## Roadmap

1. WebAuthn/passkey integration.
2. Wired Ethernet with a good uplink (the reference scenario for this repository), and the hotspot test repeated with the phone on USB or on a second carrier.
3. Long-distance test (Uruguay).

## Author

Edry Garcia, Fennec IT LLC. Code in this repository: Apache-2.0 (see `LICENSE`, `NOTICE`).
