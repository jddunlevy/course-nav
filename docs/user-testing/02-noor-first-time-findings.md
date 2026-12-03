# User test 02 — Noor Haddad, first time signing in

**Tester persona.** Noor Haddad (`nhaddad`, student_id 4), Freshman, catalog year
2026-2027, advisor of record Dana Whitfield. No working depth study recorded, nothing
in the plan worksheet. Has never used Course Navigator and does not know what a
"depth study" is.

**Goal.** Work out what the tool wants, decide and record a working depth study, and
get a few courses into the plan worksheet for Spring 2027.

**Log.** `docs/user-testing/02-noor-first-time.log` (all timestamps cited below are
from that log, session of 2026-12-01, 15:31–15:40). Target `http://127.0.0.1:5001`.
49 POSTs, all of them to `/student/4/*`, `/signin` or `/signout`.

**Verdict in one line.** A first-time user *can* get from the cold page to a usable
plan unaided — the page is legible cold and the error messages are unusually good —
but only by luck, because the very first mistake a beginner makes produces no visible
error at all, and nothing on the page ever says what a depth study is.

---

## What I tried

| # | What I did | Log |
|---|---|---|
| 1 | Read `/signin`, signed in, read `/student/4` cold with nothing recorded | 15:31:52 |
| 2 | Pressed the search button with the box empty (`?q=`) | 15:32:56 |
| 3 | Searched something vague: "I like how people think" | 15:32:56 |
| 4 | Searched something concrete: "psychology" | 15:33:17 |
| 5 | Searched something that matches nothing: "zzzqqq flurblewomp" | 15:33:18 |
| 6 | Hunted the whole page for any definition of "depth study" | 15:33:18 |
| 7 | Saved a depth study guessed from the placeholder: "cognitive science" | 15:34:14 |
| 8 | Pasted a 164-character description into the same box | 15:34:14 |
| 9 | Eleven beginner add mistakes: wrong division (both ways), blank hours, `three`, `0`, `99`, blank prefix, blank number, a code not in the catalogue, `ps 101`, `py 101` | 15:35:04 |
| 10 | Read back the worksheet and every figure | 15:36:03 |
| 11 | Removed the junk I invented; removed the same row twice | 15:37:04 |
| 12 | Repeated the first mistake with an **empty** plan | 15:37:04 |
| 13 | Typed in the 600-level course the search had offered me | 15:37:34 |
| 14 | Added three courses correctly (`" py "/" 101 "`, `GY 110`, `PY 372`), hours blank | 15:37:34 |
| 15 | Made an add mistake *from a results page*, to see what I lose | 15:38:07 |
| 16 | Clicked a requirement link (`?req=CORE_COMP`) | 15:38:07 |
| 17 | Searched the tool's own suggested example phrases | 15:38:28 |
| 18 | Deleted everything and cleared the label | 15:39:58 |

Markup was inspected on every page dumped: no `<img>` at all, no duplicate `id`s, no
forms nested in forms, every input carries a `<label>` (several `visually-hidden`),
every button has an accessible name, the theme toggle sets its own `aria-label` in JS
before unhiding itself, `Remove` buttons carry `aria-label="Remove PY 101 from the
plan"`, and the day-strip is `role="img"` with `aria-label="Meets MWF"`. The only
markup gap found is the heading structure (below).

---

## Findings

| Severity | Title | Where | Evidence |
|---|---|---|---|
| major | A filtered search reports zero matches and says nothing fits this term, when 58 courses do | `GET /student/4?q=…&req=…` | 15:38:07, 15:38:28, 15:39:58 |
| major | My first add mistake produced no visible error at all, because the plan panel is shut | `POST /student/4/plan` | 15:37:04, 15:35:04 |
| major | The plan accepts courses that are not in the catalogue and counts their hours | `POST /student/4/plan` | 15:35:05, 15:36:03 |
| major | Two figures for the same quantity disagree on one screen with nothing to explain it | `GET /student/4` | 15:37:35 |
| minor | Nothing anywhere says what a depth study is | `GET /student/4` | 15:33:18 |
| minor | Pressing the search button with an empty box reloads the page and says nothing | `GET /student/4?q=` | 15:32:56 |
| minor | The results provenance line talks about TF-IDF and credentials to a freshman | every results page | 15:33:17 |
| minor | The depth-study length error reopens the box but throws away what I typed | `POST /student/4/depth-study` | 15:34:14 |
| minor | Every rejected add empties all four boxes of the add form | `POST /student/4/plan` | 15:38:07 |
| minor | Grammar: "is **a** upper-division course" | `POST /student/4/plan` | 15:35:04 |
| minor | The search placeholder re-serves my own typos back to me as examples | `GET /student/4` | 15:33:17, 15:35:27 |
| minor | A filtered results page contradicts itself two lines apart | `GET /student/4?q=…&req=…` | 15:38:07 |
| minor | Search offers a freshman graduate courses the plan will not accept | `GET /student/4?q=psychology` | 15:33:17, 15:37:34 |
| minor | Space before a comma in the requirement-filter banner | `GET /student/4?req=…` | 15:38:07 |
| minor | The page has only two headings, so there is no structure to move through | every page | 15:36:03 |
| minor | A rejected submit returns me to the top of the page, not to the box I was in | `POST /student/4/plan` | 15:38:07 |
| question | Clicking a requirement quietly searches for my depth-study label | `GET /student/4` | 15:36:03, 15:38:07 |
| question | Nothing says whether planning a course counts toward anything | `GET /student/4` | 15:37:35 |
| praise | The validation wording, where it is visible, is the best thing here | all forms | 15:34:14–15:37:34 |
| praise | It forgave my sloppy typing and filled in what I did not know | `POST /student/4/plan` | 15:37:34 |
| praise | Empty states are stated in words, and a dead-end search still gives me somewhere to go | `GET /student/4` | 15:31:52, 15:33:18 |
| praise | A rejected add keeps my search, my filter and my results | `POST /student/4/plan` | 15:38:07 |

### The four majors, in detail

**1. A filtered search says nothing in the term fits my phrase, when 58 things do.**
Two requests, 20 seconds apart:

- `GET /student/4?q=cognitive+science` → "**58 courses fit "cognitive science"**" (15:38:28)
- `GET /student/4?q=cognitive+science&req=CORE_COMP` → "**0 courses fit "cognitive science"**"
  and "**Nothing offered this term fits "cognitive science". Nothing below is a match for it.**" (15:38:07)

The count and the sentence are computed after the `req` filter but worded as if they
describe the whole term. Clicking my own First-Year Composition requirement told me, in
plain English, that the University offers nothing matching my interest. What it meant was
"no First-Year Composition course matches it".

**2. My very first add mistake produced no visible error.**
`POST /student/4/plan {division: lower, subject: GY, course_number: 110, hours: "three"}`
on an **empty** plan returned 200 with the correct message in the HTML —
"Hours must be a number, for example 3. Got "three"." — inside
`<details class="plan panel">` rendered **with no `open` attribute** (15:37:04).
`templates/results.html:351` opens that panel only `{% if planned or plan_errors %}`, and
every add rejection is flashed under category `plan:upper` / `plan:lower` (`box_errors`,
line 369), never `plan_errors`. So on a cold worksheet the page reloads, the panel snaps
shut, the summary still reads "0/18–24 lower", and there is nothing on screen to say the
submit was refused. The same mistake at 15:35:04, once one course was already planned,
rendered the panel `open` and the message was visible — so this is exactly and only the
beginner's first attempt that is silently swallowed.

**3. The plan accepts invented courses and counts their hours.**
`POST /student/4/plan {division: lower, subject: ZZ, course_number: 199, hours: 3}` was
accepted with no callout and moved the lower box from 3/18–24 to 6/18–24. `{subject: ps,
course_number: 101, hours: 3}` — I meant psychology, which at UA is `PY` — was accepted
too, 6 → 9/18–24 (15:35:05). The worksheet then read (15:36:03):

```
ROW plan_id=15 | PY 101 Intro To Psychology 3 hr * Remove
ROW plan_id=16 | ZZ 199 title not recorded 3 hr Remove
ROW plan_id=17 | PS 101 title not recorded 3 hr Remove
```

A *real* code in the wrong box is refused by name ("PY 101 is a lower-division course"),
so the tool plainly does look codes up — it just never asks whether one exists. The
"title not recorded" wording makes a fabricated course look like a catalogue gap.

**4. Two numbers for the same thing, 3 and 0, on one screen.**
With `PY 372` planned, the plan panel reads "Upper division 300–499 … **3/15 hr**" while
Hours totals, further down the same aside, reads "Depth study hours at 300/400
(approximate) … **0/15**" (15:37:35). Both are out of 15 and both are named depth-study
300/400 hours. Nothing on the page says that one counts intentions and the other counts
credit. The `Hours totals` table has no explanatory copy of any kind.

### Validation messages I provoked — exact wording

The wording is the product here, so every message I could trigger, verbatim:

| What I did | Exact message |
|---|---|
| 164-character depth study | `A working depth study is at most 120 characters. That one is 164.` |
| `PY 101` from the Upper box | `PY 101 is a lower-division course. Add it from the lower division box.` |
| `BSC 477` from the Lower box | `BSC 477 is a upper-division course. Add it from the upper division box.` |
| `PY 695` from the Upper box | `A depth study counts courses numbered 100-499. 695 is outside that range.` |
| hours `three` | `Hours must be a number, for example 3. Got “three”.` |
| hours `0` | `Hours must be between 0.5 and 12. Got 0.` |
| hours `99` | `Hours must be between 0.5 and 12. Got 99.` |
| prefix left blank | `Enter a subject prefix, for example GEO.` |
| number left blank | `Enter a three-digit course number, for example 101.` |
| `py 101` when `PY 101` was already planned | `PY 101 is already in the plan.` |
| removing the same row twice | `That course is not in the plan.` |
| phrase that matches nothing | `0 courses fit “zzzqqq flurblewomp”` / `Nothing offered this term fits “zzzqqq flurblewomp”. Nothing below is a match for it.` / `No course fits that phrase` |

Each renders as `<div class="callout gap" role="alert">`. Submits that produced **no**
message at all, where one was warranted:

- `?q=` (empty search) — nothing.
- `ZZ 199`, `PS 101` — accepted silently.
- every successful add and every successful delete — no confirmation; the only signal is
  the counter moving.
- `hours` left blank — correctly accepted at the catalogue's 3 hr, and the row carries
  `3 hr*` with `title="Hours from the Spring 2027 catalogue"`. Good, but the `*` is the
  only hint that the tool filled the number in.

### Where an error left me

| Rejection | Panel reopened? | My typing back? | Page position |
|---|---|---|---|
| depth study too long | yes — `<details class="depth-study" open>` | **no** — box repopulated with the *saved* label, not my 164 characters | top of page, which is where the box is, so fine |
| any add rejection, plan **not** empty | yes — outer panel and the right inner `Edit` box both open | **no** — all four inputs render with no `value` | top of page; the box is in the right-hand aside, below the results |
| any add rejection, plan **empty** | **no** — outer panel closed, message invisible | no | top of page |
| delete a row that is gone | yes | n/a | top of page |
| add rejected from a results page | yes | no | search phrase, checkbox state and all 30 results preserved (`302 → /student/4?q=psychology`, box still `value="psychology"`) |

No redirect carries a `#fragment`, so the browser always lands at the top.

---

## What worked

- **The cold page is legible, not a row of empty boxes.** "Working depth study: **not
  recorded**", "○ Nothing planned yet" in both plan boxes, "Not started" on all nine
  outstanding requirements, "title not recorded" on a row with no title. I did not find a
  single blank cell where a value was absent — UX-DR34 holds throughout. Every state also
  carries a glyph and a word, never colour alone.
- **The error messages name the rule, the value and the fix.** "That one is 164." and
  "Got "three"." are the difference between a beginner recovering and giving up. This is
  the strongest thing in the product and the reason finding 2 matters so much — the
  messages are good and the page hides them at the one moment they are needed.
- **It forgave my sloppy typing.** `" py "` / `" 101 "` with stray whitespace and the
  wrong case came back as `PY 101 Intro To Psychology 3 hr*` — case folded, whitespace
  trimmed, title and hours filled from the catalogue, and the duplicate check matched
  `py` against the stored `PY`.
- **A dead-end search still gives me somewhere to go.** "zzzqqq flurblewomp" produced 0
  matches, said so three different ways, then fell back to "Courses that close your
  outstanding requirements — showing 40 of 518" and was honest that the list was "Not
  ranked against "zzzqqq flurblewomp"".
- **A vague phrase worked better than I expected.** "I like how people think" returned 48
  courses led by `GY 110 People, Places, & Environment`, each row carrying a plain-English
  reason ("Counts toward Social & Behavioral Sciences; strong match to your phrase").
- **Requirement drill-down explains itself and offers a way out.** "Only courses that
  close First-Year Composition, ranked against "cognitive science"." with a "Show every
  result" escape.
- **Rejections do not cost me my search.** The phrase, the prerequisite checkbox and all
  30 results survive a refused add.
- **Markup hygiene is good.** No images, no duplicate ids, no nested forms, labels on every
  input, accessible names on every button, `role="alert"` on every callout, and the
  worksheet sections carry `aria-label="Upper division: 0 of 15 hours planned"`.

## State restored

Student 4 is back as it was found, verified at 15:39:58 and against the database
afterwards: `planned_course` has **0 rows** for `student_id = 4`, and
`student.depth_study_label` is **NULL** again (posting an empty label normalises to NULL
rather than `''`). No request in this session touched any student other than 4.
