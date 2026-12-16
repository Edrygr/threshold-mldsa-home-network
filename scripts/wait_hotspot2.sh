#!/bin/bash
# Waits for tonight's window (>= 22:05 local) and for the Mac to be on the phone hotspot (public IP != home IP, gateway != home gateway), then runs run_hotspot2.sh.
# Gives up at 01:30. Writes raw-net/hotspot2/waiter.log.
cd "$(dirname "$0")"; mkdir -p raw-net/hotspot2; L=raw-net/hotspot2/waiter.log
EARLIEST=$(date -j -f "%Y-%m-%d %H:%M" "2026-11-30 22:05" +%s); GIVEUP=$(date -j -f "%Y-%m-%d %H:%M" "2026-12-01 01:30" +%s)
echo "$(date +%FT%T) waiting (earliest 22:05, give up 01:30)" >> $L
while :; do
  now=$(date +%s)
  [ $now -ge $GIVEUP ] && { echo "$(date +%FT%T) gave up: phone/hotspot never detected" >> $L; exit 1; }
  if [ $now -ge $EARLIEST ]; then
    gw=$(route -n get default 2>/dev/null | awk '/gateway/{print $2}')
    if [ -n "$gw" ] && [ "$gw" != "HOME_GATEWAY" ] && pmset -g batt | grep -q 'AC Power'; then
      mine=$(curl -4 -s -m 15 https://cosigner-cf.example.com/cdn-cgi/trace | sed -n 's/^ip=//p'); home=$(dig +short home.example.net | tail -1)
      if [ -n "$mine" ] && [ "$mine" != "$home" ]; then echo "$(date +%FT%T) hotspot detected, starting session" >> $L; ./run_hotspot2.sh; echo "$(date +%FT%T) session finished" >> $L; exit 0; fi
    fi
  fi
  sleep 60
done
