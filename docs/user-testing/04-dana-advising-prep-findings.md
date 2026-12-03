# Course Navigator — agent-driven user testing

## 04 · Dana Whitfield, advisor, fifteen minutes before four appointments

**Who I was.** Dana Whitfield (`dwhitfield`, advisor_id 1), academic advisor. Advisees:
Jordan Reyes (1, Senior), Rosa Delgado (2, Sophomore), Tobias Lindqvist (3, Senior),
Noor Haddad (4, Freshman). Term: Spring 2027.

**My goal.** Four advising appointments this afternoon and a quarter of an hour to
prepare. Scan the advisee list, work out who needs attention most, open each record,
and do real work on Rosa Delgado's — set her working depth study, put a course in her
worksheet — without ever losing track of whose record is on my screen. I judged the
tool as a professional who will be held responsible for what it tells a student.

**Evidence.** Every request, flash, check and finding in this report is in
`docs/user-testing/04-dana-advising-prep.log`, cited below by timestamp.
Writes were confined to student 2. Students 1, 3, 4 and 5 were being written by
other testers while I read them, so every count I rely on was taken from a single
page load, and the cross-checks that compare two pages use only student 2.

### What I tried

| # | Step | Log |
|---|------|-----|
| 1 | Signed in cold and read the advisee list as it arrived | 15:33:20–15:33:21 |
| 2 | Searched `q=` eight ways: full name, surname, `del`, `DEL`, first name, `Raman`, `zzqqx`, empty | 15:33:53–15:33:55 |
| 3 | Copied a narrowed list URL and two student URLs into a second, separately signed-in session; then opened one cold and signed in from it | 15:34:35–15:34:50, 15:35:19 |
| 4 | Opened all four advisees in advisor context; diffed `/advisor/1/student/2` against `/student/2` link by link and form by form | 15:35:46–15:36:28, 15:46:08–15:46:18 |
| 5 | Followed the Writing (W) requirement link from Rosa's record, then added `no_prereq=1`; reconciled every count on the page, three reads each | 15:37:33–15:39:15, 15:40:00–15:40:12 |
| 6 | On student 2 only: set her depth study, added one upper and one lower course, cross-checked the figures, pushed seven bad inputs through the two forms, deleted everything and restored her label | 15:40:52–15:45:06 |
| 7 | Cross-checked each record against itself and against my list; audited markup; probed `/student/5`, `/advisor/2`, `/advisor/1/student/99` | 15:45:30–15:46:18 |

Findings are listed once each. The log contains a few duplicated `FIND` lines because
two scripts were re-run (I forgot to sign in on the first attempt at step 2, and I
re-ran step 7's cross-check after fixing a regex of my own).

### Findings

| Severity | Title | Where | Evidence |
|---|---|---|---|
| major | `/student/2` opened by me labels the page "Rosa Delgado · student" in the same bar that says "Signed in as Dana Whitfield advisor" | `GET /student/2` | 15:36:27. `<span class="who">Rosa Delgado &middot; student</span>` sits beside `Signed in as <b>Dana Whitfield</b> <span class="role">advisor</span>`. The `← Advisees · You are acting as Rosa Delgado.` strip that `/advisor/1/student/2` carries is gone, so nothing links back to my list. Both pages serve the identical `<title>Rosa Delgado — Course Navigator</title>`. |
| major | On `/student/2` the edit forms rewrite their own return path to the student's view, so an advisor who saves there is kept out of advisor context | `GET /student/2` vs `GET /advisor/1/student/2` | 15:36:27. `/student/2` carries three hidden `name="back" value="/student/2"`; `/advisor/1/student/2` carries the same three as `value="/advisor/1/student/2"`. The forms are otherwise identical (`POST /student/2/depth-study`, two `POST /student/2/plan`). The same edit, one click apart, either keeps or silently drops my advisor context, with no warning. |
| major | The prerequisite screen overstates how many courses it removed, and the error is not constant | `GET /advisor/1/student/2?q=…&no_prereq=1` | 15:39:15, re-verified 15:40:00–15:40:12 (three identical reads of each URL). `req=UNIV_W`: screen off prints "6 courses fit" and "showing 40 of **182**"; screen on prints "6 courses fit", "showing 40 of **177**", and claims "**7** courses removed from the counts below" — the counts below fell by 5. No `req`: 73 + 157 + 466 → 72 + 150 + 456, a drop of 18, claim "**20** courses removed". `q=climate`: drop 12, claim 14. But `req=CORE_HUM` (drop 2, claim 2) and `req=UNIV_USGC` (drop 1, claim 1) reconcile exactly, so the number is right sometimes and 2 too high other times and nothing on the page says which. |
| major | One page load reports the same 15-hour upper-division depth-study target as both 4/15 and 0/15 | `GET /advisor/1/student/2` | 15:41:20, after I planned NEW 436 Public Leadership (4 hr, upper). Sidebar: "Depth-study plan — **4/15** upper · 3/18–24 lower", and the panel "Upper division 300–499  4/15 hr  ◐ 11 hr still to plan". Hours totals, same load: "Depth study hours at 300/400 (approximate)  **0/15**". Nothing distinguishes planned from earned — both render as x/15 — so the advisor must guess which answers "how is she doing on upper-division depth-study hours". "Depth study hours (approximate) 12/33" likewise did not move when 7 planned hours went in. |
| minor | Noor Haddad's open requirements are the only ones that are not links, with no explanation | `GET /advisor/1` | 15:33:53. Jordan, Rosa and Tobias each render every open requirement as `<a href="/advisor/1/student/<id>?q=<depth study>&req=<code>">`; Noor's row renders the same nine names as bare text because she has no depth-study label. The advisee with the most open requirements (9) is the only one I cannot click through from, and the page says nothing about why or what to do instead. |
| minor | "You are acting as Rosa Delgado" describes impersonation, not advising | `GET /advisor/1/student/2` | 15:36:27. `<div class="acting-as">… You are acting as <b>Rosa Delgado</b>.</div>`. FR29 makes me her advisor of record with the right to edit; "acting as" reads as if I had been handed her login, which is the one thing I would not want recorded against my name. The same page already says it better underneath: "Sophomore · advisor Dana Whitfield". |
| minor | A successful save is the one outcome the record never puts into words | `POST /student/2/depth-study`, `POST /student/2/plan` | 15:46:18 (supersedes the narrower finding at 15:41:20, filed before I located the callout element). Refusals are announced in `<div class="callout gap" role="alert">`; successes are not — valid writes return 302 → 200 with no callout, no flash, and zero matches for "Saved"/"saved"/"notice"/"toast" in the markup. The only evidence a save took is that the field redisplays what I typed, which is also what a no-op looks like. |
| minor | Clearing an advisee's depth study is accepted silently, and costs her list row its requirement links | `POST /student/2/depth-study {depth_study_label: ""}` | 15:44:18 and 15:45:06. 200, callouts: NONE, label now 0 characters — the only one of seven writes I tried that changes the record with no message at all. I then loaded `/advisor/1` and Rosa's row read "Working depth study not recorded" with **0** requirement links where it had had 7. Clearing a label quietly removes a navigation route from my own list. |
| minor | A refused depth-study edit throws away what I typed | `POST /student/2/depth-study` | 15:44:18. With a 121-character value the callout correctly names the problem, but the input redisplays the previously saved label and the 121 characters are nowhere in the markup (`ZZZZ` not present). To fix a label one character too long I retype the whole thing. |
| minor | "NEW 437 is **a** upper-division course" | `POST /student/2/plan` | 15:44:18. Division mismatch in the lower box yields "NEW 437 is a upper-division course. Add it from the upper division box." The same code path produces the correct "GEO 102 is a lower-division course." |
| minor | A mistyped id drops me out of the application entirely | `GET /advisor/1/student/5` | 15:46:18. Bare server page: "404 Not Found / Not Found / The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again." No header, no "Signed in as", no link back to `/advisor/1`. Mid-appointment this looks like the tool has fallen over. |
| minor | The no-match page offers the same "Show all" link twice, and reads "advisees ." | `GET /advisor/1?q=zzqqx` | 15:34:20. "Showing advisees matching “zzqqx”. Show all" then "No advisee of yours matches “zzqqx” / This search covers your own advisees only. / Show all Dana Whitfield’s advisees ." Two links to `/advisor/1` within three lines and a detached full stop. |
| minor | Two small accessibility gaps on the pages I live in | `GET /advisor/1`, `GET /advisor/1/student/2` | 15:46:18. (1) `<button type="button" class="bubble theme-toggle" id="theme-toggle" hidden>` ships with no text and no `aria-label`; the script that unhides it also writes its word, so a JS user sees a named button, but the markup as served has a nameless control. (2) The record page's only headings are `<h1>Rosa Delgado</h1>` and `<h2>What are you interested in?</h2>` — "Depth-study plan", "Outstanding requirements" and "Hours totals" are `<summary>` elements, so the three panels holding all the content have no heading outline. Everything else was clean: no duplicate ids, no unlabelled inputs, no `<img>` without alt (there are none), no skipped heading levels, no nested forms, no "click here". |
| question | The advisee list never says whether a plan exists | `GET /advisor/1` | 15:33:53. Rosa has a label and an empty worksheet; her row is the same kind of row as Tobias's. UX-DR34 states the absent depth study in words ("not recorded"), but there is no plan column at all, so "has not started a plan" is invisible until I open the record — and that is half of what I need to triage four appointments. |
| question | Planning a course that closes an open requirement leaves the requirement untouched and unannotated | `POST /student/2/plan`, then `GET /advisor/1/student/2` | 15:41:20. This tool's own search lists NEW 436 Public Leadership as "Closes: Writing (W)". After adding it to Rosa's upper-division plan the record still showed "Outstanding requirements — 7 open" with "Writing (W) course 0/3 hr Not started" and no marker that anything planned would close it. A plan as intention rather than completion is defensible; the two lists never referencing each other means I am the only link between them. |
| praise | Rosa's open-requirement count reconciles three ways | `GET /advisor/1/student/2`, `GET /advisor/1` | 15:45:06. One load: "Outstanding requirements — 7 open"; nine `<section class="req">` of which exactly two carry `is-satisfied` (aria-labels "Legends & College Compass: Complete", "Mathematics: Complete"). `/advisor/1` names the same seven, in the same order, beside the same count of 7. |
| praise | Every advisee's stated open count equals the open requirements rendered beside it | all four records | 15:46:08–15:46:18. Student 1: 1 stated / 1 counted. Student 2: 7/7. Student 3: 3/3. Student 4: 9/9. The advisee list showed the same four numbers with the same names. Three of those records were being edited by other testers as I read them and still no load contradicted itself. |
| praise | On every record it is unmistakable whose it is and that I am the advisor | `GET /advisor/1/student/{1,2,3,4}` | 15:46:08–15:46:18. Four independent cues per page: per-student `<title>`, header "advisor view" beside "Signed in as Dana Whitfield advisor", the strip "← Advisees · You are acting as <name>.", and "<standing> · advisor Dana Whitfield" under the h1. |
| praise | A copied advisor-context URL survives being opened cold by a signed-out browser | `GET`, `POST /signin` | 15:34:35–15:35:19. Two separate sessions fetching three copied URLs produced byte-identical visible text (md5 of visible text `e95465a4f2` / `cd834cfa37` / `acb5e66c41` in both). Cold, `/advisor/1/student/2?q=Public+health+and+storytelling&req=UNIV_W` → 401 rendering the sign-in page at that same path with `<input type="hidden" name="next" value="…&req=UNIV_W">`; signing in landed on the full URL, query string intact. That is UX-DR22 kept. |
| praise | Advisee name search is case-insensitive, substring, and always says what it filtered to | `GET /advisor/1?q=…` | 15:33:53–15:33:55. "Rosa Delgado", "Delgado", "del", "DEL", "Rosa" each return exactly her row, each printing "Showing advisees matching “<q>”." with a "Show all" link. `q=` empty returns all four with no banner. |
| praise | A search for another advisor's advisee reveals nothing about her | `GET /advisor/1?q=Raman` | 15:33:54. Zero rows and "No advisee of yours matches “Raman” / This search covers your own advisees only." It does not say she exists, belongs to someone else, or is misspelled — identical treatment to `q=zzqqx`. |
| praise | Reaching past my own advisees is indistinguishable from reaching for a student who does not exist | `GET /student/5`, `/advisor/2`, `/advisor/1/student/99` | 15:46:18. All five probes → 404, byte-for-byte the same, although student 5 exists and 99 does not. I cannot use my own advisor id to confirm any other student exists. |
| praise | A requirement link lands narrowed, says so in words, and offers the way back | `GET /advisor/1/student/2?q=…&req=UNIV_W` | 15:39:12. "Only courses that close Writing (W) course, ranked against “Public health and storytelling”." with a "Show every result" link, and the browse block repeating "Every course here closes Writing (W) course, so the order is relevance and nothing else." Still at `/advisor/1/student/2`, still showing the advisor strip. |
| praise | In advisor context every requirement link and the search form keep the advisor path | `GET /advisor/1/student/2` | 15:36:27. All seven open-requirement links are `/advisor/1/student/2?…`; the search form is `method=get` with an empty action, so submitting it stays put. Nothing in advisor context links sideways into the student's own view. |
| praise | The prerequisite screen states its own unreliability where it is used | `GET …&no_prereq=1` | 15:39:12. "This is a text search, not a prerequisite check. A course shown here may still have one. Confirm in Banner before you register." sits directly under the screening notice, not in help text elsewhere. |
| praise | Every refused edit says exactly what was wrong, with the offending value quoted, and opens the box it belongs to | seven bad `POST`s to `/student/2/…` | 15:44:18. "A working depth study is at most 120 characters. That one is 121." · "GEO 102 is a lower-division course. Add it from the lower division box." · "GEO 101 is already in the plan." · "Enter a subject prefix, for example GEO." · "Hours must be a number, for example 3. Got “banana”." Each in `<div class="callout gap" role="alert">` with the right `<details>` re-opened. Exactly 120 characters saves and 121 does not: the documented boundary is the real one. |
| praise | Every write from advisor context came straight back to advisor context | `POST /student/2/depth-study`, `POST /student/2/plan`, `POST …/delete` | 15:40:52–15:45:06. All with `back=/advisor/1/student/2` → 302 → 200 at that URL, advisor strip still present, new value visible. I was never dropped into `/student/2`. |
| praise | Empty states are written out in words on the record, as UX-DR34 promises | `GET /advisor/1/student/4` | 15:46:08. Noor, with no depth study and an empty plan: "Working depth study: not recorded" and both worksheet halves "○ Nothing planned yet". Nothing left blank for me to interpret. |
| praise | The worksheet markup names things a screen reader would otherwise miss | `GET /advisor/1/student/2` | 15:41:20. `<section aria-label="Upper division: 4 of 15 hours planned">`, `<button aria-label="Remove NEW 436 from the plan">`, a `<label for>` on every add-form input, and the ○ / ◐ / ● glyphs `aria-hidden` with "Not started" / "In progress" / "Complete" beside them. |
| praise | Rosa's record came back exactly as I found it | cleanup | 15:45:06. Three plan rows deleted, label restored; final load shows label "Public health and storytelling", zero delete forms, "Depth-study plan — 0/15 upper · 0/18–24 lower", both halves "○ Nothing planned yet", "Outstanding requirements — 7 open", hours totals 12/33 · 0/15 · 12/120 · 0/36 — identical to the baseline logged at 15:40:52. |

**Count:** 4 major · 9 minor · 2 question · 15 praise.

### Whose record am I looking at?

Same student, same signed-in advisor, one click apart.

| | `/advisor/1/student/2` | `/student/2` |
|---|---|---|
| Browser tab | `Rosa Delgado — Course Navigator` | `Rosa Delgado — Course Navigator` — identical |
| Header "who" slot | `advisor view` | **`Rosa Delgado · student`** |
| Beside it | `Signed in as Dana Whitfield` · `advisor` | `Signed in as Dana Whitfield` · `advisor` — unchanged, and now contradicting the slot to its left |
| Context strip | `← Advisees · You are acting as Rosa Delgado.` | absent |
| Way back to my list | the `← Advisees` link | none anywhere on the page |
| Under the h1 | `Sophomore · advisor Dana Whitfield` | `Sophomore · advisor Dana Whitfield` — identical |
| Requirement links | `/advisor/1/student/2?q=…&req=…` | `/student/2?q=…&req=…` |
| Search form | `method=get`, empty action — stays in advisor context | `method=get`, empty action — stays in the student view |
| Hidden `back` on all three edit forms | `/advisor/1/student/2` | `/student/2` |
| Everything else | — | byte-identical visible text |

**How a user tells them apart.** On two lines of chrome, and nothing else. The whole
visible difference between the two pages is: the "who" slot flips from "advisor view"
to "Rosa Delgado · student", and the `← Advisees · You are acting as Rosa Delgado.`
strip disappears. The URL differs, but the heading, the subtitle naming me as her
advisor, the worksheet, the requirements and every number are the same, and the tab
title is the same. In advisor context the design is genuinely good — four cues, no
link that leaks sideways. The failure is the other direction: `/student/2` looks like
the student's page, says in its header that it *is* the student, and still lets me
edit — and because its forms carry `back=/student/2`, once I save there I stay there.
The page that most needed to say "you are the advisor, this is the student's own view"
is the page that says the opposite. Nothing walks me into it from advisor context, so
I only get there by typing or by a stale bookmark — but a bookmark from last semester
is exactly how an advisor would get there.

### What worked

The parts I would actually trust.

- **The numbers inside one page agree with each other.** Stated open counts matched
  rendered open requirements on all four records, and Rosa's reconciled three ways
  across her record and my list. Three of those records were being rewritten by other
  testers as I read them, and no single load ever contradicted itself. That is the
  thing I would be held responsible for, and it held.
- **Error handling is better than most production software.** Six distinct refusals,
  each naming the offending value and re-opening the right box, each in a
  `role="alert"`. The documented 120-character limit is the actual limit.
- **Names stay in the student's own words, and absences are spelled out.** "not
  recorded", "Nothing planned yet", "Working depth study" as a label rather than a
  programme of study.
- **URLs are honest.** A narrowed list, a requirement-scoped search and a prerequisite
  screen all live in the query string; two separate sessions produced byte-identical
  pages from the same URL; and a cold deep link round-trips through sign-in with its
  query string intact.
- **Privacy scoping is airtight at the edges I could reach.** `q=Raman` and `q=zzqqx`
  are treated the same; `/student/5` and `/student/99` return the same 404.
- **The prerequisite screen admits it is a text search** right where the toggle is,
  rather than in help text nobody opens.

### Was fifteen minutes enough?

Mostly, and not quite. The list told me instantly that Noor (9 open, no depth study,
nothing planned) is the appointment to prepare hardest for and that Jordan (1 open) is
nearly done — one scan, no clicks. Opening each record and following a requirement into
a ranked list of real sections took about two minutes each, and the work I did on Rosa's
record took under three. What I would not walk into a room with is the depth-study hours
figure, because the same page gives it to me twice with different values and no words to
separate planned from earned; and I would stop quoting "N courses removed" out loud,
because that number is sometimes two higher than the page's own arithmetic supports.
