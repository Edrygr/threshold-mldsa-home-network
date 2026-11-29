package main

import (
	"fmt"

	"github.com/cloudflare/circl/sign/mldsa/mldsa44"
	"github.com/cloudflare/circl/sign/mldsa/mldsa65"
	"github.com/cloudflare/circl/sign/mldsa/mldsa87"
	"github.com/cloudflare/circl/sign/thmldsa/thmldsa44"
	"github.com/cloudflare/circl/sign/thmldsa/thmldsa65"
	"github.com/cloudflare/circl/sign/thmldsa/thmldsa87"
)

func main() {
	fmt.Println("mldsa44 pk", mldsa44.PublicKeySize, "sig", mldsa44.SignatureSize)
	fmt.Println("mldsa65 pk", mldsa65.PublicKeySize, "sig", mldsa65.SignatureSize)
	fmt.Println("mldsa87 pk", mldsa87.PublicKeySize, "sig", mldsa87.SignatureSize)
	fmt.Println("thmldsa44 pk", thmldsa44.PublicKeySize, "sig", thmldsa44.SignatureSize)
	fmt.Println("thmldsa65 pk", thmldsa65.PublicKeySize, "sig", thmldsa65.SignatureSize)
	fmt.Println("thmldsa87 pk", thmldsa87.PublicKeySize, "sig", thmldsa87.SignatureSize)
}
