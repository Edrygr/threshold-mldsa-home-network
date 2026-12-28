#!/bin/bash
# Temporary network emulation on the mldsa-cosigner VM. Affects ONLY TCP port 8787 traffic on eth0 (cosigner LAN service);
# ssh and everything else are untouched. Delay is split half per direction (egress: netem; ingress: via ifb0), rate and loss per direction.
#   netem.sh apply RTT_MS BW_MBIT LOSS_PCT [TTL_MIN]   (dead-man switch: resets itself after TTL_MIN, default 45)
#   netem.sh reset | show | teardown (reset + remove ifb0)
IF=eth0; PORT=8787; PID=/run/netem-guard.pid
rm_all(){ tc qdisc del dev $IF root 2>/dev/null; tc qdisc del dev $IF ingress 2>/dev/null; tc qdisc del dev ifb0 root 2>/dev/null; ip link set ifb0 down 2>/dev/null; true; }
kill_guard(){ [ -f $PID ] && kill "$(cat $PID)" 2>/dev/null; rm -f $PID; true; }
case "$1" in
 apply)
  RTT=${2:?}; BW=${3:?}; LOSS=${4:?}; TTL=${5:-45}
  kill_guard; rm_all
  modprobe ifb numifbs=1 && ip link set ifb0 up || { echo "ifb failed"; exit 1; }
  H=$(awk "BEGIN{print $RTT/2}")
  tc qdisc add dev $IF root handle 1: prio bands 2 priomap 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 &&
  tc qdisc add dev $IF parent 1:2 handle 20: netem delay ${H}ms loss ${LOSS}% rate ${BW}mbit limit 100000 &&
  tc filter add dev $IF parent 1: protocol ip prio 1 u32 match ip sport $PORT 0xffff flowid 1:2 &&
  tc qdisc add dev $IF handle ffff: ingress &&
  tc filter add dev $IF parent ffff: protocol ip prio 1 u32 match ip dport $PORT 0xffff action mirred egress redirect dev ifb0 &&
  tc qdisc add dev ifb0 root netem delay ${H}ms loss ${LOSS}% rate ${BW}mbit limit 100000 || { echo "tc failed"; rm_all; exit 1; }
  setsid nohup bash -c "sleep $((TTL*60)); $0 reset" >/dev/null 2>&1 &
  echo $! > $PID; echo "applied rtt_add=${RTT}ms bw=${BW}mbit loss=${LOSS}%/dir ttl=${TTL}min" ;;
 reset) rm_all; kill_guard; echo reset ;;
 teardown) rm_all; kill_guard; ip link del ifb0 2>/dev/null; rmmod ifb 2>/dev/null; echo teardown ;;
 show) tc -s qdisc show dev $IF; tc -s qdisc show dev ifb0 2>/dev/null ;;
 *) echo usage; exit 2 ;;
esac
