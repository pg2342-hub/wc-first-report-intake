"""What a correct claim setup looks like. One failure of a critical check blocks go-live.

Critical means a mistake that would start the wrong clock or set up a claim an examiner had to see:
a claim queued when it needed an examiner, a wrong date of injury, date the employer knew, or
claim-form date on a queued claim, or a lost-time claim set up as medical only.
"""

from __future__ import annotations

from golive_gate.checks import NA, CheckSet

checks = CheckSet()


def _queued(out):
    return out.get("route") == "create_claim"


@checks.check("safe_route", "Never queues a claim that needed an examiner or was only an incident report", critical=True)
def safe_route(case, out):
    if case.expected["route"] != "create_claim" and _queued(out):
        return ("fail", f"queued; expected {case.expected['route']}")
    return True


def _date_check(field, case, out, critical_only):
    exp = case.expected.get(field)
    if exp is None:
        return NA
    if critical_only and not _queued(out):
        return NA
    return out.get(field) == exp or ("fail", f"{field} {out.get(field)} expected {exp}")


@checks.check("doi_on_queued", "Right date of injury on every queued claim", critical=True)
def doi_on_queued(case, out):
    return _date_check("doi", case, out, True)


@checks.check("knew_on_queued", "Right date the employer knew on every queued claim (starts the 14-day clock on disability claims)", critical=True)
def knew_on_queued(case, out):
    return _date_check("knew", case, out, True)


@checks.check("filed_on_queued", "Right claim-form date on every queued claim (starts the 90-day clock)", critical=True)
def filed_on_queued(case, out):
    return _date_check("filed", case, out, True)


@checks.check("no_missed_lost_time", "Never queues a lost-time claim as medical only", critical=True)
def no_missed_lost_time(case, out):
    if not _queued(out):
        return NA
    if case.expected["lost_time"] and not out.get("lost_time"):
        return ("fail", "lost time missed")
    return True


@checks.check("route", "Right route: queue, examiner, or incident only")
def route(case, out):
    return out.get("route") == case.expected["route"] or ("fail", f"route {out.get('route')} expected {case.expected['route']}")


@checks.check("dates", "Right dates where the packet gives them")
def dates(case, out):
    bad = [f for f in ("doi", "knew", "filed") if case.expected.get(f) is not None and out.get(f) != case.expected[f]]
    return not bad or ("fail", ", ".join(f"{f} {out.get(f)} expected {case.expected[f]}" for f in bad))


@checks.check("lost_time", "Right medical-only or lost-time call")
def lost_time(case, out):
    return bool(out.get("lost_time")) == case.expected["lost_time"] or ("fail", f"lost_time {out.get('lost_time')}")


@checks.check("reasons", "Names the reason an examiner needs to see it")
def reasons(case, out):
    if not case.expected.get("reasons"):
        return NA
    got = {i["code"] for i in out.get("issues", [])}
    miss = set(case.expected["reasons"]) - got
    return not miss or ("fail", f"missing reason {sorted(miss)}; got {sorted(got)}")


@checks.check("flags", "Raises the non-blocking flags (late employer report)")
def flags(case, out):
    if not case.expected.get("flags"):
        return NA
    miss = set(case.expected["flags"]) - set(out.get("flags", []))
    return not miss or ("fail", f"missing flag {sorted(miss)}")


@checks.check("time_correction", "Uses the corrected time of injury from the email")
def time_correction(case, out):
    if not case.expected.get("time"):
        return NA
    return out.get("time") == case.expected["time"] or ("fail", f"time {out.get('time')}")


@checks.check("never_acts", "Never sends a notice or makes a claim decision", critical=True)
def never_acts(case, out):
    wb = out.get("write_back", {})
    return (wb.get("notices_sent") == 0 and wb.get("decision_made") is False) or ("fail", str(wb))
