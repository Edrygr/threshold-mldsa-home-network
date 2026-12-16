#!/bin/bash
# Real-network (non-lab) Wi-Fi campaign, 2026-11-29. Records from the very start.
cd "$(dirname "$0")"
export ALLOW_WIFI=1 CAMP_OUT=raw-net/real-net/camp REC_DIR=raw-net/real-net/records
PY=python3
SSHP="ssh -q -o BatchMode=yes -o IdentitiesOnly=yes -i $HOME/.ssh/proxmox HYPERVISOR"
mkdir -p $CAMP_OUT $REC_DIR
trap '$SSHP "qm resume OTHER_VM_ID"; echo "resumed OTHER_VM_ID $(date)" >> $CAMP_OUT/run.log' EXIT
$SSHP "qm suspend OTHER_VM_ID"; echo "suspended OTHER_VM_ID $(date)" >> $CAMP_OUT/run.log
$PY pause_record.py start >> $CAMP_OUT/run.log 2>&1
echo "campaign start $(date)" >> $CAMP_OUT/run.log
timeout 19800 caffeinate -i $PY -u campaign.py 3 1000 25 12 >> $CAMP_OUT/run.log 2>&1
