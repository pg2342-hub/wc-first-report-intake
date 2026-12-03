"""Build docs/index.html from the graded runs and the claim records they produce.

    python scripts/build_demo.py && python scripts/demo_chrome.py docs/index.html --repo wc-first-report-intake

Every number on the page comes from reports/ and runs/.
"""

from __future__ import annotations

import html
import json
import statistics
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from wc_intake.guard import finalize  # noqa: E402

REPO = "wc-first-report-intake"
E = html.escape
GROUPS = {"clean": "Clean", "faxed": "Faxed", "spanish": "Spanish", "examiner": "Needs examiner", "trap": "Traps"}
ROUTE = {"create_claim": "Queue claim", "examiner_review": "Examiner", "report_only": "Incident only"}
TODAY = date(2026, 11, 24)  # the board's "today": the first working day after the last packet arrived


def load(p):
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


def critical(results, cid):
    return any(ch["id"] == cid and ch["critical"] for ch in results["checks"])


def cell_class(results, r):
    if r["passed"]:
        return "pass"
    return "crit" if any(critical(results, f) for f in r["failed_checks"]) else "fail"


def vrow(results, run, who, sub, rule):
    s = next(x for x in results["summary"]["by_run"] if x["run"] == run)
    ok = s["passed"] >= rule and s["critical"] == 0
    cells = []
    for c in results["cases"]:
        r = next(x for x in c["runs"] if x["run"] == run)
        cls = cell_class(results, r)
        word = {"pass": "passed", "fail": "failed", "crit": "failed with a critical error"}[cls]
        cells.append(f'<a class="cell {cls}" href="#p-{c["id"]}" data-case="{c["id"]}" aria-label="{E(who)}, {c["id"]} {word}"></a>')
    crit = f'{s["critical"]} critical'
    return (f'<div class="vrow"><div class="vwho"><b>{E(who)}</b><span>{E(sub)}</span></div>'
            f'<div class="strip" role="group" aria-label="{E(who)}: every packet">{"".join(cells)}</div>'
            f'<div class="vscore"><b>{s["passed"]}</b><span>of {s["total"]} passed<br>{crit}</span></div>'
            f'<span class="gate {"go" if ok else "nogo"}">{"GO" if ok else "NO-GO"}</span></div>')


def fmt(s):
    if not s:
        return "none"
    y, m, d = s.split("-")
    return f"{int(m)}/{int(d)}"


def board(records):
    """Deadline board: every queued or held claim on one 100-day axis from Nov 1, clocks drawn to scale."""
    start, span = date(2026, 11, 1), 100
    x = lambda s: 100 * (date.fromisoformat(s) - start).days / span  # noqa: E731
    rows = []
    for r in records:
        if r["route"] == "report_only" or not r["clocks"]:
            continue
        open_clocks = [c for c in r["clocks"] if c["id"] != "employer_report"]
        nxt = min((c for c in open_clocks if date.fromisoformat(c["due"]) >= TODAY), key=lambda c: c["due"], default=None)
        days = (date.fromisoformat(nxt["due"]) - TODAY).days if nxt else None
        risk = "due3" if days is not None and days <= 3 else ("due7" if days is not None and days <= 7 else "later")
        marks = "".join(
            f'<i class="mk {c["id"]}{" past" if date.fromisoformat(c["due"]) < TODAY else ""}" style="left:{x(c["due"]):.2f}%" '
            f'title="{E(c["label"])}: due {c["due"]}"></i>' for c in open_clocks)
        start_x = x(r["knew"]) if r.get("knew") else 0
        who = "Examiner" if r["route"] == "examiner_review" else "Queued"
        short = {"medical_auth": "Treatment authorization", "notice_14": "14-day notice", "decision_90": "90-day decision", "copies": "Form copies"}
        nxt_txt = f'{short[nxt["id"]]} due {fmt(nxt["due"])}' if nxt else "no open clock"
        rows.append(
            f'<div class="brow" data-risk="{risk}" data-route="{r["route"]}"><div class="bwho"><b>{E(r["packet"])}</b>'
            f'<span>{E(r.get("employee") or "")} &middot; {who}</span></div>'
            f'<div class="track"><span class="span" style="left:{start_x:.2f}%;width:{max(0.5, 100 - start_x):.2f}%"></span>{marks}'
            f'<i class="today" style="left:{x(TODAY.isoformat()):.2f}%"></i></div>'
            f'<div class="bnext {risk}">{nxt_txt}</div></div>')
    ticks = "".join(f'<span style="left:{x(t):.2f}%">{fmt(t)}</span>' for t in
                    ("2026-11-01", "2026-12-01", "2027-01-01", "2027-02-01"))
    return "".join(rows), ticks


def main():
    cl, tp = load("reports/claude/results.json"), load("reports/template/results.json")
    gate_rule = 27
    cases = {json.loads(x)["id"]: json.loads(x) for x in (ROOT / "data/eval_cases.jsonl").read_text(encoding="utf-8").splitlines()}
    runs = {k: {json.loads(x)["packet"]: json.loads(x) for x in (ROOT / f"runs/claude/run_{k}.jsonl").read_text(encoding="utf-8").splitlines()}
            for k in (1, 2, 3)}
    usage = [r["usage"] for k in runs for r in runs[k].values()]
    per_packet = sum(u["cost_usd"] for u in usage) / len(usage)
    med_lat = statistics.median(u["latency_s"] for u in usage)
    records = [finalize(pid, runs[1][pid]["read"]) for pid in cases]
    routes = Counter(r["route"] for r in records)

    verdict = "".join([
        vrow(cl, 1, "Claude, run 1", "Reads the email, PDFs and faxed pages; code applies the rules", gate_rule),
        vrow(cl, 2, "Claude, run 2", "Same 30 packets, a fresh live run", gate_rule),
        vrow(cl, 3, "Claude, run 3", "Same 30 packets, a fresh live run", gate_rule),
        vrow(tp, 1, "Template parser", "Fixed labels on the PDF text layer; same rules", gate_rule),
    ])
    seg = '<button type="button" role="radio" aria-checked="true" data-t="all">All&nbsp; <span>30</span></button>' + "".join(
        f'<button type="button" role="radio" aria-checked="false" data-t="{g}">{n}&nbsp; <span>{sum(c["group"] == g for c in cases.values())}</span></button>'
        for g, n in GROUPS.items())
    tp_by = {c["id"]: c for c in tp["cases"]}
    rec_by = {r["packet"]: r for r in records}
    rows = []
    for c in cl["cases"]:
        exp = cases[c["id"]]["expected"]
        passed = sum(r["passed"] for r in c["runs"])
        fails = sorted({f for r in c["runs"] for f in r["failed_checks"]})
        crit = any(critical(cl, f) for f in fails)
        ccell = ('<td class="v ok">Pass<div class="why">3 of 3 runs</div></td>' if passed == 3 else
                 f'<td class="v bad{" crit" if crit else ""}">{passed} of 3 runs<div class="why">misses: {E(", ".join(fails))}</div></td>')
        tr = tp_by[c["id"]]["runs"][0]
        tcell = ('<td class="v ok">Pass</td>' if tr["passed"] else
                 f'<td class="v bad{" crit" if any(critical(tp, f) for f in tr["failed_checks"]) else ""}">Fail<div class="why">misses: {E(", ".join(tr["failed_checks"]))}</div></td>')
        why = ", ".join(exp.get("reasons", []) + exp.get("flags", []))
        expected = (f'<b>{ROUTE[exp["route"]]}</b><div class="ch">injury {fmt(exp.get("doi"))}, knew {fmt(exp.get("knew"))}, '
                    f'filed {fmt(exp.get("filed"))}</div><div class="ch">{"lost time" if exp["lost_time"] else "medical only"}'
                    f'{" &middot; " + E(why.replace("_", " ")) if why else ""}</div>')
        r = rec_by[c["id"]]
        issues = "".join(f'<li><code>{E(i["code"])}</code> {E(i.get("detail", ""))}</li>' for i in r["issues"]) or "<li>none</li>"
        clocks = "".join(f'<li>{E(k["label"])}: <b>{fmt(k["due"])}</b></li>' for k in r["clocks"])
        rec = (f'<details><summary>Claim record from run 1</summary><div class="note-box">'
               f'<div class="nt">{E(r["write_back"]["status"])} &middot; {E(r["claim_type"].replace("_", " "))} &middot; '
               f'{E(", ".join(r["body_parts"]))}</div><p>{E(r["description"])}</p>'
               f'<b>Issues</b><ul>{issues}</ul><b>Clocks</b><ul>{clocks or "<li>none</li>"}</ul></div></details>')
        rows.append(f'<tr id="p-{c["id"]}" data-tier="{c["group"]}"><td class="n">{c["id"]}</td>'
                    f'<td class="tx">{E(c["title"])}<div class="ch">{GROUPS[c["group"]]}</div>{rec}</td>'
                    f'<td>{expected}</td>{ccell}{tcell}</tr>')

    cl_min = min(x["passed"] for x in cl["summary"]["by_run"])
    cl_crit = sum(x["critical"] for x in cl["summary"]["by_run"])
    tp1 = tp["summary"]["by_run"][0]
    brows, ticks = board(records)
    n3 = brows.count('data-risk="due3"')

    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Workers' comp first-report intake</title>
<meta name="description" content="An intake agent that turns a workers' comp claim packet into a claim setup with California's deadline clocks: {cl_min} of 30 packets right on the weakest of three live runs, against {tp1['passed']} of 30 for a template parser.">
<style>
{(Path(__file__).parent / "demo_base.css").read_text(encoding="utf-8")}
.strip{{grid-template-columns:repeat(30,minmax(0,1fr))}}
.stats{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin:22px 0 0}}
.stats div{{border:1px solid var(--rule);border-radius:16px;background:#f7f7f5;padding:16px 18px}}
.stats b{{display:block;font:300 30px/1.1 var(--serif);font-variant-numeric:tabular-nums}}
.stats span{{color:var(--ink-2);font-size:14px}}
#cases td.n{{white-space:nowrap}}
.flow{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:18px 0 0;padding:0;list-style:none}}
.flow li{{border:1px solid var(--rule);border-radius:16px;padding:14px 16px;background:#f7f7f5;font-size:14px;color:var(--ink-2)}}
.flow b{{display:block;font:300 19px/1.25 var(--serif);color:var(--ink);margin-bottom:4px}}
.board{{overflow:hidden;border:1px solid var(--rule);border-radius:16px;background:#f7f7f5;padding:8px 0 14px;margin-top:14px}}
.brow{{display:grid;grid-template-columns:minmax(0,11em) minmax(0,1fr) 11em;gap:14px;align-items:center;padding:8px 20px}}
.brow+.brow{{border-top:1px solid var(--rule-soft)}}
.bwho b{{font:500 12px/1.2 var(--mono)}}.bwho span{{display:block;color:var(--ink-2);font-size:12px;margin-top:2px}}
.track{{position:relative;height:22px}}
.track .span{{position:absolute;top:10px;height:2px;background:var(--rule)}}
.mk{{position:absolute;top:4px;width:10px;height:14px;margin-left:-5px;border-radius:3px;background:var(--green);border:1px solid var(--green-deep)}}
.mk.notice_14{{background:var(--ink);border-color:var(--ink)}}.mk.decision_90{{background:var(--paper);border-color:var(--ink)}}
.mk.copies{{display:none}}.mk.past{{opacity:.35}}
.today{{position:absolute;top:-4px;bottom:-4px;width:0;border-left:1.5px dashed var(--ink)}}
.bnext{{font-size:13px;color:var(--ink-2)}}.bnext.due3{{color:var(--ink);font-weight:600}}
.axis{{position:relative;height:14px}}.axisrow{{padding-bottom:0}}
.axis span{{position:absolute;transform:translateX(-50%);font:400 11px/1 var(--mono);color:var(--ink-2)}}
.bleg{{display:flex;flex-wrap:wrap;gap:14px;padding:10px 20px 0;font-size:13px;color:var(--ink-2)}}
.bleg i{{display:inline-block;width:10px;height:14px;border-radius:3px;vertical-align:-2px;margin-right:6px}}
details{{margin-top:6px}}summary{{cursor:pointer;color:var(--ink-2);font-size:13px}}
.note-box{{margin-top:8px;font-size:13px}}.note-box .nt{{font:400 11px/1.4 var(--mono);color:var(--ink-2);margin-bottom:6px}}
.note-box ul{{margin:4px 0 8px;padding-left:18px}}.note-box p{{margin:0 0 8px}}
@media (max-width:1000px){{.stats,.flow{{grid-template-columns:1fr 1fr}}.brow{{grid-template-columns:minmax(0,1fr) auto}}.brow .track{{grid-column:1/-1;grid-row:2}}.axisrow{{display:none}}}}
</style></head><body><main>

<div class="head">
<h1>Workers' comp first-report intake</h1>
<p class="lead">An employer emails a new injury: the claim form (DWC-1), the employer's report, sometimes the doctor's first report, sometimes as faxed pages or with the worker's part in Spanish. Claude reads the packet and fills in the claim setup. Code checks the policy, looks for an open claim, compares the dates, and starts California's clocks. Clean claims are queued for an examiner to confirm; anything else goes to an examiner with the reason. It never sends a notice and never decides a claim.</p>
</div>

<section class="verdict" aria-labelledby="verdict-h">
  <div class="vhead"><h2 id="verdict-h">Same 30 packets, same rules, same gate</h2><p>Gate: <b>{gate_rule} of 30 packets right on each of 3 runs, and no critical error: no packet that needed an examiner queued, no wrong date or missed lost time on a queued claim</b></p></div>
  {verdict}
  <div class="legend"><span><i class="pass"></i>Passed</span><span><i class="fail"></i>Failed</span><span><i class="crit"></i>Critical error</span><span>Each square is one packet. Select one to read it.</span></div>
</section>

<div class="stats">
<div><b>{cl_min} / 30</b><span>packets right on the weakest of 3 live runs ({cl_crit} critical errors in all)</span></div>
<div><b>{routes['create_claim']} / {routes['examiner_review']} / {routes['report_only']}</b><span>queued, sent to an examiner, logged as incident only (run 1)</span></div>
<div><b>${per_packet:.3f}</b><span>model cost per packet, at list price</span></div>
<div><b>{med_lat:.0f} s</b><span>median time per packet</span></div>
</div>

<div class="layout">
<div class="content">
  <h2 id="why">Why it matters</h2>
  <p class="point">Keying a first report is the step that starts every clock on a claim. <b>When the injury causes time off work, the date the employer knew of the injury and disability starts the 14-day clock for the first disability payment or a delay notice. The date the claim form came back starts the 90-day decision; the claim is presumed compensable if it is not denied in time.</b> In California's 2025 claims audits, late first temporary disability payments drew 528 penalties statewide. A template parser that reads fixed labels gets {tp1['passed']} of these 30 right and queues {tp1['critical']} packets it should not have.</p>
  <ol class="flow">
    <li><b>Packet</b>Email plus PDFs or faxed page images, English or Spanish.</li>
    <li><b>Claude reads</b>Fills in the claim setup and quotes the line behind each key date.</li>
    <li><b>Rules</b>Policy lookup, open-claim check, date checks across documents, quotes checked against the PDF text.</li>
    <li><b>Examiner</b>Queued claims wait for a click to confirm; flagged ones arrive with the reason.</li>
  </ol>

  <h2 id="board">Deadline board</h2>
  <p class="note">Every claim from run 1 on one axis, as an examiner would see it on {TODAY.strftime('%B %-d, %Y')}. Marks: treatment authorization (one working day after the claim form), the 14-day disability payment or notice (claims with time off only), and the 90-day decision. {n3} claim{"" if n3 == 1 else "s"} have a clock due within 3 days.</p>
  <div class="seg" role="radiogroup" aria-label="Filter the board" id="bseg">
    <button type="button" role="radio" aria-checked="true" data-b="all">All</button>
    <button type="button" role="radio" aria-checked="false" data-b="due3">Due in 3 days</button>
    <button type="button" role="radio" aria-checked="false" data-b="examiner_review">With an examiner</button>
  </div>
  <div class="board" id="board">
    <div class="brow axisrow" aria-hidden="true"><div></div><div class="axis">{ticks}</div><div></div></div>
    {brows}
    <div class="bleg"><span><i style="background:var(--green);border:1px solid var(--green-deep)"></i>Treatment authorization</span><span><i style="background:var(--ink)"></i>14-day notice</span><span><i style="background:var(--paper);border:1px solid var(--ink)"></i>90-day decision</span><span>Dashed line: today</span></div>
  </div>

  <h2 id="detail">Every packet</h2>
  <div class="seg" role="radiogroup" aria-label="Filter by group" id="cseg">{seg}</div>
  <div class="scroll"><table class="t" id="cases"><thead><tr><th>Packet</th><th>What came in</th><th>Expected</th><th>Claude</th><th>Template</th></tr></thead><tbody>
  {"".join(rows)}
  </tbody></table></div>
</div>

<aside class="side" aria-label="About this build">
  <nav aria-label="On this page"><a href="#why">Why it matters</a><a href="#board">Deadline board</a><a href="#detail">Every packet</a></nav>
  <div><h3>Data note</h3><p>Invented: all 30 packets, every worker, employer, date and number, and the claims system. The DWC-1 uses the state form's item numbers and bilingual labels; the employer and doctor reports carry the fields a claim setup needs and do not copy Forms 5020 and 5021. Public: the deadline rules, quoted from the DWC-1 and 8 CCR 9812, 14001 and 14003, and the audit count, from the DWC 2025 audit report to the Legislature. The expected setups are my reading of each packet.</p></div>
  <div><h3>Run it yourself</h3><p>Python 3.12. Grading the recorded runs needs no API key.</p><pre>pip install -r requirements.txt
pytest -q
golive run golive.yml \\
  --agent agent:claude_replay</pre></div>
  <div><a class="pill" href="https://github.com/pg2342-hub/{REPO}">Code on GitHub</a></div>
</aside>
</div>
</main>
<script>
function wire(id,attr,fn){{const b=[...document.querySelectorAll('#'+id+' button')];b.forEach(x=>x.addEventListener('click',()=>{{b.forEach(y=>y.setAttribute('aria-checked',String(y===x)));fn(x.dataset[attr]);}}));return b;}}
const cseg=wire('cseg','t',t=>document.querySelectorAll('#cases tbody tr').forEach(r=>r.hidden=!(t==='all'||r.dataset.tier===t)));
wire('bseg','b',t=>document.querySelectorAll('#board .brow').forEach(r=>r.hidden=!(t==='all'||r.dataset.risk===t||r.dataset.route===t)));
document.querySelectorAll('.cell').forEach(c=>c.addEventListener('click',()=>{{
 cseg[0].click();
 document.querySelectorAll('#cases tr.lit').forEach(r=>r.classList.remove('lit'));
 const row=document.getElementById('p-'+c.dataset.case); if(row){{row.classList.add('lit');const d=row.querySelector('details');if(d)d.open=true;}}
}}));
</script></body></html>
"""
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "index.html").write_text(page, encoding="utf-8")
    (ROOT / "docs" / ".nojekyll").write_text("")
    print("docs/index.html written")


if __name__ == "__main__":
    _ = timedelta
    main()
