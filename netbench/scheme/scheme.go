// Package scheme: thin adapters over the public API of the upstream threshold ML-DSA packages
// (thmldsa44/65/87). No cryptography is implemented here. Round states are kept in memory only,
// are single use (the library also enforces this) and are never persisted or replayed.
package scheme

import (
	"crypto/sha256"
	"fmt"
)

// Scheme is one party's view of a t-of-n threshold ML-DSA signing session.
type Scheme interface {
	Round1() ([]byte, error)
	Round2(act uint8, msg, ctx []byte, msgs1 [][]byte) ([]byte, error)
	Round3(msgs2 [][]byte) ([]byte, error)
	Combine(msg, ctx []byte, msgs2, msgs3 [][]byte) ([]byte, bool)
	Verify(msg, ctx, sig []byte) bool
	Reset() // drops any pending (unused) round state
	SigSize() int
	PubKeySize() int
}

// TestSeed derives the public, constant TEST seed for a configuration. Keys derived from it are
// NOT secret: anybody can compute them. They exist only so that both machines of the lab share a
// key without any key material being transported. Never use them for anything real.
func TestSeed(p, t, n int) [32]byte {
	return sha256.Sum256([]byte(fmt.Sprintf("mldsa-lab TEST seed v1 p=%d t=%d n=%d", p, t, n)))
}

// New builds party `id` (0 = Mac/client, 1 = cosigner) of a t-of-n scheme for ML-DSA-<p>.
func New(p, t, n, id int) (Scheme, error) {
	if t < 2 || n < t || n > 6 || id < 0 || id >= n {
		return nil, fmt.Errorf("bad configuration t=%d n=%d id=%d", t, n, id)
	}
	seed := TestSeed(p, t, n)
	switch p {
	case 44:
		return new44(uint8(t), uint8(n), seed, id)
	case 65:
		return new65(uint8(t), uint8(n), seed, id)
	case 87:
		return new87(uint8(t), uint8(n), seed, id)
	}
	return nil, fmt.Errorf("unsupported parameter set %d", p)
}
