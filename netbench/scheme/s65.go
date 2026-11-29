package scheme

import (
	"errors"

	"github.com/cloudflare/circl/sign/thmldsa/thmldsa65"
)

type s65 struct {
	params *thmldsa65.ThresholdParams
	pk     *thmldsa65.PublicKey
	sk     thmldsa65.PrivateKey
	st1    thmldsa65.StRound1
	st2    thmldsa65.StRound2
	have1  bool
	have2  bool
}

func new65(t, n uint8, seed [32]byte, id int) (Scheme, error) {
	params, err := thmldsa65.GetThresholdParams(t, n)
	if err != nil {
		return nil, err
	}
	pk, sks := thmldsa65.NewThresholdKeysFromSeed(&seed, params)
	return &s65{params: params, pk: pk, sk: sks[id]}, nil
}

func (s *s65) Round1() ([]byte, error) {
	msg, st, err := thmldsa65.Round1(&s.sk, s.params)
	if err != nil {
		return nil, err
	}
	s.st1, s.have1, s.have2 = st, true, false
	return msg, nil
}

func (s *s65) Round2(act uint8, msg, ctx []byte, msgs1 [][]byte) ([]byte, error) {
	if !s.have1 {
		return nil, errors.New("round1 state missing or already used")
	}
	s.have1 = false // single use
	out, st2, err := thmldsa65.Round2(&s.sk, act, msg, ctx, msgs1, &s.st1, s.params)
	if err != nil {
		return nil, err
	}
	s.st2, s.have2 = st2, true
	return out, nil
}

func (s *s65) Round3(msgs2 [][]byte) ([]byte, error) {
	if !s.have2 {
		return nil, errors.New("round2 state missing or already used")
	}
	s.have2 = false // single use
	return thmldsa65.Round3(&s.sk, msgs2, &s.st2, s.params)
}

func (s *s65) Combine(msg, ctx []byte, msgs2, msgs3 [][]byte) ([]byte, bool) {
	sig := make([]byte, thmldsa65.SignatureSize)
	ok := thmldsa65.Combine(s.pk, msg, ctx, msgs2, msgs3, sig, s.params)
	return sig, ok
}

func (s *s65) Verify(msg, ctx, sig []byte) bool { return thmldsa65.Verify(s.pk, msg, ctx, sig) }
func (s *s65) Reset()                           { s.have1, s.have2 = false, false }
func (s *s65) SigSize() int                     { return thmldsa65.SignatureSize }
func (s *s65) PubKeySize() int                  { return thmldsa65.PublicKeySize }
