"""Compare assertions with your human labels (precision/recall per failure mode).
Usage: python score_vs_labels.py golden_dataset.jsonl
"""
import json, sys
from assertions import ALL_CHECKS, _vars
rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
for mode, fn in ALL_CHECKS.items():
    tp = fp = fn_ = tn = 0
    for r in rows:
        flagged = not fn(r["transcript"], {"vars": {"expected_amounts": r.get("expected_amounts", [])}})["pass"]
        truth = mode in r["failure_modes"]
        tp += flagged and truth; fp += flagged and not truth
        fn_ += (not flagged) and truth; tn += (not flagged) and not truth
    p = tp / (tp + fp) if tp + fp else float("nan"); rc = tp / (tp + fn_) if tp + fn_ else float("nan")
    print(f"{mode:24s} precision={p:.2f} recall={rc:.2f}  (tp={tp} fp={fp} fn={fn_} tn={tn})")
