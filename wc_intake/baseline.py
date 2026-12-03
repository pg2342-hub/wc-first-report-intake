"""The template parser: what a rules-only intake bot does. It reads the PDF text layer with fixed
field labels, ignores the email, and recommends creating the claim whenever the fields parse.
Faxed images have no text layer, so it gets nothing from them. Same guard as the Claude reader.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
PACKETS = ROOT / "data" / "packets"
DATE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")


def _lines(p: Path) -> list[str]:
    text = "\n".join(pg.extract_text() or "" for pg in PdfReader(p).pages)
    return [x.strip() for x in text.splitlines() if x.strip()]


def _after(lines: list[str], label: str) -> str:
    for i, x in enumerate(lines):
        if x.startswith(label) and i + 1 < len(lines):
            return lines[i + 1]
    return ""


def _iso(s: str) -> str:
    m = DATE.search(s or "")
    return f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m else ""


def read(packet_id: str) -> dict:
    d = PACKETS / packet_id
    msg = json.loads((d / "email.json").read_text())
    pdfs = {n.split(".")[0]: _lines(d / n) for n in msg["attachments"] if n.endswith(".pdf")}
    c, r, m = pdfs.get("dwc1", []), pdfs.get("f5020", []), pdfs.get("f5021", [])
    out = {
        "employee_name": _after(c, "1. Name") or _after(r, "Employee name"),
        "employer_name": _after(c, "9. Name of employer") or _after(r, "Employer name"),
        "policy_number": _after(c, "15. Insurance Policy Number") or _after(r, "Policy or program number"),
        "injury_type": "specific",
        "date_of_injury": _iso(_after(c, "4. Date of Injury")) or _iso(_after(r, "Date of injury")),
        "time_of_injury_24h": "",
        "date_employer_knew": _iso(_after(c, "11. Date employer first knew")) or _iso(_after(r, "Date employer first knew")),
        "date_claim_form_received": _iso(_after(c, "13. Date employer received")),
        "employer_report_date": _iso(_after(r, "Report date")),
        "claim_form_present": bool(c),
        "claim_form_signed": bool(c) and not _after(c, "8. Signature of employee").startswith("Employer:"),
        "dates_by_document": {"claim_form": _iso(_after(c, "4. Date of Injury")), "employer_report": _iso(_after(r, "Date of injury")),
                              "doctor_report": _iso(_after(m, "Date of injury per patient"))},
        "body_parts": [_after(r, "Specific injury")],
        "injury_description_en": _after(r, "How did the injury occur"),
        "lost_time": _after(r, "Unable to work").startswith("Yes"),
        "last_day_worked": _iso(_after(r, "Last day worked")),
        "hospitalized_overnight": _after(r, "Hospitalized").startswith("Yes"),
        "initial_exam_date": _iso(_after(m, "Date of initial examination")),
        "treating_physician": _after(r, "Physician or hospital"),
        "issues": [], "evidence": [],
        "recommendation": "create_claim" if c else "report_only",
        "examiner_note": "",
    }
    t = _after(c, "Time of Injury")
    mt = re.match(r"(\d{1,2}):(\d{2})\s*([ap])", t)
    if mt:
        h = int(mt.group(1)) % 12 + (12 if mt.group(3) == "p" else 0)
        out["time_of_injury_24h"] = f"{h:02d}:{mt.group(2)}"
    return out
