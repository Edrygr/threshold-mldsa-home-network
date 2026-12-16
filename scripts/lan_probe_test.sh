#!/bin/bash
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
cd "$HOME/research/threshold-mldsa/bench-results"
echo "--- as launched by launchd ($(date +%T))"
echo "nc to the VM LAN IP:8787: $(nc -z -w4 COSIGNER_HOST 8787 2>&1; echo rc=$?)"
echo "curl to the VM LAN IP:    $(curl -4 -s -m 5 -o /dev/null -w '%{http_code}' http://COSIGNER_HOST:8787/healthz 2>&1; echo " rc=$?")"
echo "echo client:"; ./netclient-mac -mode echo -url ws://COSIGNER_HOST:8787 -sizes 32 -count 5 -warmup 1 2>&1 | tail -3
echo "ping: $(ping -c 2 -t 4 COSIGNER_HOST 2>&1 | tail -2 | tr '\n' ' ')"
echo "gateway reachable: $(ping -c 1 -t 3 HOME_GATEWAY 2>&1 | tail -1)"
