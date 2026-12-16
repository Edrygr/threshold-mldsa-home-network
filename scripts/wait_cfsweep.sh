#!/bin/bash
# Waits for tonight's window (>= 21:50 local, no time-of-day slot running) and for the Mac to be on the phone hotspot, then runs run_cfsweep.sh. Gives up at 02:00.
cd "$(dirname "$0")"; mkdir -p raw-net/cfsweep; L=raw-net/cfsweep/waiter.log
EARLIEST=$(date -j -f "%Y-%m-%d %H:%M" "2026-12-02 21:50" +%s); GIVEUP=$(date -j -f "%Y-%m-%d %H:%M" "2026-12-03 02:00" +%s)
echo "$(date +%FT%T) waiting (earliest 21:50, give up 02:00)" >> $L
while :; do
  now=$(date +%s)
  [ $now -ge $GIVEUP ] && { echo "$(date +%FT%T) gave up: phone/hotspot never detected" >> $L; exit 1; }
  if [ $now -ge $EARLIEST ] && [ ! -d raw-net/timeofday/.lock ]; then
    gw=$(route -n get default 2>/dev/null | awk '/gateway/{print $2}')
    if [ -n "$gw" ] && [ "$gw" != "HOME_GATEWAY" ] && pmset -g batt | grep -q 'AC Power'; then
      mine=$(curl -4 -s -m 15 https://cosigner-cf.example.com/cdn-cgi/trace | sed -n 's/^ip=//p'); home=$(dig +short home.example.net | tail -1)
      if [ -n "$mine" ] && [ "$mine" != "$home" ]; then echo "$(date +%FT%T) hotspot detected, starting sweep" >> $L; ./run_cfsweep.sh; echo "$(date +%FT%T) sweep finished" >> $L; exit 0; fi
    fi
  fi
  sleep 60
done
