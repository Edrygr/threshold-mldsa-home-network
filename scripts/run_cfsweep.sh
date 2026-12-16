#!/bin/bash
# Cloudflare-vs-direct echo size sweep from the phone hotspot, two passes: idle1 (VM tcp_slow_start_after_idle as is = 1) and
# idle0 (VM sysctl temporarily 0, user-authorized 2026-12-02; ALWAYS reverted to 1 by the EXIT trap). Never touches VM OTHER_VM_ID, pfSense or the NPM VM.
cd "$(dirname "$0")"; mkdir -p raw-net/cfsweep; L=raw-net/cfsweep/session.log
PY=python3
export PATH=/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
revert(){ ./vm_ssh.sh 'sudo sysctl -w net.ipv4.tcp_slow_start_after_idle=1' >> $L 2>&1; echo "$(date +%FT%T) sysctl reverted: $(./vm_ssh.sh 'sysctl -n net.ipv4.tcp_slow_start_after_idle' 2>&1)" >> $L; }
trap revert EXIT
echo "$(date +%FT%T) pass idle1 start; VM value: $(./vm_ssh.sh 'sysctl -n net.ipv4.tcp_slow_start_after_idle' 2>&1)" >> $L
timeout 2700 caffeinate -i $PY -u sweep_cf.py idle1 25 4 1.0 >> $L 2>&1; echo "$(date +%FT%T) pass idle1 rc=$?" >> $L
./vm_ssh.sh 'sudo sysctl -w net.ipv4.tcp_slow_start_after_idle=0' >> $L 2>&1
V=$(./vm_ssh.sh 'sysctl -n net.ipv4.tcp_slow_start_after_idle' 2>&1); echo "$(date +%FT%T) VM value for pass 2: $V" >> $L
if [ "$V" = "0" ]; then
  sleep 30; echo "$(date +%FT%T) pass idle0 start" >> $L
  timeout 2700 caffeinate -i $PY -u sweep_cf.py idle0 25 4 1.0 >> $L 2>&1; echo "$(date +%FT%T) pass idle0 rc=$?" >> $L
else echo "$(date +%FT%T) pass idle0 skipped: could not set the sysctl" >> $L; fi
echo "$(date +%FT%T) session end" >> $L
