# Course Navigator — user test 01: Jordan Reyes, last semester

**Tester persona.** Jordan Reyes (`jreyes`, student_id 1), Senior, catalog year 2024–2025,
advisor of record Dana Whitfield, working depth study "Cognitive Science", 13 courses already
in the plan worksheet.

**Goal I arrived with.** It is my last semester. Find Spring 2027 courses that close the
requirements I still have open *and* fit my cognitive-science interest, and leave with a plan
worksheet I would be happy to show Dana.

**Target.** `http://127.0.0.1:5001` (test instance; the user's own server on 5000 untouched).
**Evidence.** `docs/user-testing/01-jordan-last-semester.log` — every request, flash, check and
finding, timestamped. Log times are cited in the table below.

**Did I achieve it?** Yes, but not the way the product intends, and I had to work around the
tool twice. I established that exactly one requirement is open (US & Global Citizenship, 0/3 hr),
found a course that both closes it and fits my interest (BEF 362 *School, Culture, and Society*,
3 hr, upper division), added it plus COM 465 *Intercultural Communication* and NCLT 225 to the
worksheet, watched the hour figures move correctly, and removed one again. What I could **not**
do is the thing the screen is shaped around: search my own depth-study phrase and be shown
courses that close what I owe. Searching "Cognitive Science" and clicking my open requirement
produced the sentence *"Nothing offered this term fits 'Cognitive Science'"* one click after the
same phrase returned 58 courses. I got there by guessing adjacent vocabulary ("mind and culture",
"communication") until something surfaced.

---

## What I tried, in order

1. Arrived cold at `/`, read the sign-in page, signed in as `jreyes`.
2. Read my own page with no search — class year, advisor, depth study, plan worksheet,
   requirement list, hours totals.
3. Worked out what is still open: "Outstanding requirements — 1 open", the one open row being
   "○ US & Global Citizenship 0/3 hr Not started".
4. Searched my depth-study phrase `Cognitive Science`; read all 40 ranked rows, the provenance
   line, and the collapsed "Courses that close your outstanding requirements" list beneath it.
5. Searched phrases that are *not* my depth study: `urban planning`, `basket weaving on mars`,
   `global marketing`, `cognition`, `cognitive`, `science`, `COGNITIVE SCIENCE`, a 300-character
   string, `<script>alert(1)</script>`, an empty phrase.
6. Ticked **Hide courses with a listed prerequisite** and compared counts and rows.
7. Followed the link from my open requirement into its own search (`req=UNIV_USGC`), then tried
   `req=` with no phrase, an unrecognised code, and `req=CORE_MATH` (a requirement I have
   finished).
8. Hunted for a dual-fit course across seven related phrases inside the requirement filter.
9. Added three real courses to the worksheet — BEF 362 (upper, hours left blank), COM 465
   (upper, title left blank), NCLT 225 (lower, 4 hr) — and tried to add PY 655, the course the
   tool had ranked **first** for my own depth study.
10. Pushed the add form with ten kinds of bad input, including a duplicate and a 900-level number.
11. Checked the plan progress figures and the "Hours totals" table before and after each change.
12. Deleted NCLT 225, then deleted a plan row that does not exist.
13. Edited the depth-study label to "Cognitive Science and Language", then to 200 characters,
    then to empty, then back to exactly `Cognitive Science`.
14. Copied `/student/1?q=mind+and+culture&req=UNIV_USGC&no_prereq=1`, opened it cold in a fresh
    session, signed in from it, and compared the result list byte for byte.
15. Probed `/student/2`, `/student/3`, `/advisor`, and off-site `next=` values.
16. Signed out and tried to get my page back.
17. Removed my own additions and restored the label.

Markup was read on every page for unlabelled inputs, images without `alt`, duplicate ids,
skipped heading levels, vague link text, nested forms and unnamed buttons.

---

## Findings

| Severity | Title | Where | Evidence |
|---|---|---|---|
| major | Clicking my only open requirement tells me nothing fits, right after telling me 58 things fit | `GET /student/1?q=Cognitive+Science&req=UNIV_USGC` | Log 15:35:39, 15:36:39. The unfiltered page: *"58 courses fit "Cognitive Science" — showing the top 40"*. One click later: *"0 courses fit "Cognitive Science""* and *"Nothing offered this term fits "Cognitive Science". Nothing below is a match for it."* Both sentences are false; it means "0 of the courses that close this requirement fit your phrase". |
| major | The top of my own depth-study result list is courses the plan worksheet refuses | `GET /student/1?q=Cognitive+Science` → `POST /student/1/plan` | Log 15:38:31, 15:39:45. PY 655 *Seminar in Cognitive Psychology* ranks **1st at 1.00**; adding it returns *"A depth study counts courses numbered 100-499. 655 is outside that range."* 14 of 40 ranked rows are 500/600-level and unusable the same way — PY 655, BEP 674, BEP 541, CS 561, BEP 550, PY 625, HD 601, HD 603, CSE 565, LS 500, SLH 553, CSE 664, RCH 592, CHE 518 — at positions 1, 3, 5, 7 among others. No row warns me. |
| major | 25 of the 65 courses that close my only open requirement cannot be reached | `GET /student/1?q=Cognitive+Science&req=UNIV_USGC` | Log 15:35:39, 15:36:39. *"Courses that close US & Global Citizenship — showing 40 of 65"*. The 40 run GY 462, BSC 471, UH 350, then alphabetically to IBA 455 and stop — everything J–Z is invisible. No pagination, no "show all"; the only link is *"Show every result"*, which **drops** the requirement filter. |
| major | How many courses close a requirement depends on what I typed in the search box | `GET /student/1?q=…&req=UNIV_USGC` | Log 15:37:49. Same requirement, same term: `Cognitive Science` → *"showing 40 of 65"*; `mind and culture` → *"40 of 64"*; `language and culture` → *"40 of 62"*; `global marketing` → *"40 of 58"*. |
| major | The same list is described two contradictory ways on two pages | `GET /student/1?q=Cognitive+Science` vs `…&req=UNIV_USGC` | Log 15:36:39. Without `req`: *"**Not ranked against "Cognitive Science".** … in order of how much it closes."* With `req`: *"**Ordered by relevance to "Cognitive Science".** … so the order is relevance and nothing else."* Same 40 rows in the same order. The order *is* phrase-sensitive — head row is GY 462 for "Cognitive Science", MLC 362 for "urban planning", AAST 300 for a nonsense phrase — so the first label is the wrong one. "How much it closes" is also vacuous when every row closes the same single requirement. |
| major | An unrecognised `req` code, or one for a requirement I have finished, is dropped in silence | `GET /student/1?q=Cognitive+Science&req=CORE_MATH` | Log 15:42:34, 15:43:23. Returns the fully unfiltered page — heading back to *"58 courses fit"*, browse summary back to *"Courses that close your **outstanding requirements** — showing 40 of 65"* — with no callout at all. `req=NOT_A_REQ`, `req=` and `req='; drop table--` behave identically. The *"Only courses that close X"* callout is the only sign the filter ever applied, so a stale bookmark reads as a working filter. |
| major | Every ranked row says "strong match to your phrase", whatever the score | all ranked result rows | Log 15:43:23. 219 of 248 ranked rows across eight phrases carry exactly *"strong match to your phrase"*; the only variants append *"; lab section"* or prepend the closure. On `q=Cognitive+Science` the scores run 1.00 → 0.29 under that one label. It is also wrong: PSC 202 *Political Science Methods* is row 10 for "Cognitive Science" and called a strong match, but is **absent** from `q=cognitive` (23 courses) and row **1** for `q=science` (97 courses) — it matched the generic word "Science" alone. |
| major | Blanking my depth-study label silently removes the only route from my requirement into its own search | `POST /student/1/depth-study {depth_study_label: ""}` | Log 15:40:32. Accepted; label reads *"not recorded"*. The open requirement still prints *"Counts toward: US & Global Citizenship"*, but the badge is now plain text — the returned page contains **no** `href` with `req=` anywhere. Wording and glyph are identical whether or not it is clickable, and nothing says why. |
| minor | A requirement filter or an empty phrase can produce a page with no results region and no message | `GET /student/1?req=UNIV_USGC`, `GET /student/1?q=` | Log 15:35:39, 15:43:24. Both return 200 with no results panel, no browse list, no callout, no empty state — just the search box above my plan. A whitespace-only phrase is the same. The requirement I asked about is not even named. |
| minor | "Outstanding requirements — 1 open" heads a list of nine, eight of them complete | `GET /student/1` | Log 15:33:11. The count is right; the heading describes a different list from the one rendered beneath it (eight rows marked "● Complete"). |
| minor | Requirement hours are sometimes "earned/required" and sometimes a bare number | `GET /student/1` requirement list | Log 15:33:11. Rendered side by side: `6/6 hr`, `22/9 hr`, `12/8 hr + 2 lab`, `15/9 hr`, `0/3 hr` — and `Mathematics 8 hr`, `Legends & College Compass 1 hr`, `World Language 9 hr`. I cannot tell whether "8 hr" is what I have or what I owe; the missing figure is omitted rather than stated in words (cf. UX-DR34). |
| minor | The asterisk on catalogue-sourced plan hours is explained only by a hover tooltip | plan worksheet row after `POST /student/1/plan` with blank hours | Log 15:38:31. Row renders `BEF 362 School, Culture, and Society 3 hr *`; the only explanation is `<abbr title="Hours from the Spring 2027 catalogue">`. Invisible on touch, and no legend anywhere in the panel. Rows where I typed the hours have no asterisk, so the difference is visible but unexplained. |
| minor | "Counts toward: US & Global Citizenship" is printed inside the US & Global Citizenship block | `GET /student/1` open requirement | Log 15:33:11. `req-name` is "US & Global Citizenship"; directly beneath it, "Counts toward: US & Global Citizenship". As the label on a link into that requirement's own search it reads backwards. |
| minor | A mistyped student id drops me out of the app onto a bare server error page | `GET /student/2`, `GET /nope` | Log 15:41:22, 15:41:57. Stock Werkzeug body: *"404 Not Found … If you entered the URL manually please check your spelling and try again."* No header, no footer, the string "Course Navigator" nowhere in the HTML, no link back to my own page. (404 rather than 403 is the right privacy choice; the unbranded dead end is not.) |
| minor | Near-synonyms fall off a cliff | `GET /student/1?q=…` | Log 15:42:35. `Cognitive Science` → 58; `cognitive` → 23; `cognitive psychology` → 30; `cognition` → **3**. Casing is handled (`COGNITIVE SCIENCE` → 58); word form is not. A student who calls their own interest "cognition" is told almost nothing fits. |
| minor | The prerequisite filter changes the counts but not the rows I can see | `GET /student/1?q=Cognitive+Science&no_prereq=1` | Log 15:36:38. Header goes 58 → 57, browse total 65 → 64, and the 40 rendered rows are identical, still starting PY 655, PY 470, BEP 674. The callout does explain ("3 courses removed from the counts below"), but ticking the box appears to do nothing to the list, and PY 470 *Intro Cognitive Psychlgy* survives it. |
| minor | A course already in my worksheet is offered back as a fresh suggestion | `GET /student/1?q=language+and+culture&req=UNIV_USGC` | Log 15:37:49. MLC 362 *Applied Linguistics* ranks first — and is row 2 of my upper-division worksheet on the same page, unmarked. D-22 forbids ranking from reading the plan, so this may be the intended price of that rule; the row could still say so. |
| question | "Depth study hours 159/33" is the same 159 as "Total eligible hours 159/120" | `GET /student/1`, "Hours totals" | Log 15:33:11. The table reads `Depth study hours (approximate) 159/33`, `Depth study hours at 300/400 (approximate) 55/15`, `Total eligible hours 159/120`, `Hours at 300 level or above 55/36`. Every eligible hour and every 300+ hour appears to be counted as a depth-study hour, which would make the first two rows say nothing about the depth study. "(approximate)" may be covering exactly this — I cannot tell. |

### Things I suspected and could not pin on the product

Recorded so nobody re-chases them: the `no_prereq` checkbox has no `for=` attribute but **is**
a wrapping label, so it is correctly labelled; the `theme-toggle` button looks nameless but is
`hidden` and is filled in by script before it is shown; the apparent duplicate "Closes:" badge on
IBA 455 was my own extraction crossing into the sidebar; and the `next` field looked like it
round-tripped `&amp;` into the query string, but that is HTML escaping a browser undoes —
submitting what a browser submits lands on the exact path.

---

## What worked

- **The plan worksheet's rejection messages are the best thing on the site** (log 15:39:45).
  Every one names the rule, quotes what I typed and says what to do: *"A depth study counts
  courses numbered 100-499. 655 is outside that range."* · *"PY 101 is a lower-division course.
  Add it from the lower division box."* · *"A course number is exactly three digits, for example
  101. Got "36"."* · *"Hours must be between 0.5 and 12. Got -3."* · *"The catalogue does not give
  usable hours for QQ 399. Enter the hours it is worth."* · *"BEF 362 is already in the plan."* ·
  *"That course is not in the plan."* · *"A working depth study is at most 120 characters. That
  one is 200."* Each is `role="alert"` and reopens the box it belongs to. Ten bad submissions,
  zero junk rows written.
- **A copied search URL really is the search** (UX-DR22, log 15:41:56). Pasting
  `/student/1?q=mind+and+culture&req=UNIV_USGC&no_prereq=1` cold returns 401 with the sign-in
  form *at that URL* and `next=` pre-filled; signing in lands on that exact path with the phrase
  in the box, the checkbox ticked, `req` carried as a hidden field so refining keeps the filter,
  and a result list identical to the first session's. `next=https://example.com/evil` and
  `next=//example.com/evil` both land on `/student/1` instead.
- **Glyph *and* word on every state, with the glyph hidden from assistive tech** (UX-DR27,
  log 15:38:31): `aria-label="US & Global Citizenship: Not started"` with `aria-hidden` on the ○;
  over-plan states spelled out as *"△ Complete, 6 hr over the 15 that can count"* with
  `aria-label="Upper division: 21 of 15 hours planned"`. Meeting days are
  `role="img" aria-label="Meets TR"` rather than seven bare letters.
- **Nothing truncated, absences in words** (UX-DR25 / UX-DR34, log 15:42:36). No `text-overflow`,
  no ellipsis, no `&hellip;` in the markup; the 67-character title *"Clinical Correlations and
  Study Strategies in Biomedical Science II"* renders whole. Absent values are words: *"time
  TBA"*, *"title not recorded"*, *"not recorded"*, *"FULL"*.
- **Honesty about the ranking** (log 15:36:38): *"Ranked on fit to your phrase by TF-IDF only. No
  reranking credential configured."* And the prerequisite screen volunteers *"This is a text
  search, not a prerequisite check. A course shown here may still have one. Confirm in Banner
  before you register."*
- **Plan arithmetic correct in both directions, and the plan stays out of the record** (D-22,
  log 15:40:31). BEF 362 with blank hours took upper 15/15 → 18/15 and flipped ● to △; NCLT 225
  (4 hr) took lower 24/18–24 → 28/18–24; removing it restored both exactly. Throughout, the
  "Hours totals" table stayed at 159/33, 55/15, 159/120, 55/36 — the worksheet never pretends to
  be a transcript.
- **Security basics hold** (log 15:41:22, 15:41:57, 15:42:36). `Cache-Control: no-store, no-cache,
  must-revalidate, private` on every signed-in page and on the 401. `/student/2`, `/student/3`
  and `/advisor` all 404 for a student rather than 403, so they do not confirm who exists.
  `q=<script>alert(1)</script>` comes back escaped. Sign-out is a POST, lands on
  `/signin?signed_out=1`, and afterwards `/student/1` returns 401 with my name nowhere in the
  body and no `WWW-Authenticate` header to trigger a browser auth dialog.
- **Clean markup.** No duplicate HTML ids, no skipped heading levels (h1, h2, h2), 20 balanced
  forms with none nested, no `<img>` without `alt`, no "click here" link text, every visible
  input labelled, every Remove button carrying `aria-label="Remove PH 451 from the plan"`.
  Singular and plural are both right: *"1 course fit"* vs *"58 courses fit"*.

---

## State I left behind

Verified at log 15:43:56 and re-read after sign-out:

- Plan worksheet: the original 13 rows only — `plan_id` 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 14.
  My three additions (18 BEF 362, 19 COM 465, 20 NCLT 225) are deleted; no pre-existing row was
  touched.
- Depth-study label: exactly `Cognitive Science`.
- Figures back to *"Depth-study plan — 15/15 upper · 24/18–24 lower"* and *"Outstanding
  requirements — 1 open"*.
- No application file was modified. Everything in this test ran against the already-running
  instance on port 5001; nothing was started, restarted or stopped.
