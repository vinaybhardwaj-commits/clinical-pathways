#!/bin/bash
# Progress / control for grokbot-pathways-extract (Modal driver).
#   bash check.sh            show progress (R2 progress JSON + Neon counts + Modal logs tail)
#   bash check.sh stop       set the STOP flag (workers/merger exit after the current batch)
#   bash check.sh resume     clear STOP and relaunch workers + merger (idempotent; skips done pages)
#   bash check.sh logs       show Modal app logs
cd /workspace/clinical-pathways/modal_driver
export PATH="$HOME/.local/bin:$PATH"
RC=/home/box/.config/tailnet-box/rclone.conf
P=box:tailnet-box/projects/clinical-pathways/extracted/full-2026-12-16/progress
case "$1" in
  stop)   python3 -c "import modal; print(modal.Function.from_name('grokbot-pathways-extract','set_stop').remote(True, 'manual stop from box'))" ;;
  resume) python3 -c "import modal; print(modal.Function.from_name('grokbot-pathways-extract','set_stop').remote(False)); print(modal.Function.from_name('grokbot-pathways-extract','launch').remote(True))" ;;
  logs)   modal app logs grokbot-pathways-extract 2>&1 | tail -n 60 ;;
  *)
    date '+%F %T %Z'
    python3 -c "import modal, json; s=modal.Function.from_name('grokbot-pathways-extract','status').remote(); print(json.dumps({k: s[k] for k in ('neon','stop','stop_reason','launch')}, indent=1))"
    echo "== progress.json (R2)"; rclone --config $RC cat $P/progress.json 2>/dev/null
    for m in e4b ft-26b-r7; do echo; echo "== $m log tail"; rclone --config $RC cat $P/log_$m.txt 2>/dev/null | tail -n 4; done
    echo "== merge log tail"; rclone --config $RC cat $P/log_merge.txt 2>/dev/null | tail -n 3
    ;;
esac
