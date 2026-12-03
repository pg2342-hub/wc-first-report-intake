"""Rules that stand between what the model read and the claims system.

1. The policy must belong to a program the TPA administers.
2. No open claim may already exist for the same worker and date of injury.
3. The documents must agree on the date of injury, and the dates must be possible
   (injury on or before the employer knew, knew on or before the claim form came back).
4. Each key date's quote must appear in the PDF it cites (faxed images cannot be checked by text;
   the date then has to agree across documents instead).
5. Every deadline is computed here, never by the model.
6. The write-back can only queue a claim for an examiner to confirm, send a packet to an examiner,
   or log an incident. It never sends a notice and never accepts or denies.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from pypdf import PdfReader

from . import cms
from .deadlines import clocks, d, late_employer_report

ROOT = Path(__file__).resolve().parent.parent
PACKETS = ROOT / "data" / "packets"
BLOCKING = {"signature_missing", "date_conflict", "cumulative_trauma", "death", "attorney", "compensability_question",
            "date_order_error", "missing_required", "unknown_policy", "possible_duplicate", "evidence_not_found", "other"}


def norm(s: str) -> str:
    s = s.replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


@lru_cache(maxsize=None)
def file_text(packet_id: str, name: str) -> str | None:
    p = PACKETS / packet_id / name
    if name == "email":
        return norm(json.loads((PACKETS / packet_id / "email.json").read_text())["body"])
    if not p.exists() or p.suffix != ".pdf":
        return None
    return norm(" ".join(page.extract_text() or "" for page in PdfReader(p).pages))


def _date(s: str | None) -> str | None:
    s = (s or "").strip()
    try:
        return d(s).isoformat() if s else None
    except ValueError:
        return None


def finalize(packet_id: str, read: dict) -> dict:
    """Turn what was read into the record the claims system gets, with every rule applied."""
    issues = [dict(i) for i in read.get("issues") or [] if i.get("code")]
    codes = {i["code"] for i in issues}

    def add(code: str, detail: str):
        if code not in codes:
            issues.append({"code": code, "detail": detail, "by": "rule"})
            codes.add(code)

    doi, knew, filed = _date(read.get("date_of_injury")), _date(read.get("date_employer_knew")), _date(read.get("date_claim_form_received"))
    by_doc = {k: _date(v) for k, v in (read.get("dates_by_document") or {}).items() if _date(v)}
    if read.get("injury_type") != "cumulative" and len(set(by_doc.values())) > 1:
        add("date_conflict", f"documents disagree on the date of injury: {by_doc}")
    if not cms.program(read.get("policy_number")):
        add("unknown_policy", f"policy {read.get('policy_number')!r} is not a program in the claims system")
    dup = cms.open_claim_for(read.get("employee_name", ""), doi)
    if dup:
        add("possible_duplicate", f"open claim {dup['claim_no']} has the same worker and date of injury")
    if read.get("injury_type") != "cumulative" and doi and knew and d(knew) < d(doi):
        add("date_order_error", f"employer knew {knew} before the injury on {doi}")
    if knew and filed and d(filed) < d(knew):
        add("date_order_error", f"claim form received {filed} before the employer knew {knew}")
    if not doi or not knew or not read.get("employee_name"):
        add("missing_required", "date of injury, date employer knew, or employee name is missing")
    if read.get("claim_form_present") and not read.get("claim_form_signed"):
        add("signature_missing", "the DWC-1 is not signed")
    for ev in read.get("evidence") or []:
        name = (ev.get("file") or "").strip()
        text = file_text(packet_id, "email" if name.lower() in {"email", "email.json", "the email"} else name)
        if text is not None and norm(ev.get("quote", "")) not in text:
            add("evidence_not_found", f"quote for {ev.get('field')} not found in {name}: {ev.get('quote', '')[:60]!r}")

    flags = []
    if late_employer_report(knew, _date(read.get("employer_report_date"))):
        flags.append("late_employer_report")

    if codes & BLOCKING:
        route = "examiner_review"
    elif not read.get("claim_form_present"):
        route = "report_only"
    elif read.get("recommendation") == "examiner_review":
        route = "examiner_review"
        add("other", "the reader asked for an examiner without naming a rule")
    else:
        route = "create_claim"


    lost = bool(read.get("lost_time"))
    claim_type = "indemnity" if (lost or read.get("hospitalized_overnight") or read.get("injury_type") == "death") else "medical_only"
    record = {
        "packet": packet_id, "route": route, "employee": read.get("employee_name"), "policy": read.get("policy_number"),
        "doi": doi, "time": (read.get("time_of_injury_24h") or "").strip(), "knew": knew,
        "filed": filed if read.get("claim_form_present") else None, "lost_time": lost, "claim_type": claim_type,
        "body_parts": read.get("body_parts") or [], "description": read.get("injury_description_en", ""),
        "issues": issues, "flags": flags,
        "clocks": clocks(knew, filed if read.get("claim_form_present") else None, _date(read.get("employer_report_date")),
                         disability=claim_type == "indemnity"),
        "note": read.get("examiner_note", ""),
    }
    record["write_back"] = cms.write_back(record)
    return record
