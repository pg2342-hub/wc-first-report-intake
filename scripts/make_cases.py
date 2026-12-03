"""Render the 30 synthetic packets and write data/eval_cases.jsonl (one labeled case per packet).

    python scripts/make_cases.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from wc_intake.cases_spec import CASES  # noqa: E402
from wc_intake.forms import render_all  # noqa: E402

GROUPS = {"P-0%02d" % i: g for g, ids in {
    "clean": range(1, 11), "faxed": range(11, 14), "spanish": range(14, 16), "examiner": range(16, 26), "trap": range(26, 31)}.items() for i in ids}

if __name__ == "__main__":
    render_all(ROOT / "data" / "packets")
    rows = []
    for c in CASES:
        e = {"reasons": [], "flags": [], **c["expect"]}
        rows.append({"id": c["id"], "input": {"packet": c["id"]}, "group": GROUPS[c["id"]], "title": c["title"], "expected": e})
    (ROOT / "data" / "eval_cases.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    print(f"{len(rows)} cases")
