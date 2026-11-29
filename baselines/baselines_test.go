package baselines

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha256"
	"testing"

	"github.com/cloudflare/circl/sign/mldsa/mldsa44"
	"github.com/cloudflare/circl/sign/mldsa/mldsa65"
	"github.com/cloudflare/circl/sign/mldsa/mldsa87"
)

var msg = []byte("message")
var ctx = make([]byte, 8)

func BenchmarkECDSAP256(b *testing.B) {
	b.Run("keygen", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if _, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader); err != nil {
				b.Fatal(err)
			}
		}
	})
	k, _ := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	h := sha256.Sum256(msg)
	sig, _ := ecdsa.SignASN1(rand.Reader, k, h[:])
	b.Run("sign", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if _, err := ecdsa.SignASN1(rand.Reader, k, h[:]); err != nil {
				b.Fatal(err)
			}
		}
	})
	b.Run("verify", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if !ecdsa.VerifyASN1(&k.PublicKey, h[:], sig) {
				b.Fatal("verify failed")
			}
		}
	})
}

func BenchmarkMLDSA44(b *testing.B) {
	b.Run("keygen", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if _, _, err := mldsa44.GenerateKey(rand.Reader); err != nil {
				b.Fatal(err)
			}
		}
	})
	pk, sk, _ := mldsa44.GenerateKey(rand.Reader)
	var sig [mldsa44.SignatureSize]byte
	b.Run("sign", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if err := mldsa44.SignTo(sk, msg, ctx, true, sig[:]); err != nil {
				b.Fatal(err)
			}
		}
	})
	_ = mldsa44.SignTo(sk, msg, ctx, true, sig[:])
	b.Run("verify", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if !mldsa44.Verify(pk, msg, ctx, sig[:]) {
				b.Fatal("verify failed")
			}
		}
	})
}

func BenchmarkMLDSA65(b *testing.B) {
	b.Run("keygen", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if _, _, err := mldsa65.GenerateKey(rand.Reader); err != nil {
				b.Fatal(err)
			}
		}
	})
	pk, sk, _ := mldsa65.GenerateKey(rand.Reader)
	var sig [mldsa65.SignatureSize]byte
	b.Run("sign", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if err := mldsa65.SignTo(sk, msg, ctx, true, sig[:]); err != nil {
				b.Fatal(err)
			}
		}
	})
	_ = mldsa65.SignTo(sk, msg, ctx, true, sig[:])
	b.Run("verify", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if !mldsa65.Verify(pk, msg, ctx, sig[:]) {
				b.Fatal("verify failed")
			}
		}
	})
}

func BenchmarkMLDSA87(b *testing.B) {
	b.Run("keygen", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if _, _, err := mldsa87.GenerateKey(rand.Reader); err != nil {
				b.Fatal(err)
			}
		}
	})
	pk, sk, _ := mldsa87.GenerateKey(rand.Reader)
	var sig [mldsa87.SignatureSize]byte
	b.Run("sign", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if err := mldsa87.SignTo(sk, msg, ctx, true, sig[:]); err != nil {
				b.Fatal(err)
			}
		}
	})
	_ = mldsa87.SignTo(sk, msg, ctx, true, sig[:])
	b.Run("verify", func(b *testing.B) {
		for i := 0; i < b.N; i++ {
			if !mldsa87.Verify(pk, msg, ctx, sig[:]) {
				b.Fatal("verify failed")
			}
		}
	})
}
