// loginclient: emulated login ceremony. Challenge and assertion submission are round trips through /echo on the same route
// (the relying party is emulated); the verification runs on the Mac. Schemes: threshold ML-DSA-44 (2-of-2) or local ECDSA P-256.
// LAB TOOL: test keys only. Never persists or replays round state.
package main

import (
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha256"
	"encoding/csv"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/coder/websocket"

	"netbench/scheme"
)

func us(d time.Duration) string   { return fmt.Sprintf("%.1f", float64(d.Nanoseconds())/1000) }
func f64(d time.Duration) float64 { return float64(d.Nanoseconds()) / 1000 }

var forceIPv4 = true
var token string

func loadToken(path string) string {
	b, err := os.ReadFile(path)
	if err != nil {
		log.Fatalf("cannot read token file: %v", err)
	}
	return strings.TrimSpace(string(b))
}

type connInfo struct {
	c       *websocket.Conn
	connect time.Duration
	cfRay   string
	family  string
}

// dial opens a WebSocket (TCP[+TLS]+HTTP upgrade). A fresh transport per dial: never reuses connections.
func dial(ctx context.Context, url string) (*connInfo, error) {
	ci := &connInfo{}
	d := &net.Dialer{Timeout: 15 * time.Second}
	tr := &http.Transport{
		DisableKeepAlives:   true,
		TLSHandshakeTimeout: 15 * time.Second,
		DialContext: func(ctx context.Context, network, addr string) (net.Conn, error) {
			if forceIPv4 {
				network = "tcp4"
			}
			conn, err := d.DialContext(ctx, network, addr)
			if err == nil {
				if ta, ok := conn.RemoteAddr().(*net.TCPAddr); ok && ta.IP.To4() != nil {
					ci.family = "IPv4"
				} else {
					ci.family = "IPv6"
				}
			}
			return conn, err
		},
	}
	t0 := time.Now()
	c, resp, err := websocket.Dial(ctx, url, &websocket.DialOptions{
		HTTPClient:      &http.Client{Transport: tr},
		HTTPHeader:      http.Header{"Authorization": []string{"Bearer " + token}},
		CompressionMode: websocket.CompressionDisabled,
	})
	ci.connect = time.Since(t0)
	if err != nil {
		return nil, err
	}
	if resp != nil {
		ci.cfRay = resp.Header.Get("Cf-Ray")
	}
	c.SetReadLimit(1 << 20)
	ci.c = c
	return ci, nil
}


func must(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

func main() {
	home, _ := os.UserHomeDir()
	base := flag.String("url", "", "base URL")
	connMode := flag.String("conn", "open", "open | new")
	alg := flag.String("alg", "mldsa", "mldsa | ecdsa")
	count := flag.Int("count", 25, "logins")
	warm := flag.Int("warmup", 1, "warm-up logins (not recorded)")
	out := flag.String("out", "", "CSV file")
	tokenFile := flag.String("token-file", filepath.Join(home, ".mldsa-lab-token"), "file with the lab token")
	flag.Parse()
	token = loadToken(*tokenFile)
	ctx, cancel := context.WithTimeout(context.Background(), 6*time.Minute)
	defer cancel()
	base0 := strings.TrimRight(*base, "/")
	perLogin := *connMode == "new"
	sch, err := scheme.New(44, 2, 2, 0)
	must(err)
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	must(err)
	hello, _ := json.Marshal(map[string]any{"op": "hello", "p": 44, "t": 2, "n": 2})
	var rp, cs *connInfo
	openRP := func() { rp, err = dial(ctx, base0+"/echo"); must(err) }
	openCS := func() {
		cs, err = dial(ctx, base0+"/sign")
		must(err)
		must(cs.c.Write(ctx, websocket.MessageText, hello))
		_, data, err := cs.c.Read(ctx)
		must(err)
		if !strings.Contains(string(data), `"ok":true`) {
			log.Fatal("hello rejected")
		}
	}
	trip := func(payload []byte) []byte {
		must(rp.c.Write(ctx, websocket.MessageBinary, payload))
		_, data, err := rp.c.Read(ctx)
		must(err)
		return data
	}
	if !perLogin {
		openRP()
		if *alg == "mldsa" {
			openCS()
		}
	}
	f, err := os.Create(*out)
	must(err)
	defer f.Close()
	w := csv.NewWriter(f)
	defer w.Flush()
	w.Write([]string{"idx", "ok", "alg", "conn", "attempts", "connect_rp_us", "challenge_us", "connect_sign_us", "sign_us", "submit_us", "verify_us", "total_us", "bytes_tx", "bytes_rx", "start_unix_ms", "cf_ray"})
	sctx := []byte("lab-login")
	bad := 0
	for i := -*warm; i < *count; i++ {
		challenge := make([]byte, 32)
		_, err = rand.Read(challenge)
		must(err)
		var cRP, cCS time.Duration
		start := time.Now()
		if perLogin {
			openRP()
			cRP = rp.connect
		}
		t := time.Now()
		ch := trip(challenge)
		tCh := time.Since(t)
		tx, rx, att := 32, len(ch), 1
		var sig []byte
		ok := false
		var tSign time.Duration
		if *alg == "ecdsa" {
			t = time.Now()
			h := sha256.Sum256(ch)
			sig, err = ecdsa.SignASN1(rand.Reader, key, h[:])
			must(err)
			tSign = time.Since(t)
		} else {
			if perLogin {
				openCS()
				cCS = cs.connect
			}
			t = time.Now()
			bj, _ := json.Marshal(map[string]string{"op": "begin", "msg": hex.EncodeToString(ch), "ctx": hex.EncodeToString(sctx)})
			must(cs.c.Write(ctx, websocket.MessageText, bj))
			xc := func(typ byte, p []byte) []byte {
				must(cs.c.Write(ctx, websocket.MessageBinary, append([]byte{typ}, p...)))
				_, d, err := cs.c.Read(ctx)
				must(err)
				if len(d) < 9 || d[0] != typ {
					log.Fatal("protocol error")
				}
				tx += len(p) + 1
				rx += len(d)
				return d[1 : len(d)-8]
			}
			for att = 1; ; att++ {
				m1, err := sch.Round1()
				must(err)
				s1 := xc(1, m1)
				m2, err := sch.Round2(3, ch, sctx, [][]byte{m1, s1})
				must(err)
				s2 := xc(2, m2)
				m3, err := sch.Round3([][]byte{m2, s2})
				must(err)
				s3 := xc(3, m3)
				sig, ok = sch.Combine(ch, sctx, [][]byte{m2, s2}, [][]byte{m3, s3})
				if ok || att >= 570 {
					break
				}
			}
			tSign = time.Since(t)
		}
		t = time.Now()
		back := trip(sig)
		tSub := time.Since(t)
		tx += len(sig)
		rx += len(back)
		t = time.Now()
		if *alg == "ecdsa" {
			h := sha256.Sum256(challenge)
			ok = ecdsa.VerifyASN1(&key.PublicKey, h[:], back)
		} else {
			ok = ok && sch.Verify(challenge, sctx, back)
		}
		tVer := time.Since(t)
		total := time.Since(start)
		if !ok {
			bad++
		}
		if i >= 0 {
			w.Write([]string{fmt.Sprint(i), fmt.Sprint(ok), *alg, *connMode, fmt.Sprint(att), us(cRP), us(tCh), us(cCS), us(tSign), us(tSub), us(tVer), us(total), fmt.Sprint(tx), fmt.Sprint(rx), fmt.Sprint(start.UnixMilli()), rp.cfRay})
		}
		if perLogin {
			rp.c.CloseNow()
			if cs != nil {
				cs.c.CloseNow()
			}
		}
	}
	fmt.Printf("invalid logins: %d of %d\n", bad, *count+*warm)
}
