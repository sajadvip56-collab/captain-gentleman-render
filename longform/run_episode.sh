#!/bin/bash
# Captain Gentleman long-form — one command per episode (local box; NEVER uploads).
# Usage: bash /workspace/captain-gentleman-longform/run_episode.sh EP02
# Needs /workspace/captain-gentleman-longform/epNN_script.json with the same schema as ep01_script.json.
set -euo pipefail
EP=$1; LF=/workspace/captain-gentleman-longform; PY=/workspace/captain-gentleman-remotion/.venv/bin/python
DAY=$(python3 -c "import json;print(next(e['rotation_day'] for e in json.load(open('$LF/week1_longform_queue.json'))['episodes'] if e['id']=='$EP'))")
EPL=$(echo $EP | tr A-Z a-z); test -f $LF/${EPL}_script.json || { echo "missing $LF/${EPL}_script.json — write the script first"; exit 2; }
mkdir -p $LF/logs; cd $LF
echo "[$(date +%T)] $EP rotation day $DAY: plates"; $PY build_plates.py --day $DAY >> logs/plates_$EP.log 2>&1
bash make_public_plates.sh --day $DAY ZI1 ZI2 ZI3 ZI4 ZI5 ZO1 ZO2 ZO3 ZO4 ZO5
echo "[$(date +%T)] TTS (v5: Hamed AR full tashkeel, never sukun on ة, name كَابْتِن جِنتِل مَان; Thomas EN; no sigh, no breath, calm/strong contrast)"; $PY edge_human_tts.py $EP
echo "[$(date +%T)] timeline/render/audio/realism/mux/QA"; $PY lf_produce.py $EP --day $DAY 2>&1 | tee logs/produce_$EP.log
$PY lf_metadata.py $EP
$PY lf_verify_pack.py $EP
echo "DONE $EP — view /workspace/captain-gentleman-final/qa/$EP/*.png + verify/*.png, set visual_review='pass ...' in qa_report.json, then (unlisted only):"
echo "  /workspace/captain-gentleman-yt-publisher/.venv/bin/python $LF/upload_longform_unlisted.py $EP AR --confirm"
echo "  /workspace/captain-gentleman-yt-publisher/.venv/bin/python $LF/upload_longform_unlisted.py $EP EN --confirm"
