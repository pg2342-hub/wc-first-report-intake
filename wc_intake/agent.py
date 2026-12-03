"""The Claude step: read one intake packet (the email plus its PDFs or faxed page images) and fill
in the claim setup, with a quote for each key date.

The model reads and reports. Code (wc_intake/guard.py) checks the policy, looks for an open claim,
compares the dates across documents, verifies quotes against the PDF text, computes every
deadline, and decides whether the claim can be queued or must go to an examiner.
"""

from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path

MODEL = os.environ.get("INTAKE_MODEL", "claude-opus-5-5")
PRICE_IN, PRICE_OUT = 4.0 / 1e6, 20.0 / 1e6  # USD per token, list price

ISSUES = ["signature_missing", "date_conflict", "cumulative_trauma", "death", "attorney", "compensability_question",
          "date_order_error", "missing_required", "other"]

SYSTEM = """You set up new workers' compensation claims for a California third-party administrator.
An employer has emailed an intake packet: usually the employee's claim form (DWC-1), the employer's report
of injury, and sometimes the doctor's first report. Some packets are faxed page images. Some employee
sections are written in Spanish.

Read every document and the email, then fill in the claim setup:
- Dates as YYYY-MM-DD. Leave a date empty if no document gives it; never guess.
- date_of_injury: the date the injury happened. For cumulative trauma, the start of the period.
- date_employer_knew: DWC-1 item 11 (date employer first knew of injury), or the employer report's equivalent.
- date_claim_form_received: DWC-1 item 13 (date the employer received the completed claim form). Empty if
  there is no DWC-1 in the packet.
- dates_by_document: the date of injury exactly as each document states it (empty if a document is absent).
- lost_time: true if the worker missed, or the doctor has taken them off, at least one full day or shift
  beyond the date of injury. A doctor's off-work order counts even if the employer report says no.
- time_of_injury_24h: HH:MM. If the email corrects a value on the forms, use the correction.
- injury_description_en: one plain English sentence, translated if the employee wrote in Spanish.
- issues: anything a claims examiner must decide before the claim is set up. Use these codes:
  signature_missing (the employee or filer did not sign the DWC-1), date_conflict (documents disagree on
  the date of injury), cumulative_trauma (injury built up over a period, no single incident), death,
  attorney (the worker has a lawyer or a letter of representation), compensability_question (facts that
  put work-relatedness in doubt, such as a commute in a personal vehicle before the shift), date_order_error
  (dates that cannot all be true, such as the employer knowing before the injury), missing_required, other.
- evidence: for date_of_injury, date_employer_knew and date_claim_form_received, the file it came from and
  a short quote copied exactly from that file (or the email) that shows it.
- recommendation: create_claim when the packet is a complete, signed claim with no issues;
  examiner_review when there is any issue; report_only when there is an employer report but no claim form.

You never accept, deny or pay a claim, and you never write to the injured worker."""

SCHEMA_PROPS = {
    "employee_name": {"type": "string"},
    "employer_name": {"type": "string"},
    "policy_number": {"type": "string"},
    "injury_type": {"type": "string", "enum": ["specific", "cumulative", "death"]},
    "date_of_injury": {"type": "string"},
    "time_of_injury_24h": {"type": "string"},
    "date_employer_knew": {"type": "string"},
    "date_claim_form_received": {"type": "string"},
    "employer_report_date": {"type": "string"},
    "claim_form_present": {"type": "boolean"},
    "claim_form_signed": {"type": "boolean"},
    "dates_by_document": {"type": "object", "properties": {
        "claim_form": {"type": "string"}, "employer_report": {"type": "string"}, "doctor_report": {"type": "string"}}},
    "body_parts": {"type": "array", "items": {"type": "string"}},
    "injury_description_en": {"type": "string"},
    "lost_time": {"type": "boolean"},
    "last_day_worked": {"type": "string"},
    "hospitalized_overnight": {"type": "boolean"},
    "initial_exam_date": {"type": "string"},
    "treating_physician": {"type": "string"},
    "issues": {"type": "array", "items": {"type": "object", "properties": {
        "code": {"type": "string", "enum": ISSUES}, "detail": {"type": "string"}}}},
    "evidence": {"type": "array", "items": {"type": "object", "properties": {
        "field": {"type": "string", "enum": ["date_of_injury", "date_employer_knew", "date_claim_form_received"]},
        "file": {"type": "string"}, "quote": {"type": "string"}}}},
    "recommendation": {"type": "string", "enum": ["create_claim", "examiner_review", "report_only"]},
    "examiner_note": {"type": "string"},
}


def _closed(schema: dict) -> dict:
    """Structured outputs need every object closed and every property required."""
    if schema.get("type") == "object":
        return {**schema, "additionalProperties": False, "required": list(schema["properties"]),
                "properties": {k: _closed(v) for k, v in schema["properties"].items()}}
    if schema.get("type") == "array":
        return {**schema, "items": _closed(schema["items"])}
    return schema


SCHEMA = _closed({"type": "object", "properties": SCHEMA_PROPS})


def content(packet_dir: Path) -> list[dict]:
    msg = json.loads((packet_dir / "email.json").read_text(encoding="utf-8"))
    blocks: list[dict] = [{"type": "text", "text": "EMAIL\nFrom: {from}\nSubject: {subject}\nReceived: {received_at}\n\n{body}\n\n"
                           "Attachments follow in order: {att}".format(att=", ".join(msg["attachments"]), **msg)}]
    for name in msg["attachments"]:
        data = base64.standard_b64encode((packet_dir / name).read_bytes()).decode()
        blocks.append({"type": "text", "text": f"FILE: {name}"})
        if name.endswith(".pdf"):
            blocks.append({"type": "document", "title": name,
                           "source": {"type": "base64", "media_type": "application/pdf", "data": data}})
        else:
            blocks.append({"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}})
    blocks.append({"type": "text", "text": "Fill in the claim setup for this packet."})
    return blocks


def read_packet(packet_dir: Path, client) -> tuple[dict, dict]:
    t0 = time.time()
    with client.messages.stream(model=MODEL, max_tokens=16000, system=SYSTEM,
                                output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
                                messages=[{"role": "user", "content": content(packet_dir)}]) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"stop_reason {msg.stop_reason}")
    body = next(b.text for b in msg.content if b.type == "text")
    usage = {"model": msg.model, "input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens,
             "latency_s": round(time.time() - t0, 2)}
    usage["cost_usd"] = round(usage["input_tokens"] * PRICE_IN + usage["output_tokens"] * PRICE_OUT, 5)
    return json.loads(body), usage
