# Methodology

All of this is preliminary. The scheme and implementation are upstream's (Threshold-ML-DSA, commit `66e269e75dd8f5d722675a3d276a1aedc58bc4ef`), used unmodified and pinned as a Go module.

## 1. Definitions

| Term | Meaning |
|---|---|
| attempt | one run of the 3 signing rounds; a signature needs several until rejection sampling accepts (attempts = rejections + 1) |
| Mac side / client side | the client's own Round1/2/3 work + `Combine`, summed over attempts |
| co-signer side | the co-signer's Round1/2/3 work, summed over attempts, measured by the co-signer itself (8-byte nanosecond counter appended to every reply) |
| total time | wall time of one signature at the client, from the first message to a verified signature, including retries; for "new connection" scenarios including connection setup |
| network wait | per round, time at the client between sending a request and receiving the reply, minus the co-signer's reported compute |
| percentiles | computed over all pooled signatures of a cell, not as averages of per-run percentiles |

## 2. Pure compute

Upstream's `threshold-mldsa-bench` (`type=d`), unmodified, built as `thbench`, normal scheduling priority, both parties sequentially in one process. `analysis/run_local_benchmarks.py` is the factorial driver: power state as block (plugged in, battery, battery + Low Power Mode), configuration x load (0 or 4 busy-loop processes), 80 repetitions x 200 signatures per main cell, randomized order inside a block, thermal guard, per-run metadata. No QoS or background-priority tricks. Baselines: `baselines/baselines_test.go` (`go test -bench . -count=10`, median of runs), ECDSA P-256 from the Go standard library and single-party ML-DSA from the pinned upstream tree.

## 3. Network tests

- **Harness:** `netbench/cmd/cosigner` (server, party 1) and `netbench/cmd/netclient` (client, party 0). WebSocket (compression off); binary frames `[type][payload]`, 3 round trips per attempt; replies append the server's compute time. Fresh round state for every attempt; state is never persisted or replayed. Keys derive from a **public test seed**; a shared bearer token is required and compared in constant time. The co-signer listens on loopback unless explicitly allowed.
- **Paths:** direct (same network), Cloudflare Tunnel with one open connection, Cloudflare Tunnel with a new connection per signature. IPv4 forced.
- **Campaign** (`netbench/campaign.py`): 3 runs x 1000 signatures per configuration (ML-DSA-44/65/87 x 3 paths = 9 configurations); each run's configurations are split into blocks of 25 signatures and **all blocks of a run are shuffled** into one random order, so paths are interleaved. 1 warm-up signature per block, not recorded. Echo probes (32/5888/4608 B) between blocks. Host and VM CPU sampled every 5 s by read-only commands. Resumable; aborts if the expected network interface changes.
- **Recording between blocks** (`netbench/pause_record.py`): at the start, at about 75 % and at the end, the campaign process is paused between blocks (the measuring block always finishes first; nothing else measures), and the script records Apple `networkQuality -v`, the Wi-Fi link (`system_profiler SPAirPortDataType`), the Mac state, and an echo series at 32 B / 6144 B / 16384 B (30 samples) over both paths.
- **Model check:** measured median vs compute + attempts x RTTs (model A: 3 x RTT at 32 B; model B: RTTs interpolated at the real round sizes). Used as a diagnostic, not as a result.

## 3b. v0.2 routes (reverse proxy) and adding a scenario

- **Routes:** `lan` (Wi-Fi straight to the VM, reference); **B** = DNS record proxied by Cloudflare → home public IP → reverse proxy → VM; **C** = DNS only → home public IP → reverse proxy → VM; `open` = one connection reused, `new` = a new connection per signature.
- **Where the client is matters:** inside the house, route C is a router NAT hairpin and does not cross the home internet connection. Outside the house (phone hotspot) it does. Every v0.2 table states which.
- **Campaign scripts:** same design as v0.1 (blocks of 25 shuffled across routes, 1 warm-up per block, echo probes between blocks, records at the start, ~75 % and the end). A campaign is resumable, and chunk attempts that fail to connect are repeated and counted (`failures.csv`).
- **Adding a scenario:** (1) run a campaign that writes one CSV per block of signatures (`r<run>-p<param>-<route>-c<k>.csv`), `meta.csv` (one row per attempt) and echo probes; (2) record `networkQuality`, the Wi-Fi link and the echo series at the start, ~75 % and the end; (3) sanitize (section 4); (4) put the result in `data/<version>/<scenario>/` with a `metadata.json` that lists `routes`; (5) run `python3 analysis/analyze_routes.py data/<version>/<scenario>`; (6) add the same tables, with the condition in each title, to `RESULTS-PRELIMINARY.md` and a row to its changelog.

## 4. Sanitization of published data

Per-signature CSVs are published as measured. The Cloudflare `cf-ray` is reduced to its edge code (e.g. `LAS`). `networkQuality` and Wi-Fi records are reduced to capacities and link parameters. Host/VM CPU logs are published only as summaries. Hostnames, IP addresses, SSH details, tokens and network names are not published. For v0.2 the failed-attempt logs are reduced to a cause category (`failures.csv`), and the location of the hotspot is given only as a mobile carrier in the same metro area.

## 5. How to add a new scenario

1. Create `data/<version>/<scenario>/` (for example `data/v0.2/home-wired/`). Never overwrite earlier versions.
2. Put in it: `chunks/*.csv` (per-signature results, names `r<run>-p<44|65|87>-<lan|cf-open|cf-new>-c<chunk>.csv`), `meta.csv`, `probes/`, `echo-series/echo-<start|at75pct|end>-<stamp>-<lan|cf-open>.csv`, `network_quality.csv` (`moment,time_pst,uplink_mbps,downlink_mbps`), `cpu_summary.csv`, and `wifi.csv` if Wi-Fi.
3. Add `metadata.json` with at least: `scenario`, `version`, `date`, `network_type` (Wi-Fi/wired and link details), uplink/downlink (and how measured), Wi-Fi details if any, host CPU usage, `upstream_commit`, and any notes on conditions that were not controlled or verified.
4. Run `python3 analysis/analyze_scenario.py data/<version>/<scenario> "<label>"`; it writes `analysis.md` with the same tables and the same conditions for every scenario.
5. Run `python3 analysis/compare_scenarios.py` to regenerate the side-by-side comparison.
6. Add a line to the changelog at the top of `RESULTS-PRELIMINARY.md` and tag a new release. Posts and papers cite a tag, so published numbers never change.
