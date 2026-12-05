#!/bin/bash
# A4: upload the 11 Shorts in upload_plan.json, one at a time (the helper is idempotent through
# upload_plan.results.json - a key with a video id is never uploaded twice). A channel that
# refuses once (uploadLimitExceeded, token error) is skipped for the rest of the run.
# Safe to re-run later: it only uploads what is still missing.
cd /e/House/E/YOUTUBE/AI-PULSE-clones || exit 1
PLAN=E:/a3work/a4_shorts/upload_plan.json
LOG=/e/a3work/a4_shorts/upload.log
declare -A dead
# keys: the arguments, else the A4 batch
[ $# -gt 0 ] || set -- black_holes_form pyramids_built dam_electricity pluto_not_planet rome_fell \
  panama_canal_works venus_fix antikythera_fix stlawrence_fix aqueducts_fix corinth_fix
for key in "$@"; do
  ch=$(py -3 -c "import json;print(json.load(open('$PLAN',encoding='utf-8'))['$key']['channel'])")
  if [ -n "${dead[$ch]}" ]; then echo "SKIP $key ($ch refused earlier this run)" | tee -a $LOG; continue; fi
  echo "== $key ($ch) $(date -u +%FT%TZ)" | tee -a $LOG
  out=$(PYTHONIOENCODING=utf-8 py -3 temp/c8_upload_short.py $PLAN $key 2>&1)
  rc=$?
  echo "$out" | grep -v "PEXELS" | tail -6 | tee -a $LOG
  if [ $rc -ne 0 ] || echo "$out" | grep -qi "uploadLimitExceeded\|UPLOAD FAILED\|invalid_grant\|Traceback"; then
    dead[$ch]=1; echo "STOP $ch after $key (rc=$rc)" | tee -a $LOG
  fi
done
echo "UPLOAD RUN DONE $(date -u +%FT%TZ)" | tee -a $LOG
