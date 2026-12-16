# All measurements in one place (generated; do not edit)

One file per day and kind: `signatures-DATE.csv.gz`, `logins-DATE.csv.gz`, `echo-DATE.csv.gz`. `sessions.csv` summarises by date and hour.

Totals: 77716 signatures, 45 logins, 51603 echo samples.

- `date`/`time` are US Pacific time. For rows without their own timestamp they are the END of the chunk that contains the row.
- `status`: `ok`, `pilot` (method checks) or `excluded` (aborted or discarded runs). Analyse `ok` rows; others are kept for transparency.
- `network`: rows from different networks, transports (USB vs Wi-Fi hotspot) or campaigns are different conditions; do not pool them without saying so.
- Logins are an EMULATED ceremony: challenge and signature submission are echo round trips on the same route and verification runs on the client. No browser, WebAuthn, user interaction or separate relying-party server.
- `ecdsa-p256` logins sign locally with one key (baseline); `threshold-mldsa44` logins sign 2-of-2 with the remote cosigner.
