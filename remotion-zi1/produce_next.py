#!/usr/bin/env python3
"""Produce the NEXT pending Captain Gentleman video from queue.json with the exact same pipeline + QA gate.
Usage:  /workspace/captain-gentleman-remotion/.venv/bin/python /workspace/captain-gentleman-remotion/produce_next.py [--id ZI2] [--dry-run]
Reads scripts from /workspace/captain-gentleman-final/scripts_all_10.json, lighting/outfit day from outfit_rotation.json.
LOCAL ONLY: this script NEVER uploads to YouTube or anywhere else."""
import fcntl, json, os, sys, time, traceback
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pipeline"))
FINAL = "/workspace/captain-gentleman-final"
QUEUE = os.path.join(FINAL, "queue.json")

def save(q):
    tmp = QUEUE + ".tmp"; json.dump(q, open(tmp, "w"), ensure_ascii=False, indent=1); os.replace(tmp, QUEUE)

def main():
    lock = open("/tmp/captain_gentleman_produce.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another production run is active; exiting"); return 0
    q = json.load(open(QUEUE))
    want = sys.argv[sys.argv.index("--id") + 1] if "--id" in sys.argv else None
    item = next((v for v in q["videos"] if (v["id"] == want if want else v["status"] == "pending")), None)
    if not item:
        print("nothing pending"); return 0
    if "--dry-run" in sys.argv:
        print("next:", item["id"]); return 0
    item["status"] = "in_progress"; item["started"] = time.strftime("%Y-%m-%d %H:%M:%S %Z"); save(q)
    try:
        import produce
        res = produce.produce(item["id"])
        q = json.load(open(QUEUE)); item = next(v for v in q["videos"] if v["id"] == item["id"])
        item.update({"status": "done" if res["qa_auto_pass"] else "qa_failed", "files": res["files"], "duration_s": res["duration_s"], "resolution": res["resolution"], "fps": res["fps"],
                     "qa": {"auto_pass": res["qa_auto_pass"], "report": res["qa_report"], "visual_review": "pending (review qa PNGs before any upload)"},
                     "metadata": f"{FINAL}/{item['id']}_metadata.json", "finished": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "uploaded": False})
        save(q); print(json.dumps(item, ensure_ascii=False, indent=1))
        return 0 if res["qa_auto_pass"] else 2
    except Exception:
        q = json.load(open(QUEUE)); it = next(v for v in q["videos"] if v["id"] == item["id"])
        it["status"] = "pending"; it["last_error"] = traceback.format_exc()[-1500:]; save(q); raise

if __name__ == "__main__":
    sys.exit(main())
