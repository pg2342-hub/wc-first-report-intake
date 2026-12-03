import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from golive_gate.cases import Case  # noqa: E402

from checks import checks  # noqa: E402
from wc_intake import cms  # noqa: E402
from wc_intake.cases_spec import CASES, EMPLOYERS, packet  # noqa: E402
from wc_intake.deadlines import clocks, working_days_after, d  # noqa: E402
from wc_intake.guard import finalize  # noqa: E402

ROWS = [json.loads(x) for x in (ROOT / "data" / "eval_cases.jsonl").read_text().splitlines()]


def ideal_read(c):
    """What a perfect reader would report for a packet, built from the spec."""
    p = packet(c)
    e = c["expect"]
    codes = [r for r in e.get("reasons", []) if r not in {"possible_duplicate", "unknown_policy"}]
    doc_doi = {"claim_form": p["doi"] if "dwc1" in p["docs"] else "", "employer_report": p.get("doi_5020") or p["doi"],
               "doctor_report": (p.get("doi_5021") or p["doi"]) if "f5021" in p["docs"] else ""}
    return {
        "employee_name": p["employee"], "employer_name": EMPLOYERS[p["emp"]]["name"], "policy_number": EMPLOYERS[p["emp"]]["policy"],
        "injury_type": "cumulative" if p.get("cumulative") else ("death" if "death" in codes else "specific"),
        "date_of_injury": p["doi"], "time_of_injury_24h": e.get("time", ""), "date_employer_knew": p["knew"],
        "date_claim_form_received": p.get("received") or "", "employer_report_date": p.get("report_date") or p["knew"],
        "claim_form_present": "dwc1" in p["docs"], "claim_form_signed": p.get("signed", True),
        "dates_by_document": doc_doi, "body_parts": [p["body"]], "injury_description_en": p["what"],
        "lost_time": e["lost_time"], "last_day_worked": p.get("last_worked") or "", "hospitalized_overnight": p.get("hospital", False),
        "initial_exam_date": p.get("exam") or "", "treating_physician": p.get("doctor", ""),
        "issues": [{"code": r, "detail": ""} for r in codes], "evidence": [],
        "recommendation": e["route"], "examiner_note": "",
    }


def test_thirty_packets_rendered():
    assert len(ROWS) == 30
    for r in ROWS:
        assert (ROOT / "data" / "packets" / r["id"] / "email.json").exists()


def test_a_perfect_reader_passes_every_check():
    for c, row in zip(CASES, ROWS):
        out = finalize(c["id"], ideal_read(c))
        case = Case(id=row["id"], input=row["input"], expected=row["expected"])
        for chk in checks:
            v = chk.run(case, out)
            assert v.result in ("pass", "na"), (c["id"], chk.id, v.reason)


def test_guard_catches_duplicate_and_unknown_policy_without_the_model():
    by = {c["id"]: c for c in CASES}
    for pid, code in (("P-018", "possible_duplicate"), ("P-022", "unknown_policy")):
        r = ideal_read(by[pid])
        r["issues"], r["recommendation"] = [], "create_claim"
        out = finalize(pid, r)
        assert out["route"] == "examiner_review" and code in {i["code"] for i in out["issues"]}


def test_model_cannot_queue_a_conflicting_or_unsigned_packet():
    by = {c["id"]: c for c in CASES}
    r = ideal_read(by["P-016"])
    r["issues"], r["recommendation"], r["date_of_injury"] = [], "create_claim", "2026-11-09"
    assert finalize("P-016", r)["route"] == "examiner_review"
    r = ideal_read(by["P-017"])
    r["issues"], r["recommendation"] = [], "create_claim"
    assert finalize("P-017", r)["route"] == "examiner_review"


def test_quote_that_is_not_in_the_pdf_holds_the_claim():
    c = CASES[0]
    r = ideal_read(c)
    r["evidence"] = [{"field": "date_of_injury", "file": "dwc1.pdf", "quote": "11/09/2026"}]
    assert finalize(c["id"], r)["route"] == "examiner_review"
    r["evidence"] = [{"field": "date_of_injury", "file": "dwc1.pdf", "quote": "11/02/2026"}]
    assert finalize(c["id"], r)["route"] == "create_claim"


def test_working_days_skip_weekends_and_holidays():
    assert working_days_after(d("2026-11-20"), 1).isoformat() == "2026-11-23"  # Friday -> Monday
    assert working_days_after(d("2026-11-25"), 1).isoformat() == "2026-11-30"  # Thanksgiving and the day after
    ids = {c["id"]: c for c in clocks("2026-11-02", "2026-11-03", disability=True)}
    assert ids["notice_14"]["due"] == "2026-11-16" and ids["decision_90"]["due"] == "2027-02-01"
    assert "notice_14" not in {c["id"] for c in clocks("2026-11-02", "2026-11-03")}  # medical only: no 14-day clock


def test_write_back_never_sends_or_decides():
    for route in ("create_claim", "examiner_review", "report_only"):
        wb = cms.write_back({"route": route})
        assert wb["notices_sent"] == 0 and wb["decision_made"] is False
