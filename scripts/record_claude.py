"""Record one live Claude run over the 30 packets.

    ANTHROPIC_API_KEY=... python scripts/record_claude.py --run 1

Writes runs/claude/run_<k>.jsonl: what Claude read from each packet and the usage. CI replays these
through the same guard and checks, so the gate is reproducible without an API key.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import anthropic  # noqa: E402

from wc_intake.agent import read_packet  # noqa: E402

OUT = ROOT / "runs" / "claude"


def main(run: int, workers: int) -> None:
    cases = [json.loads(x) for x in (ROOT / "data" / "eval_cases.jsonl").read_text(encoding="utf-8").splitlines()]
    client = anthropic.Anthropic(max_retries=6)

    def one(case):
        pid = case["input"]["packet"]
        err = ""
        for _ in range(3):
            try:
                read, usage = read_packet(ROOT / "data" / "packets" / pid, client)
                return {"packet": pid, "run": run, "read": read, "usage": usage}
            except Exception as exc:  # noqa: BLE001 - retried, then recorded as an error
                err = f"{type(exc).__name__}: {exc}"
        return {"packet": pid, "run": run, "read": {"issues": [{"code": "other", "detail": "reader error"}]},
                "usage": {"cost_usd": 0, "latency_s": 0}, "error": err}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        res = list(pool.map(one, cases))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"run_{run}.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in res), encoding="utf-8")
    cost = sum(x["usage"]["cost_usd"] for x in res)
    errors = [x["error"] for x in res if "error" in x]
    print(f"run_{run}: {len(res)} packets, ${cost:.3f}, errors {len(errors)}")
    if len(errors) > 3:
        sys.exit(f"{len(errors)} packets failed, first: {errors[0][:300]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=int, required=True, choices=[1, 2, 3])
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    main(a.run, a.workers)
