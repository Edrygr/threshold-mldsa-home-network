#!/bin/bash
# One time-of-day slot (home Wi-Fi, routes lan/b/c x open/new, ML-DSA-44 2-of-2, 200 sigs per route, chunks of 25), launched by cron.
# Never touches VM OTHER_VM_ID (it stays suspended). Skips (and logs why) instead of measuring when conditions are wrong.
cd "$(dirname "$0")"
export PATH=/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
PY=python3
BASE=raw-net/timeofday; mkdir -p $BASE; LOG=$BASE/slots.log
STAMP=$(date +%Y%m%d-%H%M); D=$BASE/slot-$STAMP
skip(){ echo "$(date +%FT%T) SKIP $STAMP: $1" >> $LOG; exit 0; }
[ -f $BASE/STOP ] && skip "STOP file present"
[ "$(date +%Y%m%d%H%M)" -ge 202612070000 ] && skip "after end date (2026-12-07 00:00)"
pmset -g batt | grep -q 'AC Power' || skip "Mac on battery"
[ "$(route -n get default 2>/dev/null | awk "/gateway/{print \$2}")" = "HOME_GATEWAY" ] || skip "Mac is not on the home network (hotspot or away)"
pgrep -x netclient-mac >/dev/null && skip "another measurement is running"
LOAD=$(sysctl -n vm.loadavg | awk '{print $2}'); awk -v l="$LOAD" 'BEGIN{exit !(l>8)}' && skip "Mac load $LOAD > 8"
mkdir $BASE/.lock 2>/dev/null || skip "previous slot still running"
trap 'rmdir $BASE/.lock' EXIT
# cron has no ssh agent and launchctl getenv is empty there; the VM firewall check goes through the jump host, so find the login agent socket
SSH_AUTH_SOCK=""; for c in "$(launchctl getenv SSH_AUTH_SOCK 2>/dev/null)" /var/run/com.apple.launchd.*/Listeners; do [ -S "$c" ] && SSH_AUTH_SOCK="$c" ssh-add -l >/dev/null 2>&1 && { SSH_AUTH_SOCK="$c"; break; }; SSH_AUTH_SOCK=""; done; export SSH_AUTH_SOCK
[ -n "$SSH_AUTH_SOCK" ] || skip "no ssh agent socket"
export ALLOW_WIFI=1 CAMP_OUT=$D/camp REC_DIR=$D/records SEED=$(date +%j%H%M)
mkdir -p $CAMP_OUT $REC_DIR; echo "$(date +%FT%T) START $STAMP seed=$SEED load=$LOAD" >> $LOG
upl(){ head -c 1000000 /dev/zero | curl -4 -s -m 40 -o /dev/null -w "$1,$(date +%FT%T),%{speed_upload},%{time_total}\n" --data-binary @- https://speed.cloudflare.com/__up >> $D/upload.csv 2>/dev/null; }  # single-flow TCP upload to Cloudflare (B/C diagnosis, 2026-12-02)
echo "moment,time,bytes_per_s,seconds" > $D/upload.csv; upl start
$PY pause_record_slot.py start >> $D/run.log 2>&1
timeout 1500 caffeinate -i $PY -u campaign_slot.py 1 200 25 12 >> $D/run.log 2>&1; RC=$?
$PY pause_record_slot.py end >> $D/run.log 2>&1
upl end
echo "$(date +%FT%T) DONE $STAMP campaign_rc=$RC" >> $LOG
