# All measurements in one place (generated; do not edit)

One file per day and kind: `signatures-DATE.csv.gz`, `logins-DATE.csv.gz`, `echo-DATE.csv.gz`. `sessions.csv` summarises by date and hour.

Totals: 302856 signatures, 47120 logins, 63303 echo samples.

- `netem_rtt_ms`, `netem_bw_mbit`, `netem_loss_pct` (campaign `netem`, network `home-wifi-lan-netem`): the Mac signs against the home cosigner VM over the LAN while the VM adds a delay (total added round trip, half per direction), a rate limit and a packet loss (per direction) to TCP port 8787 only (tc netem + ifb). Empty = no emulation. `n0-b0-l0` = unshaped reference. Route `lan-new` = new connection per signature.
- `date`/`time` are US Pacific time. For rows without their own timestamp they are the END of the chunk that contains the row.
- `blocks.csv` lists every attempted block, including failed ones (`rc` != 0, e.g. connection timeouts). Failed blocks have no rows in the sample files: report failure rates from here.
- `cellular-usb-lte` = phone restricted to LTE; its status bar showed "5GE" (a carrier label for LTE Advanced, which is 4G, not 5G). `cellular-usb` = phone on automatic 5G setting; the radio technology in use was not logged.
- `status`: `ok`, `pilot` (method checks) or `excluded` (aborted or discarded runs). Analyse `ok` rows; others are kept for transparency.
- `network`: rows from different networks, transports (USB vs Wi-Fi hotspot) or campaigns are different conditions; do not pool them without saying so.
- Logins are an EMULATED ceremony: challenge and signature submission are echo round trips on the same route and verification runs on the client. No browser, WebAuthn, user interaction or separate relying-party server.
- `ecdsa-p256` logins sign locally with one key (baseline); `threshold-mldsa44` logins sign 2-of-2 with the remote cosigner.
