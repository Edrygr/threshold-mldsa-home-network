import csv,glob,subprocess,time,datetime,os
def sh(c): return subprocess.run(c,shell=True,capture_output=True,text=True).stdout.strip()
C='raw-net/nginx-routes/camp'
n=max(sum(1 for _ in open(f'{C}/meta.csv')) if os.path.exists(f'{C}/meta.csv') else 0,0)
sigs=bad=0
for f in glob.glob(f'{C}/chunks/*.csv'):
    for r in csv.DictReader(open(f)):
        sigs+=1; bad+= r['ok']!='true'
alive=bool(sh('pgrep -f "[c]ampaign_nginx.py"'))
start=datetime.datetime.fromisoformat(open('raw-net/nginx-routes/start.txt').read().strip()); el=(datetime.datetime.now()-start).total_seconds()/60
eta=(el/n*(300-n)) if n else 0
iface=sh("route -n get default | awk '/interface/{print $2}'")
vm=sh("ssh -q -o BatchMode=yes -i ~/.ssh/proxmox HYPERVISOR 'qm status OTHER_VM_ID' 2>/dev/null")
print(f"{time.strftime('%H:%M')} campaña {'ACTIVA' if alive else 'DETENIDA'} | bloques {n}/300 ({n/3.0:.0f}%) | firmas {sigs} fallos {bad} | {el:.0f} min, faltan ~{eta:.0f} min | ruta {iface} | OTHER_VM_ID {vm.replace('status: ','')}",flush=True)
