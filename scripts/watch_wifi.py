import subprocess,time,os
PY='python3'
def blocks(): return sum(1 for _ in open('raw-net/real-net/camp/meta.csv'))
def alive(): return subprocess.run('ps -axo args= | grep -E "^[^ ]*[Pp]ython .*campaign.py" | grep -v grep',shell=True,capture_output=True).stdout!=b''
done75=False
while alive():
    if not done75 and blocks()>=810:
        subprocess.run([PY,'pause_record.py','at75pct']); done75=True
    time.sleep(20)
time.sleep(30)  # let run_wifi.sh resume other-vm
subprocess.run([PY,'pause_record.py','end'])
open('raw-net/real-net/records/watch.done','w').write(time.ctime())
