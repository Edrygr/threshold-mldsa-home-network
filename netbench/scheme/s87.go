package scheme

import (
	"errors"

	"github.com/cloudflare/circl/sign/thmldsa/thmldsa87"
)

type s87 struct {
	params *thmldsa87.ThresholdParams
	pk     *thmldsa87.PublicKey
	sk     thmldsa87.PrivateKey
	st1    thmldsa87.StRound1
	st2    thmldsa87.StRound2
	have1  bool
	have2  bool
}

func new87(t, n uint8, seed [32]byte, id int) (Scheme, error) {
	params, err := thmldsa87.GetThresholdParams(t, n)
	if err != nil {
		return nil, err
	}
	pk, sks := thmldsa87.NewThresholdKeysFromSeed(&seed, params)
	return &s87{params: params, pk: pk, sk: sks[id]}, nil
}

func (s *s87) Round1() ([]byte, error) {
	msg, st, err := thmldsa87.Round1(&s.sk, s.params)
	if err != nil {
		return nil, err
	}
	s.st1, s.have1, s.have2 = st, true, false
	return msg, nil
}

func (s *s87) Round2(act uint8, msg, ctx []byte, msgs1 [][]byte) ([]byte, error) {
	if !s.have1 {
		return nil, errors.New("round1 state missing or already used")
	}
	s.have1 = false // single use
	out, st2, err := thmldsa87.Round2(&s.sk, act, msg, ctx, msgs1, &s.st1, s.params)
	if err != nil {
		return nil, err
	}
	s.st2, s.have2 = st2, true
	return out, nil
}

func (s *s87) Round3(msgs2 [][]byte) ([]byte, error) {
	if !s.have2 {
		return nil, errors.New("round2 state missing or already used")
	}
	s.have2 = false // single use
	return thmldsa87.Round3(&s.sk, msgs2, &s.st2, s.params)
}

func (s *s87) Combine(msg, ctx []byte, msgs2, msgs3 [][]byte) ([]byte, bool) {
	sig := make([]byte, thmldsa87.SignatureSize)
	ok := thmldsa87.Combine(s.pk, msg, ctx, msgs2, msgs3, sig, s.params)
	return sig, ok
}

func (s *s87) Verify(msg, ctx, sig []byte) bool { return thmldsa87.Verify(s.pk, msg, ctx, sig) }
func (s *s87) Reset()                           { s.have1, s.have2 = false, false }
func (s *s87) SigSize() int                     { return thmldsa87.SignatureSize }
func (s *s87) PubKeySize() int                  { return thmldsa87.PublicKeySize }
