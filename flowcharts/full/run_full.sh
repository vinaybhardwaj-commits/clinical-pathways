#!/bin/bash
# Resumable full run. Start:  cd /workspace/clinical-pathways/full && nohup bash run_full.sh > supervisor.out 2>&1 &
# Stop gracefully: touch /workspace/clinical-pathways/full/STOP   (remove the file before restarting)
cd /workspace/clinical-pathways/full
export PATH="$HOME/.local/bin:$PATH"
echo $$ > supervisor.pid
rm -f WORKERS_EXITED
runw() {
  local m=$1 tag=$2 n=0
  until python3 worker.py "$m" >> "worker_$tag.out" 2>&1; do
    n=$((n+1)); echo "$(date '+%F %T') worker $m crashed, restart $n" >> log_supervisor.txt
    [ -f STOP ] && break; [ $n -ge 20 ] && { echo "$(date '+%F %T') $m: too many restarts" >> log_supervisor.txt; break; }
    sleep 60
  done
}
runw e4b e4b & P1=$!
runw ft/26b-r7 ft & P2=$!
python3 merger.py >> merger.out 2>&1 & P3=$!
wait $P1 $P2
touch WORKERS_EXITED
wait $P3
echo "$(date '+%F %T') supervisor done" >> log_supervisor.txt
