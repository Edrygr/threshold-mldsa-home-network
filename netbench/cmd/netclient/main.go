// netclient: party 0 (the Mac) of the lab threshold ML-DSA test, plus a WebSocket echo/RTT probe.
// LAB TOOL: test keys only. Never persists or replays round state.
package main

import (
	"context"
	"encoding/binary"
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
	"sort"
	"strconv"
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

func pct(v []float64, p float64) float64 {
	s := append([]float64(nil), v...)
	sort.Float64s(s)
	k := float64(len(s)-1) * p / 100
	f := int(k)
	c := f + 1
	if c >= len(s) {
		c = len(s) - 1
	}
	return s[f] + (s[c]-s[f])*(k-float64(f))
}

func summary(name, unit string, v []float64) {
	if len(v) == 0 {
		return
	}
	sum := 0.0
	for _, x := range v {
		sum += x
	}
	f := "%.0f"
	if unit == "" {
		f = "%.2f"
	}
	fmt.Printf("%-26s n=%d mean="+f+unit+" min="+f+" p50="+f+" p95="+f+" p99="+f+" max="+f+"\n", name, len(v), sum/float64(len(v)),
		pct(v, 0), pct(v, 50), pct(v, 95), pct(v, 99), pct(v, 100))
}

func colo(ray string) string {
	if i := strings.LastIndex(ray, "-"); i >= 0 {
		return ray[i+1:]
	}
	return ""
}

func openCSV(path string, header []string) (*csv.Writer, func()) {
	if path == "" {
		return nil, func() {}
	}
	f, err := os.Create(path)
	if err != nil {
		log.Fatal(err)
	}
	w := csv.NewWriter(f)
	w.Write(header)
	return w, func() { w.Flush(); f.Close() }
}

func main() {
	home, _ := os.UserHomeDir()
	mode := flag.String("mode", "sign", "sign | echo")
	base := flag.String("url", "", "base URL, e.g. wss://cosigner.example.com or ws://COSIGNER_HOST:8787")
	tokenFile := flag.String("token-file", filepath.Join(home, ".mldsa-lab-token"), "file with the lab token")
	connMode := flag.String("conn", "open", "open = one connection reused; new = a new connection per signature/echo sample")
	p := flag.Int("p", 44, "ML-DSA parameter set: 44, 65 or 87")
	n := flag.Int("n", 2, "total parties (threshold is fixed at 2)")
	count := flag.Int("count", 20, "number of signatures / echo samples per size")
	warm := flag.Int("warmup", 3, "warm-up operations (not recorded)")
	sizes := flag.String("sizes", "32", "echo payload sizes in bytes, comma separated")
	out := flag.String("out", "", "CSV file for per-operation results")
	ipv4 := flag.Bool("ipv4", true, "force IPv4 for all connections")
	gap := flag.Duration("gap", 0, "echo mode: pause before every sample, warm-up included (spaced mode); 0 = back-to-back burst")
	timing := flag.Bool("timing", false, "echo mode: use /echot; the cosigner prepends 24 bytes (recv ns, send ns, proc ns) to the echoed payload")
	flag.Parse()
	if *base == "" {
		log.Fatal("-url is required")
	}
	forceIPv4 = *ipv4
	token = loadToken(*tokenFile)
	ctx := context.Background()
	base0 := strings.TrimRight(*base, "/")
	perSig := *connMode == "new"

	if *mode == "echo" {
		w, closeCSV := openCSV(*out, []string{"size", "idx", "rtt_us", "connect_us", "cf_ray", "family", "t_send_ns", "t_recv_ns", "srv_recv_ns", "srv_send_ns", "srv_proc_ns", "gap_ms"})
		defer closeCSV()
		for _, ss := range strings.Split(*sizes, ",") {
			size, _ := strconv.Atoi(strings.TrimSpace(ss))
			payload := make([]byte, size)
			var rtts, conns []float64
			var ci *connInfo
			var err error
			rays := map[string]int{}
			ep := "/echo"
			if *timing {
				ep = "/echot"
			}
			if !perSig {
				if ci, err = dial(ctx, base0+ep); err != nil {
					log.Fatalf("dial: %v", err)
				}
				rays[colo(ci.cfRay)]++
				conns = append(conns, f64(ci.connect))
			}
			for i := -*warm; i < *count; i++ {
				if perSig {
					if ci, err = dial(ctx, base0+ep); err != nil {
						log.Fatalf("dial: %v", err)
					}
				}
				if *gap > 0 {
					time.Sleep(*gap)
				}
				t0 := time.Now()
				if err := ci.c.Write(ctx, websocket.MessageBinary, payload); err != nil {
					log.Fatal(err)
				}
				_, resp, err := ci.c.Read(ctx)
				if err != nil {
					log.Fatal(err)
				}
				tr := time.Now()
				d := tr.Sub(t0)
				var sRecv, sSend, sProc string
				if *timing && len(resp) >= 24 {
					sRecv = fmt.Sprint(binary.BigEndian.Uint64(resp[0:8]))
					sSend = fmt.Sprint(binary.BigEndian.Uint64(resp[8:16]))
					sProc = fmt.Sprint(binary.BigEndian.Uint64(resp[16:24]))
				}
				if i >= 0 {
					rtts = append(rtts, f64(d))
					if perSig {
						conns = append(conns, f64(ci.connect))
						rays[colo(ci.cfRay)]++
					}
					if w != nil {
						w.Write([]string{fmt.Sprint(size), fmt.Sprint(i), us(d), us(ci.connect), ci.cfRay, ci.family, fmt.Sprint(t0.UnixNano()), fmt.Sprint(tr.UnixNano()), sRecv, sSend, sProc, fmt.Sprint(gap.Milliseconds())})
					}
				}
				if perSig {
					ci.c.CloseNow()
				}
			}
			if !perSig {
				ci.c.CloseNow()
			}
			summary(fmt.Sprintf("echo RTT %d B", size), " µs", rtts)
			summary("connect+upgrade", " µs", conns)
			fmt.Printf("family=%s colos=%v\n", ci.family, rays)
		}
		return
	}

	// ---- sign mode: we are party 0, the cosigner is party 1 ----
	sch, err := scheme.New(*p, 2, *n, 0)
	if err != nil {
		log.Fatal(err)
	}
	var ci *connInfo
	hello, _ := json.Marshal(map[string]any{"op": "hello", "p": *p, "t": 2, "n": *n})
	doHello := func() {
		c := ci.c
		c.Write(ctx, websocket.MessageText, hello)
		if _, data, err := c.Read(ctx); err != nil || !strings.Contains(string(data), `"ok":true`) {
			log.Fatalf("hello rejected: %v %s", err, data)
		}
	}
	if !perSig {
		if ci, err = dial(ctx, base0+"/sign"); err != nil {
			log.Fatalf("dial: %v", err)
		}
		doHello()
		fmt.Printf("connect+upgrade: %s µs  family=%s  cf-ray colo=%q (ML-DSA-%d, 2-of-%d, conn=open)\n", us(ci.connect), ci.family, colo(ci.cfRay), *p, *n)
	}
	w, closeCSV := openCSV(*out, []string{"idx", "ok", "attempts", "connect_us", "total_us", "net_r1_us", "net_r2_us", "net_r3_us", "mac_compute_us", "server_compute_us", "verify_us", "bytes_tx", "bytes_rx", "cf_ray", "family"})
	defer closeCSV()

	exchange := func(typ byte, payload []byte) ([]byte, time.Duration, time.Duration, int, int) {
		frame := append([]byte{typ}, payload...)
		t0 := time.Now()
		if err := ci.c.Write(ctx, websocket.MessageBinary, frame); err != nil {
			log.Fatal(err)
		}
		_, data, err := ci.c.Read(ctx)
		d := time.Since(t0)
		if err != nil || len(data) < 9 || data[0] != typ {
			log.Fatalf("protocol error in round %d: %v", typ, err)
		}
		srv := time.Duration(binary.BigEndian.Uint64(data[len(data)-8:]))
		return data[1 : len(data)-8], d, srv, len(frame), len(data)
	}

	act := uint8(3)
	var totals, nets, attempts, conns []float64
	rays := map[string]int{}
	failed := 0
	for i := -*warm; i < *count; i++ {
		msg := []byte(fmt.Sprintf("lab message %d", i))
		sctx := []byte("lab")
		t0 := time.Now()
		if perSig {
			if ci, err = dial(ctx, base0+"/sign"); err != nil {
				log.Fatalf("dial: %v", err)
			}
			doHello()
		}
		bj, _ := json.Marshal(map[string]string{"op": "begin", "msg": hex.EncodeToString(msg), "ctx": hex.EncodeToString(sctx)})
		ci.c.Write(ctx, websocket.MessageText, bj) // ordered after hello, no ack needed
		var net1, net2, net3, comp, srvc time.Duration
		var tx, rx, att int
		var sig []byte
		ok := false
		for att = 1; att <= 570 && !ok; att++ {
			ts := time.Now()
			m1, err := sch.Round1()
			comp += time.Since(ts)
			if err != nil {
				log.Fatal(err)
			}
			s1, d, sv, a, b := exchange(1, m1)
			net1 += d
			srvc += sv
			tx += a
			rx += b
			ts = time.Now()
			m2, err := sch.Round2(act, msg, sctx, [][]byte{m1, s1})
			comp += time.Since(ts)
			if err != nil {
				log.Fatal(err)
			}
			s2, d, sv, a, b := exchange(2, m2)
			net2 += d
			srvc += sv
			tx += a
			rx += b
			ts = time.Now()
			m3, err := sch.Round3([][]byte{m2, s2})
			comp += time.Since(ts)
			if err != nil {
				log.Fatal(err)
			}
			s3, d, sv, a, b := exchange(3, m3)
			net3 += d
			srvc += sv
			tx += a
			rx += b
			ts = time.Now()
			sig, ok = sch.Combine(msg, sctx, [][]byte{m2, s2}, [][]byte{m3, s3})
			comp += time.Since(ts)
		}
		att--
		total := time.Since(t0) // from start (incl. connection set-up when conn=new) to a combined signature
		tv := time.Now()
		valid := ok && sch.Verify(msg, sctx, sig)
		vd := time.Since(tv)
		if !valid {
			failed++
			fmt.Printf("signature %d NOT valid\n", i)
		}
		cd := time.Duration(0)
		if perSig {
			cd = ci.connect
		}
		if i >= 0 {
			totals = append(totals, f64(total))
			nets = append(nets, f64(net1+net2+net3))
			attempts = append(attempts, float64(att))
			if perSig {
				conns = append(conns, f64(cd))
			}
			rays[colo(ci.cfRay)]++
			if w != nil {
				w.Write([]string{fmt.Sprint(i), fmt.Sprint(valid), fmt.Sprint(att), us(cd), us(total), us(net1), us(net2), us(net3), us(comp), us(srvc), us(vd), fmt.Sprint(tx), fmt.Sprint(rx), ci.cfRay, ci.family})
			}
		}
		if perSig {
			ci.c.CloseNow()
		}
	}
	summary("sign total", " µs", totals)
	summary("network wait (3 rounds)", " µs", nets)
	summary("attempts", "", attempts)
	if perSig {
		summary("connect+upgrade", " µs", conns)
	}
	fmt.Printf("colos=%v family=%s invalid signatures: %d of %d\n", rays, ci.family, failed, *count+*warm)
	if !perSig {
		ci.c.CloseNow()
	}
}
