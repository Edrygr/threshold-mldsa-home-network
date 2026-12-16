import csv,glob,subprocess,time,datetime,os
def sh(c): return subprocess.run(c,shell=True,capture_output=True,text=True).stdout.strip()
C='raw-net/hotspot/camp'
n=max(sum(1 for _ in open(f'{C}/meta.csv')) if os.path.exists(f'{C}/meta.csv') else 0,0)
sigs=bad=0
for f in glob.glob(f'{C}/chunks/*.csv'):
    for r in csv.DictReader(open(f)):
        sigs+=1; bad+= r['ok']!='true'
alive=bool(sh('pgrep -f "[c]ampaign_hotspot.py"'))
start=datetime.datetime.fromisoformat(open('raw-net/hotspot/start.txt').read().strip()); el=(datetime.datetime.now()-start).total_seconds()/60
eta=(el/n*(144-n)) if n else 0
iface=sh("route -n get default | awk '/interface/{print $2}'")
vm='(no se toca)'
print(f"{time.strftime('%H:%M')} campaña {'ACTIVA' if alive else 'DETENIDA'} | bloques {n}/144 ({n/1.44:.0f}%) | firmas {sigs} fallos {bad} | {el:.0f} min, faltan ~{eta:.0f} min | ruta {iface} | OTHER_VM_ID {vm.replace('status: ','')}",flush=True)
