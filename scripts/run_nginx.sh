#!/bin/bash
# Nginx-routes campaign (B proxied / C DNS-only through the home nginx), 2026-11-29, home Wi-Fi. Records from the very start.
cd "$(dirname "$0")"
export ALLOW_WIFI=1 CAMP_OUT=raw-net/nginx-routes/camp REC_DIR=raw-net/nginx-routes/records
PY=python3
SSHP="ssh -q -o BatchMode=yes -o IdentitiesOnly=yes -i $HOME/.ssh/proxmox HYPERVISOR"
mkdir -p $CAMP_OUT $REC_DIR; date +%Y-%m-%dT%H:%M:%S > raw-net/nginx-routes/start.txt
trap '$SSHP "qm resume OTHER_VM_ID"; echo "resumed OTHER_VM_ID $(date)" >> $CAMP_OUT/run.log' EXIT
$SSHP "qm suspend OTHER_VM_ID"; echo "suspended OTHER_VM_ID $(date)" >> $CAMP_OUT/run.log
$PY pause_record_nginx.py start >> $CAMP_OUT/run.log 2>&1
echo "campaign start $(date)" >> $CAMP_OUT/run.log
timeout 9000 caffeinate -i $PY -u campaign_nginx.py 3 500 25 12 >> $CAMP_OUT/run.log 2>&1
