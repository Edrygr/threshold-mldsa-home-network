# Threat model

**To be written.** This is a measurement project; there is no threat model yet and none should be assumed.

Open items for the passkey direction, to be worked out before any security claim is made:
- What the co-signer is trusted for (availability only, or also authorization policy), and what a compromised co-signer or a compromised client can and cannot do.
- Share storage on the client (secure hardware vs. software) and on the co-signer; key generation without a trusted dealer (the prototype uses a trusted-dealer split from a seed).
- Single-use signing state (see the upstream warning) under crashes, restarts and replicated co-signers.
- Transport authentication between client and co-signer (the lab harness only uses a shared bearer token over a tunnel or a reverse proxy and is **not** a design for that).
- Integration with WebAuthn/FIDO2 and what a relying party sees (a standard ML-DSA signature).

Nothing in this repository is a security claim. The harness uses a public test seed and a shared lab token.
