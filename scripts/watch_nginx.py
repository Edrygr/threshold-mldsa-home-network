import subprocess,time,os
PY='python3'
def blocks(): return sum(1 for _ in open('raw-net/nginx-routes/camp/meta.csv'))
def alive(): return subprocess.run('ps -axo args= | grep -E "^[^ ]*[Pp]ython .*campaign_nginx.py" | grep -v grep',shell=True,capture_output=True).stdout!=b''
done75=False
while alive():
    if not done75 and blocks()>=226:
        subprocess.run([PY,'pause_record_nginx.py','at75pct']); done75=True
    time.sleep(20)
time.sleep(30)  # let run_wifi.sh resume other-vm
subprocess.run([PY,'pause_record_nginx.py','end'])
open('raw-net/nginx-routes/records/watch.done','w').write(time.ctime())
