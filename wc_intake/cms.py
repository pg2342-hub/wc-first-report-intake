"""A stand-in for the claims administration system: the programs (self-insured employers) the TPA
handles, the claims already open, and a write-back that can only queue a claim for an examiner.

In the pilot nothing is sent to the injured worker and nothing is accepted or denied by the agent.
"""

from __future__ import annotations

from .cases_spec import EMPLOYERS, OPEN_CLAIMS

PROGRAMS = {e["policy"]: {"key": k, "name": e["name"]} for k, e in EMPLOYERS.items() if k != "XYZ"}
ALLOWED_STATUS = {"pending_examiner_confirmation", "examiner_review", "incident_only"}


def program(policy: str | None) -> dict | None:
    return PROGRAMS.get((policy or "").strip().upper())


def open_claim_for(employee: str, doi: str | None) -> dict | None:
    name = " ".join((employee or "").lower().split())
    for c in OPEN_CLAIMS:
        if c["status"] == "open" and c["employee"].lower() == name and c["doi"] == doi:
            return c
    return None


def write_back(record: dict) -> dict:
    status = {"create_claim": "pending_examiner_confirmation", "examiner_review": "examiner_review",
              "report_only": "incident_only"}[record["route"]]
    assert status in ALLOWED_STATUS
    return {"status": status, "notices_sent": 0, "decision_made": False}
