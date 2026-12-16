#!/bin/bash
# Second phone-hotspot session (Mac OUTSIDE the home network): repeat of the hotspot campaign with a different shuffle seed + connection-open probe.
# VM OTHER_VM_ID is NOT touched (stays suspended).
cd "$(dirname "$0")"
export ALLOW_WIFI=1 CAMP_OUT=raw-net/hotspot2/camp REC_DIR=raw-net/hotspot2/records SEED=$(date +%j%H)
PY=python3
mkdir -p $CAMP_OUT $REC_DIR raw-net/hotspot2/connprobe; date +%Y-%m-%dT%H:%M:%S > raw-net/hotspot2/start.txt
$PY pause_record_hotspot2.py start >> $CAMP_OUT/run.log 2>&1
echo "campaign start $(date) seed=$SEED" >> $CAMP_OUT/run.log
caffeinate -i $PY -u campaign_hotspot2.py 3 300 25 12 >> $CAMP_OUT/run.log 2>&1 &
CP=$!
while kill -0 $CP 2>/dev/null; do
  n=$(( $(wc -l < $CAMP_OUT/meta.csv 2>/dev/null || echo 1) - 1 ))
  if [ "$n" -ge 108 ] && [ ! -f $REC_DIR/.done75 ]; then $PY pause_record_hotspot2.py at75pct >> $CAMP_OUT/run.log 2>&1; touch $REC_DIR/.done75; fi
  sleep 20
done
echo "connprobe start $(date)" >> $CAMP_OUT/run.log
timeout 2400 caffeinate -i $PY -u connprobe.py raw-net/hotspot2/connprobe 100 6 >> $CAMP_OUT/run.log 2>&1
$PY pause_record_hotspot2.py end >> $CAMP_OUT/run.log 2>&1
echo "session end $(date)" >> $CAMP_OUT/run.log
