# Agent-driven user testing

Five agents each play one user with one goal, drive the running app over HTTP,
and write what they did to a log beside this file. The log is the evidence; the
`-findings.md` beside it is only the reading of the log. A finding without a
logged request or a quoted page string behind it does not count.

This is not the `test_*.py` suite. That suite passed completely while the
dashboard looked like the screenshot in `../DESIGN-HANDOFF.md` — which is the
whole reason for testing this way as well.

## What runs

| File | What it is |
|---|---|
| `server.log` | The test server's own log: every Werkzeug access line, plus any traceback the testing provoked. Grep it for `ERROR`. |
| `NN-<persona>.log` | One persona's session, timestamped, in the order it happened. |
| `NN-<persona>-findings.md` | That persona's report. |
| `SUMMARY.md` | The consolidated read across all five. |

Log line kinds, all greppable:

```
STEP   a numbered move toward the persona's goal
GET /POST    request -> redirect chain -> status, size, elapsed
FLASH  a flash message the response carried
NOTE   something the tester observed
CHECK  PASS/FAIL against a stated expectation
FIND   [severity] title | detail
END    step count and findings tally
```

Severities: `blocker` (could not complete the task, or an authorisation hole),
`major` (wrong or misleading information, or a privacy leak), `minor`
(confusing wording, missing empty state, cosmetic), `question` (could not tell
whether it is intended), `praise`.

## The personas

| Log | Who | Goal | Writes to |
|---|---|---|---|
| `01-jordan-last-semester` | Jordan Reyes, senior, student 1, 13 courses already planned | Close the last open requirements for Spring 2027 around a cognitive-science depth study | student 1 |
| `02-noor-first-time` | Noor Haddad, freshman, student 4, no depth study, empty plan | Work out what the tool wants, cold, making beginner mistakes | student 4 |
| `03-tobias-rough-handling` | Tobias Lindqvist, senior, student 3 | Edit URLs, paste odd text, double-submit, press Back after sign-out — and judge whether refusals read legibly | student 3 |
| `04-dana-advising-prep` | Dana Whitfield, advisor 1, four advisees | Fifteen minutes to prepare four appointments; act on an advisee's record without losing track of whose it is | student 2 |
| `05-scope-and-refusals` | Marcus Bell (advisor 2) and Priya Raman (student 5) | Wander outside their lane on purpose; test that the boundary holds *and* that the refusal is survivable | student 5 |

One student per persona, deliberately: the five run concurrently against one
SQLite file, and separate records mean no agent's writes can be mistaken for
another's. Each persona restores its own record before finishing.

## Rerunning it

The harness and the second server live in the session scratchpad, not the repo
(they are testing scaffolding, not product code):

```
scratchpad/serve_test.py    second app instance on port 5001, logging to server.log
scratchpad/navharness.py    Harness + Page: a requests.Session that writes the log
```

The second instance is deliberate — it leaves the user's own server on port
5000 running and unrestarted, and it routes Werkzeug's access log and Flask's
exception logger into `server.log` where a tester can read them. Set
`NAV_BASE` to point the harness elsewhere.

Before starting, snapshot `navigator.db`. The agents write to real records and
restore them afterwards, but a snapshot is the only thing that makes that
claim checkable:

```
cp navigator.db <somewhere>/navigator.db.pretest
```

Baseline at the start of this run: `planned_course` held 13 rows, all for
student 1; depth-study labels were Cognitive Science (1), Public health and
storytelling (2), Environmental policy (3), *none* (4), Medical anthropology
(5).
