// cosigner: party 1 of a 2-of-n threshold ML-DSA signing session, served over WebSocket.
// LAB TOOL: test keys only (see scheme.TestSeed), a shared lab token is required on every
// connection, state is in memory only and single use. Listens on localhost by default.
package main

import (
	"context"
	"crypto/subtle"
	"encoding/binary"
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
	"sync/atomic"
	"time"

	"github.com/coder/websocket"

	"netbench/scheme"
)

const serverID = 1

var (
	token    []byte
	sem      chan struct{}
	sessions atomic.Int64
)

func loadToken(path string) []byte {
	b, err := os.ReadFile(path)
	if err != nil {
		log.Fatalf("cannot read token file: %v", err)
	}
	t := strings.TrimSpace(string(b))
	if len(t) < 32 {
		log.Fatalf("token in %s is too short (need >= 32 chars)", path)
	}
	return []byte(t)
}

func auth(h http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		got := strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
		if subtle.ConstantTimeCompare([]byte(got), token) != 1 {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		h(w, r)
	}
}

type hello struct {
	Op string `json:"op"`
	P  int    `json:"p"`
	T  int    `json:"t"`
	N  int    `json:"n"`
}
type begin struct {
	Op  string `json:"op"`
	Msg string `json:"msg"`
	Ctx string `json:"ctx"`
}

func accept(w http.ResponseWriter, r *http.Request) (*websocket.Conn, func(), bool) {
	select {
	case sem <- struct{}{}:
	default:
		http.Error(w, "busy", http.StatusServiceUnavailable)
		return nil, nil, false
	}
	c, err := websocket.Accept(w, r, &websocket.AcceptOptions{CompressionMode: websocket.CompressionDisabled})
	if err != nil {
		<-sem
		return nil, nil, false
	}
	c.SetReadLimit(1 << 20)
	sessions.Add(1)
	return c, func() { c.CloseNow(); sessions.Add(-1); <-sem }, true
}

func readCtx(r *http.Request) (context.Context, context.CancelFunc) {
	return context.WithTimeout(r.Context(), 60*time.Second) // idle timeout per frame
}

func echo(w http.ResponseWriter, r *http.Request) {
	c, done, ok := accept(w, r)
	if !ok {
		return
	}
	defer done()
	for {
		ctx, cancel := readCtx(r)
		typ, data, err := c.Read(ctx)
		if err != nil {
			cancel()
			return
		}
		err = c.Write(ctx, typ, data)
		cancel()
		if err != nil {
			return
		}
	}
}

// echot: like echo, but the reply is [recv ns][send ns][proc ns] (3 x uint64 big endian) + the payload.
// recv = wall clock right after the frame was read, send = right before the reply is written, proc = send - recv
// (monotonic). Optional per-message log (-timelog): recv, send, write-done (ns), payload size. No secrets.
var timelog *os.File

func echot(w http.ResponseWriter, r *http.Request) {
	c, done, ok := accept(w, r)
	if !ok {
		return
	}
	defer done()
	for {
		ctx, cancel := readCtx(r)
		typ, data, err := c.Read(ctx)
		if err != nil {
			cancel()
			return
		}
		tRecv := time.Now()
		out := make([]byte, 24+len(data))
		copy(out[24:], data)
		tSend := time.Now()
		binary.BigEndian.PutUint64(out[0:], uint64(tRecv.UnixNano()))
		binary.BigEndian.PutUint64(out[8:], uint64(tSend.UnixNano()))
		binary.BigEndian.PutUint64(out[16:], uint64(tSend.Sub(tRecv).Nanoseconds()))
		err = c.Write(ctx, typ, out)
		if timelog != nil {
			fmt.Fprintf(timelog, "%d,%d,%d,%d\n", tRecv.UnixNano(), tSend.UnixNano(), time.Now().UnixNano(), len(data))
		} else {
			log.Printf("echot recv_ns=%d send_ns=%d done_ns=%d size=%d", tRecv.UnixNano(), tSend.UnixNano(), time.Now().UnixNano(), len(data)) // journal; payload not logged
		}
		cancel()
		if err != nil {
			return
		}
	}
}

func sign(w http.ResponseWriter, r *http.Request) {
	c, done, ok := accept(w, r)
	if !ok {
		return
	}
	defer done()

	ctx, cancel := readCtx(r)
	_, data, err := c.Read(ctx)
	cancel()
	var h hello
	if err != nil || json.Unmarshal(data, &h) != nil || h.Op != "hello" || h.T != 2 || h.N < 2 || h.N > 6 {
		c.Close(websocket.StatusPolicyViolation, "bad hello")
		return
	}
	sch, err := scheme.New(h.P, h.T, h.N, serverID)
	if err != nil {
		c.Close(websocket.StatusPolicyViolation, "unsupported configuration")
		return
	}
	ctx, cancel = readCtx(r)
	reply, _ := json.Marshal(map[string]any{"op": "hello", "ok": true, "sig_size": sch.SigSize(), "pk_size": sch.PubKeySize()})
	err = c.Write(ctx, websocket.MessageText, reply)
	cancel()
	if err != nil {
		return
	}

	act := uint8((1 << h.T) - 1)
	var msg, sctx []byte
	var msgs1, msgs2 [][]byte
	for {
		ctx, cancel := readCtx(r)
		typ, data, err := c.Read(ctx)
		if err != nil {
			cancel()
			return // connection gone: any pending round state is simply dropped
		}
		var out []byte
		tcomp := time.Now() // server compute time of this round is appended (8 bytes, ns) to the reply
		switch {
		case typ == websocket.MessageText:
			var b begin
			if json.Unmarshal(data, &b) != nil || b.Op != "begin" {
				cancel()
				c.Close(websocket.StatusPolicyViolation, "bad begin")
				return
			}
			if msg, err = hex.DecodeString(b.Msg); err != nil {
				cancel()
				return
			}
			if sctx, err = hex.DecodeString(b.Ctx); err != nil {
				cancel()
				return
			}
			sch.Reset()
			cancel()
			continue
		case typ == websocket.MessageBinary && len(data) >= 1 && data[0] == 1: // round 1
			sch.Reset() // a new attempt always starts from a fresh Round1
			own, e := sch.Round1()
			if e != nil {
				cancel()
				c.Close(websocket.StatusInternalError, "round1 failed")
				return
			}
			msgs1 = make([][]byte, h.T)
			msgs1[0], msgs1[serverID] = append([]byte(nil), data[1:]...), own
			out = append([]byte{1}, own...)
			out = binary.BigEndian.AppendUint64(out, uint64(time.Since(tcomp)))
		case typ == websocket.MessageBinary && len(data) >= 1 && data[0] == 2 && msgs1 != nil: // round 2
			own, e := sch.Round2(act, msg, sctx, msgs1)
			if e != nil {
				cancel()
				c.Close(websocket.StatusInternalError, "round2 failed")
				return
			}
			msgs2 = make([][]byte, h.T)
			msgs2[0], msgs2[serverID] = append([]byte(nil), data[1:]...), own
			msgs1 = nil
			out = append([]byte{2}, own...)
			out = binary.BigEndian.AppendUint64(out, uint64(time.Since(tcomp)))
		case typ == websocket.MessageBinary && len(data) >= 1 && data[0] == 3 && msgs2 != nil: // round 3
			own, e := sch.Round3(msgs2)
			if e != nil {
				cancel()
				c.Close(websocket.StatusInternalError, "round3 failed")
				return
			}
			msgs2 = nil
			out = append([]byte{3}, own...)
			out = binary.BigEndian.AppendUint64(out, uint64(time.Since(tcomp)))
		default:
			cancel()
			c.Close(websocket.StatusPolicyViolation, "protocol error")
			return
		}
		err = c.Write(ctx, websocket.MessageBinary, out)
		cancel()
		if err != nil {
			return
		}
	}
}

func main() {
	home, _ := os.UserHomeDir()
	listen := flag.String("listen", "127.0.0.1:8787", "address to listen on")
	tokenFile := flag.String("token-file", filepath.Join(home, ".cosigner-token"), "file with the lab token")
	maxConns := flag.Int("max-conns", 8, "max concurrent connections")
	allowNonLoopback := flag.Bool("allow-non-loopback", false, "explicitly allow listening on a non-loopback address (LAN baseline only)")
	timelogPath := flag.String("timelog", "", "append one line per /echot message: recv ns, send ns, write-done ns, size (no secrets)")
	flag.Parse()
	if *timelogPath != "" {
		f, err := os.OpenFile(*timelogPath, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600)
		if err != nil {
			log.Fatalf("timelog: %v", err)
		}
		timelog = f
	}

	host, _, err := net.SplitHostPort(*listen)
	if err != nil {
		log.Fatal(err)
	}
	if ip := net.ParseIP(host); (ip == nil || !ip.IsLoopback()) && host != "localhost" && !*allowNonLoopback {
		log.Fatalf("refusing to listen on %q: not loopback (pass -allow-non-loopback to override)", *listen)
	}
	token = loadToken(*tokenFile)
	sem = make(chan struct{}, *maxConns)

	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", auth(func(w http.ResponseWriter, r *http.Request) { fmt.Fprintln(w, "ok") }))
	mux.HandleFunc("/echo", auth(echo))
	mux.HandleFunc("/echot", auth(echot))
	mux.HandleFunc("/sign", auth(sign))
	srv := &http.Server{Addr: *listen, Handler: mux, ReadHeaderTimeout: 10 * time.Second}
	log.Printf("cosigner (LAB, test keys only) listening on %s, max %d connections", *listen, *maxConns)
	log.Fatal(srv.ListenAndServe())
}
