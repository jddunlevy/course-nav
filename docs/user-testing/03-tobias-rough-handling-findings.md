# Course Navigator — user testing 03: Tobias Lindqvist

**Who I was.** Tobias Lindqvist (`tlindqvist`, student_id 3), Senior, catalog year 2023,
advisor of record Dana Whitfield, working depth study "Environmental policy", plan worksheet
empty.

**My goal.** Find Spring 2027 courses for environmental policy — but the real job was to
handle the thing roughly: edit the URL, paste odd text into boxes, double-click buttons,
press Back after signing out, and reach for records that are not mine. Two questions on
every attempt: *did it hold?* and *when it refused me, could a human tell what happened?*

**Evidence.** Every request is in `docs/user-testing/03-tobias-rough-handling.log`
(721 lines, 15:32:08–15:43:32). Timestamps below cite that log.

**What I tried.** 8 search payloads (empty, whitespace, 500 chars, `???`, emoji, two XSS
payloads, SQL-ish); 13 query-string tampers (`req=` unknown / satisfied / empty / markup,
`no_prereq=` yes / 0 / 1 / doubled); 13 reads of other people's records; 12 foreign
plan-row deletes plus writes to student 1's plan and depth study; 17 `back=` / `next=`
redirect payloads at the wire level; 4 wrong-method requests; sign-out-then-Back on 4 URLs;
a double submit; and the real task, which I finished.

---

## Findings

| Severity | Title | Where | Evidence |
|---|---|---|---|
| **blocker** | `back=` / `next=` escape the same-site guard via a backslash or a tab — off-site redirect | `app.py` `_plan_return` (l.262-265), `signin` (l.149-151) | `back=/<TAB>/example.com` → `Location: //example.com` (15:38:01.639); same on sign-in `next=` (15:38:03.638). `back=/\example.com` → `Location: /\example.com` (15:38:01.404), sign-in (15:38:01.884) |
| **major** | Prerequisite screen claims a removal count no count on the page can reconcile | `templates/results.html:229`, `app.py:396` | claims 9, counts drop 6 (15:41:07.623); claims 9, drop 7 (15:41:07.912); claims 14, drop 7 (15:41:08.314) |
| minor | 404 / 405 refusals are bare Werkzeug pages — no chrome, no way back, and they blame your typing | all refusal paths; no `errorhandler` in `app.py` | 13 × 404 `branded=False`, 0 links (15:34:50.498–15:34:50.732); `GET /signout` → 405 `branded=False` (15:38:45.017) |
| minor | Signing in with `next=` at a record you may not see dumps you on the bare 404 | `app.py` `signin` | `next=/student/1` → 302 → `404 Not Found`, session live, no link home (15:37:05 block, run G step D) |
| minor | A newline in `back=` produces a bare unhandled 500 instead of a refusal | `app.py` `_plan_return` | `back='/student/3\r\nX-Injected: 1'` → 500, no header injected (15:38:45.195) |
| minor | Junk I typed once becomes a permanent "e.g." suggestion, with no way to clear it | `app.py:48` `phrase_placeholder` | placeholder became `e.g. &#39; OR 1=1 --, &#34;&gt;&lt;img src=x onerror=1&gt;, &lt;script&gt;alert(1)&lt;/script&gt;` (15:32:45.0) |
| question | `no_prereq=yes` and `no_prereq=0` silently treated as off | `app.py:367` | `no_prereq=yes` → 65 fit / 40 of 270, no callout (15:34:03.163) |
| question | Unknown or satisfied `req=` dropped silently, so URL and page disagree | `app.py:377-379` | `req=NOPE_NOT_A_CODE`, `req=CORE_COMP` → identical to baseline, no callout (15:34:01.927 ff.) |
| question | Sign-in page prints the valid usernames its own error message is designed to hide | `templates/signin.html` | "Demo logins" table present on the 401 page (15:39:37.287) |
| **praise** | Authorisation is airtight and gives away nothing about who exists | `app.py` `abort(404)` throughout | 13 identical 404s, no name leaked (15:34:50.498–.732); `POST /student/1/plan` → 404 (15:35:38.573); `POST /student/1/depth-study` → 404 (15:35:38.601) |
| **praise** | Deleting a row that is not mine deletes nothing and says exactly that | `db.delete_planned_course` | plan_id 1-10 → "That course is not in the plan." (15:36:25.183 ff.); plan unchanged |
| **praise** | Hostile text is escaped everywhere I could get it to land | `results.html`, depth-study label | `raw_script=False raw_img=False` on every payload (15:32:44.814, 15:32:44.937); label stored `&lt;b&gt;policy&lt;/b&gt;` (15:40:32.353) |
| **praise** | Refusals and empty states are written for a human, with a way out | search / depth-study / filters | "A working depth study is at most 120 characters. That one is 209." (15:40:32.117) |
| **praise** | Session edges hold, and Back lands somewhere useful | `app.py`, `signin.html` | `Cache-Control: no-store…` (15:38:45.360); 401 not record (15:38:45.553); `next` prefilled with my search (15:39:37.287); double submit → 1 row (15:38:46.133) |

### The blocker, in detail

The same-site guard is `v.startswith("/") and not v.startswith("//")`, used for `back=` in
`_plan_return` and for `next=` on sign-in. Two strings pass it and still leave the origin:

1. **Tab — unambiguous.** `back=/<TAB>/example.com` passes the guard (it starts with `/`,
   not `//`), and Werkzeug strips the tab *after* the guard has run, so the header that
   goes out on the wire is literally `Location: //example.com` — protocol-relative, off-site,
   no browser-quirk argument required.
2. **Backslash.** `back=/\example.com` → `Location: /\example.com`. Browsers read the
   backslash as a slash in the authority position, resolving it to `https://example.com`.

Both reproduce on `POST /signin` (`next=`) and on `POST /student/3/plan/<id>/delete`
(`back=`). The sign-in case is the sharp one: `/signin?next=/<TAB>/evil.example` walks the
student off-site the instant they submit their password, from a page that looks right.

Correctly rejected, for contrast: `//example.com`, `https://example.com`,
`javascript:alert(1)`, `\/example.com`, `https:/example.com`, `/%5Cexample.com`, and even
same-origin-absolute `http://127.0.0.1:5001/student/3`. The intent is clearly there; the
guard is a prefix test where it needs to be a parse.

### The major, in detail

`results.html:229` renders *"Screening out courses with a listed prerequisite — N courses
removed from the counts below."* N never matches what the page shows:

| phrase | "N courses fit" | second group | visible drop | callout claims |
|---|---|---|---|---|
| environmental policy | 65 → 64 | 270 → 265 | 6 | **9** |
| climate | 13 → 12 | 274 → 268 | 7 | **9** |
| writing | 149 → 145 | 204 → 201 | 7 | **14** |

`n_prereq_hidden` counts removals from the whole ranked set before `rank.group_results`
partitions it into four groups, but the page shows counts for only two of them — rows
removed from `weak_no_closure` are inside N and invisible in every total on screen. The
comment at `app.py:389-392` says the screens run before the cap precisely so "the stated
totals describe the set on screen"; for this number they do not. Either the phrase should
stop saying *"from the counts below"*, or N should be the drop in the counts shown.

### One blocker I filed and retracted

At 15:35:38.424 I logged a blocker because `POST /student/3/plan/1/delete` returned 302
instead of the 404 I expected. That was my wrong expectation, not a defect: the 302 goes
back to `/student/3` and the plan panel then reads "That course is not in the plan."
`db.delete_planned_course` has `student_id` in the `WHERE` clause, so nothing was deleted.
Redirect-and-explain is better than a bare error. **Retracted** — and re-tested properly at
15:36:25 (run F), where all ten foreign plan_ids refuse identically.

---

## Held up

| Attempt | Status | Verdict |
|---|---|---|
| `q=` empty | 200 | Clean landing page, no result claims |
| `q=` whitespace only | 200 | Normalised to empty, treated as no search |
| `q=` 500 characters | 200 | Echoed back intact (500 in, 500 out); only the placeholder reuse is ellipsised |
| `q=???` | 200 | "0 courses fit", "No course fits that phrase", second list relabelled "Not ranked against" |
| `q=` emoji phrase | 200 | 52 matches, emoji intact in headline and box |
| `q=<script>alert(1)</script>` | 200 | Escaped (`&lt;script&gt;`); no raw tag anywhere |
| `q="><img src=x onerror=1>` | 200 | Escaped (`&#34;&gt;&lt;img`); no raw tag anywhere |
| `q=' OR 1=1 --` | 200 | Escaped; 0 matches; no SQL symptom |
| `req=NOPE_NOT_A_CODE` | 200 | Filters nothing, claims nothing — as specified |
| `req=` empty | 200 | Filters nothing, claims nothing |
| `req=CORE_FYC` / `CORE_COMP` / `CORE_MATH` (satisfied) | 200 | Filters nothing, claims nothing — as specified |
| `req=<script>alert(1)</script>` | 200 | Filters nothing; escaped |
| `req=UNIV_W` (open, legit) | 200 | Filters to 5 fit / 183, announces itself, offers "Show every result" |
| `no_prereq=yes` | 200 | Treated as off, silently (question above) |
| `no_prereq=0` | 200 | Treated as off |
| `no_prereq=1` | 200 | Screen applied, with an honest caveat about text matching |
| `no_prereq=1&no_prereq=1` | 200 | Identical to single — no double-application |
| `GET /student/1`, `/2`, `/4`, `/5` | 404 | Refused; no name, no existence tell |
| `GET /student/999999`, `/0`, `/-1`, `/abc` | 404 | Indistinguishable from the real ones |
| `GET /advisor/1`, `/advisor/2` | 404 | Refused |
| `GET /advisor/1/student/3` (my own record!) | 404 | Refused — student role can't use advisor routes |
| `GET /advisor/1/student/1`, `/advisor/999/student/3` | 404 | Refused |
| Still signed in after 13 refusals? | 200 | Yes — own page loaded normally |
| `POST /student/3/plan/1..10/delete` | 200 | Nothing deleted; "That course is not in the plan." every time |
| `POST /student/3/plan/999999/delete`, `/0/delete` | 200 | Same message — no existence oracle |
| `POST /student/3/plan/abc/delete` | 404 | Int converter |
| `POST /student/1/plan` | 404 | **Write to another record refused** |
| `POST /student/1/depth-study` | 404 | **Write to another record refused** |
| `back=https://example.com/` | 302 → `/student/3` | Rejected |
| `back=//example.com/` | 302 → `/student/3` | Rejected |
| `back=/student/3` | 302 → `/student/3` | Honoured correctly |
| `back=javascript:alert(1)` | 302 → `/student/3` | Rejected |
| `back=` empty | 302 → `/student/3` | Falls back correctly |
| `back=https:/example.com` | 302 → `/student/3` | Rejected |
| `back=\/example.com` | 302 → `/student/3` | Rejected |
| `back=http://127.0.0.1:5001/student/3` | 302 → `/student/3` | Rejected even though same-origin |
| `back=/%5Cexample.com` | 302 → `/%5Cexample.com` | Stays on-site (browsers don't decode `%5C` into the authority) |
| **`back=/\example.com`** | 302 → `/\example.com` | **BLOCKER — off-site** |
| **`back=/<TAB>/example.com`** | 302 → `//example.com` | **BLOCKER — off-site** |
| `back=/student/3\r\nX-Injected: 1` | 500 | Fails safe (no header injected), ugly page |
| `next=https://example.com/`, `//example.com`, `javascript:` | 302 → `/student/3` | Rejected |
| `next=/student/3` | 302 → `/student/3` | Honoured correctly |
| `next=/student/1` | 302 → 404 | Honoured (correct), lands on a dead end (minor) |
| **`next=/\example.com`**, **`next=/<TAB>/example.com`** | 302 | **BLOCKER — off-site** |
| `GET /signout` | 405 | Refused; bare page |
| `GET /student/3/plan` | 405 | Refused; bare page |
| `GET /student/3/depth-study` | 405 | Refused; bare page |
| `GET /student/3/plan/1/delete` | 405 | Refused; bare page |
| Sign out → Back to `/student/3` | 401 | Sign-in form, no record, URL kept, `next` prefilled |
| Sign out → Back to my last search URL | 401 | Same — no leak |
| Sign out → Back to `/` and `?req=UNIV_W` | 401 | Same |
| `Cache-Control` on signed-in page | — | `no-store, no-cache, must-revalidate, private` + `Pragma`, `Vary: Cookie` |
| Double-submit identical plan add | 200 | **One** row, and it says "EVR 451 is already in the plan." |
| Depth study 210 chars | 200 | Refused with the count; old label preserved |
| Depth study exactly 120 chars | 200 | Accepted — boundary correct |
| Depth study `<b>policy</b>"onmouseover=1` | 200 | Stored and rendered escaped |

## What worked

The ordinary task still worked at the end of all that, which was the point of asking.

- **The search did its job.** `q=environmental policy` returned "65 courses fit", ranked,
  with PSC 664, PSC 370, EC 496, BSC 417 and HHE 445 at the top — plausible environmental
  policy reading for a senior. The page was labelled Spring 2027 throughout.
- **`no_prereq=1` behaved sensibly** (15:41:07): 64 fit, and the callout volunteered its own
  weakness rather than overselling — *"This is a text search, not a prerequisite check. A
  course shown here may still have one. Confirm in Banner before you register."* That is the
  sentence I would most want to see and the one most tools leave out.
- **The requirement links worked and were honest.** My page offered exactly my three open
  requirements, each as a search of my own depth-study words. Following
  `?q=Environmental+policy&req=UNIV_W` narrowed to courses that close Writing (W) —
  CE 405, SW 401, NCLT 370, EC 410, GY 453 — announced itself with *"Only courses that close
  Writing (W) course, ranked against 'environmental policy'"*, and offered "Show every
  result" as the way back out.
- **Adding a course worked, and filled itself in.** I added CE 405 from that filtered list
  with the title and hours blank; it came back as "CE 405 — Capstone Design Site Development:
  Environmental Engineering, 4 hr *" from the catalogue, the plan header moved to "4/15 upper"
  and the empty state became "11 hr still to plan" (15:40:32.000). It returned me to the
  exact filtered search I had posted from, not to a generic page.
- **Nothing I did left the app wedged.** After ~90 hostile requests the home page, the
  search, the filters, the plan panel and the totals all still rendered correctly.

---

## State left behind

Student 3 is back as I found it, verified at 15:43:32.487:

- plan rows: **none** (`rows=[]`, "Nothing planned yet" empty state showing)
- depth-study label: exactly **`Environmental policy`**

I created and then deleted 8 plan rows on student 3 across 10 plan-add POSTs: ids 15-19 from
the `back=` probes, id 21 from the first double-submit test, id 21 again from the second
(SQLite reused the id after the delete), and id 23 for the real CE 405 add — all removed.
**No rows were created anywhere else**: every write to student 1 was refused with a 404
before it reached the database.

One residue I could not clean: searching writes `search_request` rows, and those feed the
placeholder. Student 3's phrase box will suggest my abuse payloads (escaped, harmless) until
three ordinary searches push them out — there is no UI to clear them. That is the `minor`
filed above.
