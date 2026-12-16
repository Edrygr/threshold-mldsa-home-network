#!/usr/bin/env python3
"""Run ON the Proxmox host (read-only): which VMs actually run on the cores of mldsa-cosigner (VMID 3000)?
For N snapshots (ps -eLo pid,psr,stat,comm) a vCPU thread counts only if its state is R (running right now). Per VM and snapshot we
record whether >=1 of its vCPU threads is running on OUR physical cores (8,16), on their hyper-thread siblings (32,40), and how many threads.
Percentages are over snapshots (max 100 %). Other (non-vCPU) host tasks running on these cores are counted too."""
import subprocess, collections, time, os, sys, re
N=int(sys.argv[1]) if len(sys.argv)>1 else 200
OURS={8,16}; SIB={32,40}
pid2vm={}
for f in os.listdir('/run/qemu-server'):
    if f.endswith('.pid'):
        try: pid2vm[int(open('/run/qemu-server/'+f).read())]=f[:-4]
        except Exception: pass
names={}
for l in subprocess.run(['qm','list'],capture_output=True,text=True).stdout.splitlines()[1:]:
    p=l.split(); names[p[0]]=p[1]+'('+p[2]+')'
snap_ours=collections.Counter(); snap_sib=collections.Counter(); threads_ours=collections.Counter(); other=collections.Counter(); self_ours=0
for _ in range(N):
    out=subprocess.run(['ps','-eLo','pid,psr,stat,comm'],capture_output=True,text=True).stdout.splitlines()[1:]
    seen_o=set(); seen_s=set(); cnt_o=collections.Counter(); oth=set()
    for l in out:
        f=l.split(None,3)
        if len(f)<4 or not f[2].startswith('R'): continue
        pid=int(f[0]); psr=int(f[1]); comm=f[3]
        if psr not in OURS|SIB: continue
        vm=pid2vm.get(pid)
        if vm and comm.startswith('CPU'):
            if psr in OURS: seen_o.add(vm); cnt_o[vm]+=1
            else: seen_s.add(vm)
        elif not vm and comm not in ('ps','python3'):
            oth.add(comm)
    for v in seen_o: snap_ours[v]+=1
    for v in seen_s: snap_sib[v]+=1
    for v,c in cnt_o.items(): threads_ours[v]+=c
    for c in oth: other[c]+=1
    time.sleep(0.1)
print(f"{N} snapshots over ~{N*0.2:.0f} s. Cores: ours={sorted(OURS)} siblings={sorted(SIB)}")
print("VMID  name                     on OUR cores 8/16 (% of snapshots)   on siblings 32/40 (%)   mean running vCPU threads on 8/16")
vms=set(snap_ours)|set(snap_sib)
for v in sorted(vms,key=lambda k:-(snap_ours[k]+snap_sib[k])):
    tag=' <- the cosigner VM itself' if v=='3000' else ''
    print(f"{v:<5} {names.get(v,'?'):<24} {100*snap_ours[v]/N:>10.0f}%                        {100*snap_sib[v]/N:>8.0f}%             {threads_ours[v]/N:>6.2f}{tag}")
print("other host tasks seen running on these cores (% of snapshots):",{k:round(100*v/N) for k,v in other.most_common(5)})
