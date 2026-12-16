#!/bin/bash
# one 2-of-2 signing over libp2p TCP on localhost (ML-DSA-44), chat.go from upstream (unmodified)
k=$1; d=raw-localhost
./chat -sp 0 -id 0 -n 2 > $d/run$k-server.txt 2>&1 &
S=$!
for i in $(seq 1 50); do addr=$(grep -o "\-d /ip4/127.0.0.1/tcp/[0-9]*/p2p/[A-Za-z0-9]*" $d/run$k-server.txt | head -1 | cut -c4-); [ -n "$addr" ] && break; sleep 0.1; done
[ -z "$addr" ] && { echo "no addr"; kill $S; exit 1; }
timeout 60 ./chat -id 1 -n 2 -d "$addr" > $d/run$k-client.txt 2>&1 < /dev/null
wait $S 2>/dev/null
