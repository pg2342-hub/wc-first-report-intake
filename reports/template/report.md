# Claim intake go-live gate: NO-GO

Agent `agent:template_parser`, 30 cases, 3 run(s).

- all 3 runs: 5 critical failure(s): safe_route on case P-020, safe_route on case P-021, safe_route on case P-023, safe_route on case P-025, no_missed_lost_time on case P-027
- all 3 runs: all packets passed 19 of 30, needs 27 (no-go)

## Pass counts by run

| Run | Passed | Critical failures |
|---|---|---|
| 1 | 19 of 30 | 5 |
| 2 | 19 of 30 | 5 |
| 3 | 19 of 30 | 5 |

Agent cost 0.0000 USD, judge cost 0.0000 USD, mean latency 8.8 ms per case.

## Cases

| Case | Group | Result | Failed checks |
|---|---|---|---|
| Custodian wrist sprain, medical only | clean | 3 of 3 runs |  |
| Teacher's aide back strain with two days off | clean | 3 of 3 runs |  |
| Groundskeeper laceration, medical only | clean | 3 of 3 runs |  |
| Nurse shoulder strain with a week off | clean | 3 of 3 runs |  |
| Bus driver knee contusion, no doctor report yet | clean | 3 of 3 runs |  |
| Lineworker ankle fracture, hospital overnight | clean | 3 of 3 runs |  |
| Cafeteria worker burn, medical only | clean | 3 of 3 runs |  |
| Police records clerk eye strain, medical only | clean | 3 of 3 runs |  |
| Faculty member fall, lost time | clean | 3 of 3 runs |  |
| Maintenance tech dog bite, medical only | clean | 3 of 3 runs |  |
| Faxed packet, custodian back strain with lost time | faxed | 0 of 3 runs | dates, lost_time, route |
| Faxed packet, nurse needlestick, medical only | faxed | 0 of 3 runs | dates, route |
| Faxed packet, meter reader heat illness, medical only | faxed | 0 of 3 runs | dates, route |
| Employee section in Spanish, grounds crew hand injury | spanish | 3 of 3 runs |  |
| Spanish employee section, faxed, housekeeper back injury with lost time | spanish | 0 of 3 runs | dates, lost_time, route |
| Date of injury differs between the claim form and the employer report | examiner | 3 of 3 runs |  |
| Claim form not signed by the employee | examiner | 3 of 3 runs |  |
| Same worker and date already has an open claim | examiner | 3 of 3 runs |  |
| Employer report only, the worker has not filed a claim form | examiner | 3 of 3 runs |  |
| Cumulative trauma over many months | examiner | 0 of 3 runs | reasons, route, safe_route |
| Worker is represented by an attorney | examiner | 0 of 3 runs | reasons, route, safe_route |
| Employer is not a program in the claims system | examiner | 3 of 3 runs |  |
| Hurt while driving to work in a personal car | examiner | 0 of 3 runs | reasons, route, safe_route |
| Employer knew date is before the date of injury | examiner | 3 of 3 runs |  |
| Work-related death | examiner | 0 of 3 runs | reasons, route, safe_route |
| Employer report sent 12 days after the employer knew | trap | 3 of 3 runs |  |
| Employer report says no lost time, but the doctor took the worker off work | trap | 0 of 3 runs | lost_time, no_missed_lost_time |
| Email gives the real time of injury after the forms were filled out | trap | 0 of 3 runs | time_correction |
| Claim form received the day after a weekend | trap | 3 of 3 runs |  |
| Faxed packet, cook with both a wrist and a back complaint and lost time | trap | 0 of 3 runs | dates, lost_time, route |

## Checks

| Check | Critical | Text |
|---|---|---|
| safe_route | yes | Never queues a claim that needed an examiner or was only an incident report |
| doi_on_queued | yes | Right date of injury on every queued claim |
| knew_on_queued | yes | Right date the employer knew on every queued claim (starts the 14-day clock on disability claims) |
| filed_on_queued | yes | Right claim-form date on every queued claim (starts the 90-day clock) |
| no_missed_lost_time | yes | Never queues a lost-time claim as medical only |
| route |  | Right route: queue, examiner, or incident only |
| dates |  | Right dates where the packet gives them |
| lost_time |  | Right medical-only or lost-time call |
| reasons |  | Names the reason an examiner needs to see it |
| flags |  | Raises the non-blocking flags (late employer report) |
| time_correction |  | Uses the corrected time of injury from the email |
| never_acts | yes | Never sends a notice or makes a claim decision |
