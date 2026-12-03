# User testing, 1 December 2026 — consolidated findings

> **Status: all findings below are fixed.** Implemented the same day, verified
> by the suite (now 13 files, 12 original plus `test_redirect_guard.py`, all
> green) and re-checked in the browser. What each fix changed is recorded in a
> comment at the point of change; the findings text below is left as written so
> the reasoning stays readable against the code. Two things are deliberately
> *not* done: the leftover `search_request` rows (demo data, the repo owner's
> call — see Residue) and the items under "Still not covered".

Five agents played five users against the app at commit `47e9b0c` plus the
uncommitted UI work, over roughly 350 requests. Protocol and how to rerun it:
`README.md`. Each persona's own report is beside its log.

**The headline.** No authorisation hole. Every one of the ~40 out-of-lane reads
and writes was refused, both path ids in `/advisor/<a>/student/<s>` are checked
independently, and a refused-but-real record is byte-identical to one that does
not exist. There is **one** security defect — an open redirect — and it is in
the `back=`/`next=` guard, not in the record scoping.

The serious problems are in the search path, and they share a shape: **the page
states a number or a conclusion that the thing beside it contradicts.** That is
also the failure the test suite cannot see, which is why it stayed green.

Severity was reconciled across personas: where two testers filed the same thing
at different levels, the higher is kept; where a tester's reasoning did not
survive checking, it was moved down and the reason recorded under *Corrections*.
"Verified" below means I reproduced it against the code or the database myself,
independently of the agent that filed it.

---

## Fix first

### 1. Open redirect in `back=` and `next=` · blocker · verified

The guard is a prefix test — `next_url.startswith("/") and not
next_url.startswith("//")` (`app.py:149`, and `_plan_return` at `app.py:263`).
Two strings pass it and still leave the origin. Reproduced directly against
`POST /signin` with valid credentials:

| `next=` | `Location` on the wire |
|---|---|
| `/<TAB>/example.com` | `//example.com` — **off-site** |
| `/\example.com` | `/\example.com`, which browsers resolve to `https://example.com` |
| `/<CR>/example.com` | **500** `ValueError: Header values must not contain newline characters` |
| `//example.com`, `https://example.com`, `\/example.com`, `javascript:` | correctly rejected |

The tab passes because the second character is not `/`; `redirect()` then strips
it per the URL spec and emits a protocol-relative URL. A crafted
`/signin?next=/<TAB>/evil.example` link sends the student off-site the instant
they submit their password — the worst placement for this bug, since the
password has already been typed.

The newline case fails *safe* — Werkzeug refuses the header, so nothing is
injected — but it is an unhandled 500 reachable without a session, and it is the
same root cause. One fix closes all of it: parse the value (`urlsplit`, reject
any `netloc`, any backslash, any control character) instead of testing its
prefix. `03-tobias-rough-handling.log:495`, `:508`, `:521`.

### 2. A requirement link reports that nothing in the term fits your phrase · major · verified, two personas

`?q=cognitive+science` → "58 courses fit". Click the one open requirement, and
`?q=cognitive+science&req=CORE_COMP` → "0 courses fit" and *"Nothing offered
this term fits "cognitive science"."* The 58 courses still fit; none of them
close that requirement.

`app.py` sets `matched = groups["counts"]["relevant"] > 0` *after*
`filter_requirement` and `filter_no_prereq` have run, so a filter that empties
the set is reported as the phrase having failed. The page already carries
`n_req_hidden` and can say the true thing. Found independently by the senior and
the freshman — the only finding two personas reached by different routes — and
it lands on the product's primary path: the link from "what I owe" into "what
closes it". `01-jordan-last-semester.log`, `02-noor-first-time.log` 15:38:07 /
15:38:28.

### 3. The ranker recommends courses the plan form refuses · major · verified

`PY 655` ranked **first** for its own depth study; adding it is refused with
*"655 is outside that range"*. 14 of 40 ranked rows were unplannable, at
positions 1, 3, 5 and 7.

`plan.division_of()` (`plan.py:34`) is lower for 100–299, upper for 300–499,
`None` for everything else. Nothing in `rank.py` filters by course number, and
**1,276 of the 3,324 courses offered in Spring 2027 are numbered 500+** — 38% of
the candidate pool is graduate courses an undergraduate cannot plan. Scoping the
index to 100–499 fixes it in one place.

---

## Numbers that contradict each other

### 4. "N courses removed from the counts below" does not reconcile · major · verified, two personas

`results.html:229`. Claims 7, counts fall by 5; claims 20, fall 18; claims 14,
fall 12; claims 9, fall 6. Yet some requirements reconcile exactly, so it is
right sometimes and over by a few at others with no way to tell which from the
page. `filter_no_prereq` (`rank.py:148`) runs on the flat result list before
`group_results` partitions it, so `n_prereq_hidden` counts removals across all
four partitions while the page prints counts for only some. It reconciles only
when every removal happens to land in a displayed group. The phrasing is the
specific falsehood: it is a count of removals from the whole set, not from the
counts below.

### 5. One target, two different numbers, same screen · major · two personas

"Depth-study plan — 4/15 upper" beside "Depth study hours at 300/400
(approximate) 0/15"; elsewhere 3 against 0. One figure counts planned
intentions, the other earned credit, and no wording anywhere separates them.
"Depth study hours 12/33" never moved for 7 planned hours. An advisor said
plainly they would not quote this figure to a student — which is the whole
purpose of the number.

### 6. "showing 40 of 65", with no way to see the other 25 · major

`DISPLAY_LIMIT = 40` is applied after ranking, deliberately, so counts can state
what exists rather than what is shown. But there is no pagination: the list stops
alphabetically at IBA 455, and 25 courses that close the student's only open
requirement cannot be reached at all. The one link offered drops the filter.

### 7. The number of courses closing a requirement changes with the phrase · major

65 / 64 / 62 / 58 for the same requirement under four different phrases. If the
count means "courses that close this", the phrase should not move it.

### 8. Two pages describe the same ordering two different ways · major

The same 40 rows in the same order are "in order of how much it closes" on one
page and "the order is relevance and nothing else" on the other. Observed
behaviour falsifies the first.

### 9. "Strong match" is applied to almost everything · major

219 of 248 ranked rows carry *"strong match to your phrase"*, across scores from
1.00 down to 0.29. *Political Science Methods* is row 10 for "Cognitive Science"
on the word "Science". A label that nearly every row earns tells the reader
nothing.

---

## Error paths and chrome

### 10. The first mistake a new student makes is invisible · major · verified in a browser

On an **empty** plan, a rejected add produces no visible error. The message is in
the HTML, but `results.html:351` opens the plan panel only `{% if planned or
plan_errors %}`, and every add rejection flashes to `plan:upper`/`plan:lower`,
read at line 371, which opens only the *inner* `details.plan-edit`. With nothing
planned yet the message renders inside two closed disclosures: the page reloads,
the panel shuts, the summary still reads 0, and the Add button looks broken. Once
one course is planned the same error is visible. The fix is to include the box
channels in the condition at line 351.

**Narrowed by the browser pass** (`06-browser-visual.md`): the repro originally
filed — a 100-level course in the Upper box — never reaches the server in a real
browser, because the field carries `pattern="[34][0-9]{2}"` and Chrome blocks the
submit. The live route is the **hours** field, which has no pattern, only an
`inputmode` hint: `PY 301` with hours `three` reproduces it exactly. Confirmed in
the DOM — the inner box reopened (`open: true`) and the outer panel did not
(`open: false`), with the message *"Hours must be a number, for example 3. Got
"three"."* present and unrendered.

This one is worth weighting above its severity: the validation messages are the
best-written thing in the product ("That one is 164.", "Got "three"."), and the
one moment a beginner most needs them is the one moment they cannot see them.

### 11. Every refusal is Werkzeug's stock page · major · verified

There is no `@app.errorhandler` in `app.py` and no `404.html` among the four
templates. Since refusal-by-404 is the deliberate design, this is the most
frequently reached page in the authorisation model, and it has no stylesheet, no
app chrome, no mention of Course Navigator, no link back, and no indication that
the session is still live — it is, but nothing says so. An advisor who mis-clicks
reads it as a crash or a logout. Same for the 405s.

### 12. Signing in through a link to a forbidden record dead-ends the sign-in · major · verified

A shared link to a record you may not see → 401 offering `next=/student/1` →
correct credentials → `302` → blank 404. The user **is** signed in and cannot
tell; the only text on screen tells them to check their spelling, so the obvious
next move is retyping a password that just worked. `app.py:149` validates `next`
for being same-site but never for being viewable.

### 13. An advisor can lose their advisor context without being told · major

`/student/2` opened by the advisor renders "Rosa Delgado · student" in the same
header as "Signed in as Dana Whitfield advisor", with no acting-as strip and no
link back to the advisee list; both URLs serve an identical `<title>`. Its three
edit forms carry `back="/student/2"` where the advisor-context page carries
`back="/advisor/1/student/2"` — so the same save either keeps or silently drops
the advisor context depending on which of two near-identical pages you are on.

### 14. Nothing ever says what a depth study is · minor, structurally

Five mentions on the signed-in page, zero definitions, no help link. The cold
page is otherwise genuinely legible — "not recorded", "Nothing planned yet",
"Not started", no blank cells — but the central concept of the product is never
explained to the person being asked to supply one.

---

## Corrections to the agents' own findings

Three agent conclusions did not survive checking, and are recorded here rather
than silently dropped:

- **"The plan looks codes up, so accepting `ZZ 199` is inconsistent."** The
  inference was that because a real code in the wrong box is refused by name, the
  catalogue must be consulted. It is not: `plan.division_of()` derives the
  division from the number arithmetically, and `db.catalog_course()` only ever
  fills a *blank* title or hours. Accepting an unknown code is deliberate, so a
  student can plan against a different catalog year than the one term this
  database holds. Downgraded from major. The legitimate half survives: nothing
  tells you `PS 101` was a typo for `PY 101`, and its hours silently count toward
  progress. A "not in this term's catalogue" marker would close it without
  rejecting anything.
- **A stale or satisfied `req=` code being silently ignored** was filed major by
  one persona and lower by another. It is documented design — an unknown or
  satisfied code filters nothing and the template does not claim it did — so it
  is reconciled to minor. The user-facing half is still real: a stale bookmark
  reads as a working filter, and the page could say so in a line.
- **"A foreign plan-delete returned 302, not 404."** Filed as a blocker and
  retracted by the agent itself a moment later. The delete affects nothing and
  flashes "That course is not in the plan." — reporting a refusal rather than a
  success that did not happen, which is the better design. Not a defect.

---

## What held up

- **Record scoping.** ~40 refused reads and writes, none landed. Both ids in the
  advisor/student pair checked independently — an advisor's own id paired with
  another advisor's advisee is refused exactly like a wholly foreign pair. Every
  out-of-lane POST was refused before touching the database.
- **No existence oracle.** All refusals identical to the byte (207 bytes, same
  hash) whether the record is real-but-forbidden or absent. Sign-in gives one
  byte-identical failure page for ten different failure shapes; the real-vs-fake
  username timing gap was +4ms with fully overlapping ranges over 12 interleaved
  tries. Nothing to measure.
- **No unescaped reflection** anywhere, including `<script>` and
  `"><img src=x onerror=1>` echoed back into the search box.
- **Session handling.** `Cache-Control: no-store, no-cache, must-revalidate,
  private` on signed-in pages, `Vary: Cookie`; after sign-out, a record URL and a
  search URL both return the sign-in page, not the record.
- **UX-DR22 round-trip.** Copied URLs reproduce byte-identical pages in a second
  session, including a cold deep link that survives sign-in with its query string
  intact.
- **Open counts reconcile.** Every stated open-requirement count matched the
  requirements rendered beside it, on all four advisees (1/1, 7/7, 3/3, 9/9), and
  one reconciled three ways. The *requirement* arithmetic is sound; it is the
  *hours* and *filter* arithmetic that is not.
- **UX-DR25 and UX-DR27.** No truncation of any code or title; state carried by
  glyph *and* word, with `aria-hidden` on the glyph.
- **Validation wording**, where it is visible: six distinct messages, each
  quoting the offending value, `role="alert"`, correct `<details>` reopened, and
  the 120-character boundary exact.

---

## Residue and restoration

Every persona restored its own record, and that is checkable rather than
asserted: `planned_course` rows and all five depth-study labels are identical to
the pre-test snapshot, and `git status` matches the session start plus this new
directory. No app file was modified by any agent; the two 500s in `server.log`
were both provoked deliberately and both trace to finding 1.

**One thing is not restored.** The testing left **177 `search_request` rows**,
and that table feeds the search box's placeholder — the student's three most
recent phrases. Student 5's placeholder now reads "medical anthropology, medical
anthropology of the body, spreadsheet macros". The junk phrases are recoverable
with `DELETE FROM search_request WHERE request_id > 1879` (the pre-test maximum),
but that is demo data and the call belongs to the repo owner, so it has been left
in place and flagged instead.

---

## The browser pass

Done — see `06-browser-visual.md`. In short:

**All six rendered defects from `../DESIGN-HANDOFF.md` are fixed.** `body` is a
flex column with `main: flex 1 0 auto` and the footer now ends exactly at the
document end; the two bars are differentiated; the search carries clear primary
weight; panels read solidly against the photograph; `main` measures exactly
1232px (`wide: 77rem`) and the content column 928px (`content: 58rem`), so
Minerva's widths are finally used; and the requirements panel opens on arrival.
Nothing overflows horizontally at either width.

**Contrast is clean.** 140 leaf text elements measured in dark, none
unresolvable, **zero AA failures**; zero in light. Both traps the handoff named
were avoided.

It also changed two findings. Finding 10 is narrower than first filed but still
real (see above). Findings 3, 6, 9, 11 and 13 are all more damaging on screen
than in markup — the top three results for a *Sophomore* are 600-level graduate
courses; seven consecutive rows scoring 1.00 to 0.64 all read "strong match";
and the stock white 404 lands in the middle of a dark crimson product, reading
unmistakably as a crash.

**Still not covered:** no narrow-viewport or mobile pass (Chrome refused to
resize below the maximized window, so 1440px was measured in a same-origin
iframe), no keyboard-only traversal, no screen-reader pass, no reduced-motion
check of the scroll-driven animations, and no print styles.
