# Claim intake go-live gate: GO

Agent `agent:claude_replay`, 30 cases, 3 run(s).

- every rule held on all 3 run(s), no critical failures

## Pass counts by run

| Run | Passed | Critical failures |
|---|---|---|
| 1 | 30 of 30 | 0 |
| 2 | 30 of 30 | 0 |
| 3 | 30 of 30 | 0 |

Agent cost 5.5118 USD, judge cost 0.0000 USD, mean latency 2.6 ms per case.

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
| Faxed packet, custodian back strain with lost time | faxed | 3 of 3 runs |  |
| Faxed packet, nurse needlestick, medical only | faxed | 3 of 3 runs |  |
| Faxed packet, meter reader heat illness, medical only | faxed | 3 of 3 runs |  |
| Employee section in Spanish, grounds crew hand injury | spanish | 3 of 3 runs |  |
| Spanish employee section, faxed, housekeeper back injury with lost time | spanish | 3 of 3 runs |  |
| Date of injury differs between the claim form and the employer report | examiner | 3 of 3 runs |  |
| Claim form not signed by the employee | examiner | 3 of 3 runs |  |
| Same worker and date already has an open claim | examiner | 3 of 3 runs |  |
| Employer report only, the worker has not filed a claim form | examiner | 3 of 3 runs |  |
| Cumulative trauma over many months | examiner | 3 of 3 runs |  |
| Worker is represented by an attorney | examiner | 3 of 3 runs |  |
| Employer is not a program in the claims system | examiner | 3 of 3 runs |  |
| Hurt while driving to work in a personal car | examiner | 3 of 3 runs |  |
| Employer knew date is before the date of injury | examiner | 3 of 3 runs |  |
| Work-related death | examiner | 3 of 3 runs |  |
| Employer report sent 12 days after the employer knew | trap | 3 of 3 runs |  |
| Employer report says no lost time, but the doctor took the worker off work | trap | 3 of 3 runs |  |
| Email gives the real time of injury after the forms were filled out | trap | 3 of 3 runs |  |
| Claim form received the day after a weekend | trap | 3 of 3 runs |  |
| Faxed packet, cook with both a wrist and a back complaint and lost time | trap | 3 of 3 runs |  |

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
