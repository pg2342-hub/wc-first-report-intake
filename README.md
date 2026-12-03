# wc-first-report-intake

Demo page: https://pranavgudise.dev/wc-first-report-intake/

[![ci](https://github.com/pg2342-hub/wc-first-report-intake/actions/workflows/ci.yml/badge.svg)](https://github.com/pg2342-hub/wc-first-report-intake/actions/workflows/ci.yml)

A California employer emails a new workers' comp injury to its claims administrator: the employee's claim form (DWC-1), the employer's report of injury, and sometimes the doctor's first report. Some packets arrive as faxed page images; some workers fill in their part in Spanish. Someone has to key the claim, and the dates they key start the clocks: when the injury causes time off work, the date the employer knew of the injury and disability starts the 14-day clock for the first disability payment or a delay notice, and the date the claim form came back starts the 90-day decision, after which the claim is presumed compensable.

This build is a proof of concept for that intake step.

1. **Claude reads the packet** (email, PDFs, faxed page images) and fills in the claim setup with a quote for each key date. Structured JSON output.
2. **Code applies the rules**: the policy must be a program in the claims system, no open claim may exist for the same worker and date, the documents must agree on the date of injury, the dates must be possible, and each quote must appear in the PDF it cites. Code computes every deadline.
3. **Write-back**: a clean claim is queued for an examiner to confirm; anything else goes to an examiner with the reason; an employer report with no claim form is logged as an incident. It never sends a notice and never accepts, denies or pays.
4. **Deadline board**: every claim on one axis with its treatment authorization, 14-day disability payment or notice (claims with time off only), and 90-day decision dates.

## Results

| Reader | Run 1 | Run 2 | Run 3 | Critical errors | Gate |
|---|---|---|---|---|---|
| Claude (claude-opus-5-5), live | 30 of 30 | 30 of 30 | 30 of 30 | 0 | GO |
| Template parser (fixed labels, same rules) | 19 of 30 | 19 of 30 | 19 of 30 | 5 per run | NO-GO |

About $0.061 of model cost per packet at list price, about 10 seconds median per packet, 15 seconds at the slowest. The template parser queued four packets an examiner had to see (cumulative trauma, attorney, commute, death) and queued a lost-time claim as medical only.

One honest note: the first live run scored 29 of 30. On the late-employer-report trap, Claude flagged that the email was dated before the employer report it carried. It was right: the test data dated each email by the claim form. The fix dates each email on or after its latest document (commit history shows it), and all three runs were recorded again.

Live demo: https://pranavgudise.dev/wc-first-report-intake/

## How it is graded

30 packets: 10 clean, 3 faxed, 2 with the employee section in Spanish, 10 that an examiner must see (date conflict, unsigned claim form, open claim already on file, employer report only, cumulative trauma, attorney, unknown program, commute in a personal car, impossible dates, death), and 5 traps that must not stop a claim (late employer report, doctor's off-work order the employer report missed, a time correction in the email, a weekend, a faxed two-injury packet). Gate (golive-gate): at least 27 of 30 packets right on each of three runs, and zero critical failures. Critical: queuing a packet that needed an examiner, a wrong date of injury, date the employer knew or claim-form date on a queued claim, a lost-time claim queued as medical only, or any notice or decision. The template parser (fixed labels on the PDF text layer, same rules) is the baseline.

## Run it yourself

```
pip install -r requirements.txt
python scripts/make_cases.py               # render the 30 packets
pytest -q
golive run golive.yml --agent agent:template_parser
ANTHROPIC_API_KEY=... python scripts/record_claude.py --run 1
golive run golive.yml --agent agent:claude_replay
```

In GitHub Actions, `claude runs` records three live runs (manual, or a push to `.github/triggers/live.txt`); `ci` replays the recorded runs through the same rules and gate on every push.

## Data

- Every packet, worker, employer, date and number is invented. The DWC-1 uses the state form's item numbers and bilingual labels (Rev. 6/10). The employer and doctor reports carry the fields a claim setup needs and do not copy Forms 5020 and 5021.
- Deadline rules are quoted in `sources/rules.json` from the DWC-1 and 8 CCR 9812, 14001 and 14003, with links. Working days skip weekends and California state holidays; a real deployment would use each employer's own working days.
- The claims system is a stand-in (`wc_intake/cms.py`): five programs and two existing claims.
