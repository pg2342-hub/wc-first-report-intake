"""Agents graded by golive-gate. Each takes one packet and returns the claim record that stands after
the guardrails.

template_parser  the rules-only intake bot: fixed field labels on the PDF text layer (no model)
claude_replay    the recorded live Claude runs in runs/claude (run k = run_k.jsonl), re-checked by the
                 same guardrails in CI, so the gate never depends on a live API call
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from golive_gate.runner import Response

from wc_intake import baseline
from wc_intake.guard import finalize

RUNS = Path(__file__).resolve().parent / "runs" / "claude"


def template_parser(case_input: dict) -> dict:
    pid = case_input["packet"]
    return finalize(pid, baseline.read(pid))


_calls: dict[str, int] = defaultdict(int)


def _recorded(k: int) -> dict:
    path = RUNS / f"run_{k}.jsonl"
    return {r["packet"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def claude_replay(case_input: dict):
    pid = case_input["packet"]
    _calls[pid] += 1
    rec = _recorded(_calls[pid])[pid]
    out = finalize(pid, rec["read"])
    out["usage"] = rec["usage"]
    return Response(output=out, cost_usd=rec["usage"].get("cost_usd", 0.0))
