#!/bin/bash
# Phone-hotspot campaign (Mac OUTSIDE the home network). VM OTHER_VM_ID is NOT touched (stays suspended by the user's order).
cd "$(dirname "$0")"
export ALLOW_WIFI=1 CAMP_OUT=raw-net/hotspot/camp REC_DIR=raw-net/hotspot/records
PY=python3
mkdir -p $CAMP_OUT $REC_DIR; date +%Y-%m-%dT%H:%M:%S > raw-net/hotspot/start.txt
$PY pause_record_hotspot.py start >> $CAMP_OUT/run.log 2>&1
echo "campaign start $(date)" >> $CAMP_OUT/run.log
caffeinate -i $PY -u campaign_hotspot.py 3 300 25 12 >> $CAMP_OUT/run.log 2>&1 &
CP=$!
# 75% record: only after the campaign process exists (fixes the watcher bug of the previous campaign)
while kill -0 $CP 2>/dev/null; do
  n=$(( $(wc -l < $CAMP_OUT/meta.csv 2>/dev/null || echo 1) - 1 ))
  if [ "$n" -ge 108 ] && [ ! -f $REC_DIR/.done75 ]; then $PY pause_record_hotspot.py at75pct >> $CAMP_OUT/run.log 2>&1; touch $REC_DIR/.done75; fi
  sleep 20
done
$PY pause_record_hotspot.py end >> $CAMP_OUT/run.log 2>&1
echo "campaign end $(date)" >> $CAMP_OUT/run.log
