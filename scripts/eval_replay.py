import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paper_scout import score_text, infer_tag  # noqa: E402

MIN_SCORE = 3
MIN_ACCURACY = 0.80

def main():
    traces = json.loads(Path("data/eval_traces.json").read_text(encoding="utf-8"))
    passed = 0
    details = []
    for tr in traces:
        text = f"{tr['title']} {tr['summary']}"
        sc = score_text(text)
        pred_keep = sc >= MIN_SCORE
        pred_tag = infer_tag(text) if pred_keep else None
        keep_ok = pred_keep == tr["expected_keep"]
        tag_ok = (not tr["expected_keep"]) or (tr.get("expected_tag") is None) or (pred_tag == tr["expected_tag"])
        ok = keep_ok and tag_ok
        if ok:
            passed += 1
        details.append({
            "id": tr["id"],
            "ok": ok,
            "score": sc,
            "pred_keep": pred_keep,
            "pred_tag": pred_tag,
        })

    acc = passed / len(traces) if traces else 1.0
    ops_path = Path("data/ops_status.json")
    ops = json.loads(ops_path.read_text(encoding="utf-8")) if ops_path.exists() else {}
    ops["eval_metrics"] = {
        "last_replay": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": passed,
        "total": len(traces),
        "accuracy": round(acc * 100, 1),
    }
    ops_path.write_text(json.dumps(ops, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Offline Replay Eval: {passed}/{len(traces)} ({acc*100:.1f}%)")
    if acc < MIN_ACCURACY:
        sys.exit(1)

if __name__ == "__main__":
    main()
