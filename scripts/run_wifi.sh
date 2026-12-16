#!/bin/bash
cd "$(dirname "$0")"
export ALLOW_WIFI=1 CAMP_OUT=raw-net/camp-wifi
SSHP="ssh -q -o BatchMode=yes -o IdentitiesOnly=yes -i $HOME/.ssh/proxmox HYPERVISOR"
trap '$SSHP "qm resume OTHER_VM_ID" ; echo "resumed OTHER_VM_ID $(date)" >> raw-net/camp-wifi/run.log' EXIT
$SSHP "qm suspend OTHER_VM_ID"; echo "suspended OTHER_VM_ID $(date)" >> raw-net/camp-wifi/run.log
timeout 16200 caffeinate -i python3 -u campaign.py 3 1000 25 12 >> raw-net/camp-wifi/run.log 2>&1
