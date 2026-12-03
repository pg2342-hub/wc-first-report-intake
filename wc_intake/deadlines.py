"""California claim-setup clocks, computed in code so the model never does date math.

Every clock cites the rule it comes from; the quotes are in sources/rules.json.
Working days skip weekends and California state holidays (list below, 2026 to early 2027).
"""

from __future__ import annotations

from datetime import date, timedelta

HOLIDAYS = {
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-03-31", "2026-05-25", "2026-09-07",
    "2026-11-11", "2026-11-26", "2026-11-27", "2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15",
}


def d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def working_days_after(start: date, n: int) -> date:
    cur = start
    while n:
        cur += timedelta(days=1)
        if cur.weekday() < 5 and cur.isoformat() not in HOLIDAYS:
            n -= 1
    return cur


def clocks(knew: str | None, filed: str | None, report_date: str | None = None, disability: bool = False) -> list[dict]:
    """The clocks a new claim starts. `filed` is the date the employer received the completed DWC-1.

    The 14-day clock (8 CCR 9812(a)) applies only when the injury causes or is claimed to cause temporary
    disability, so it is started only on claims with lost time, a hospital stay or a death."""
    k, f = d(knew), d(filed)
    out = []
    if f:
        out.append({"id": "copies", "label": "Employer dates the DWC-1 and sends copies", "due": working_days_after(f, 1).isoformat(),
                    "rule": "dwc1_employer_note"})
        out.append({"id": "medical_auth", "label": "Authorize treatment (up to $10,000 until accepted or denied)",
                    "due": working_days_after(f, 1).isoformat(), "rule": "dwc1_cover_10000"})
    if k and disability:
        out.append({"id": "notice_14", "label": "First disability payment or delay notice", "due": (k + timedelta(days=14)).isoformat(),
                    "rule": "ccr_9812_a1"})
    if k:
        out.append({"id": "employer_report", "label": "Employer's report of injury (Form 5020), 5 days", "due": (k + timedelta(days=5)).isoformat(),
                    "rule": "ccr_14001_e", "met_on": report_date})
    if f:
        out.append({"id": "decision_90", "label": "Accept or deny, or the claim is presumed compensable", "due": (f + timedelta(days=90)).isoformat(),
                    "rule": "ccr_9812_g1"})
    return out


def late_employer_report(knew: str | None, report_date: str | None) -> bool:
    if not (knew and report_date):
        return False
    return d(report_date) > d(knew) + timedelta(days=5)
