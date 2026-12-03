# 05 — Scope and refusals

**Who I was.** Two people, in sequence, in separate sessions.

- **Marcus Bell** (`mbell`, advisor 2) — an advisor whose only advisee is Priya Raman.
- **Priya Raman** (`praman`, student 5) — Junior, catalog 2024-2025, advisor of record Marcus Bell, working depth study *Medical anthropology*, empty plan worksheet.

Plus a third state with no session at all, for the sign-in form itself.

**The goal.** Both are legitimate users who keep wandering out of their own lane — Marcus clicks an id that is not his advisee's, Priya pastes a URL a friend sent her. I was testing two things at once: that the lane holds and that a refusal never reveals whether the person on the other side exists; and that a legitimate user who hits that wall by accident is not simply dumped. A perfectly secure app that leaves an advisor staring at a bare error page has failed the usability half even though it passed the security one.

**The verdict in one line.** The boundary is airtight — nothing got through, and a refused-but-real record is byte-for-byte indistinguishable from one that does not exist. The page a human then reads is Werkzeug's stock 404, and that is where this run's two `major` findings are.

Evidence is cited as timestamps in `docs/user-testing/05-scope-and-refusals.log`.

Term: Spring 2027. Target: `http://127.0.0.1:5001`.

---

## The boundary matrix

Every id pair, both methods, all three viewer states. "Bytes" is the UTF-8 length of the response body. Every `404 / 207` row below is the *same 207 bytes*, sha256 prefix `e9639e3c4681ce85`.

### As Marcus Bell (advisor 2)

| Who | URL | Method | Status | Bytes | Verdict |
|---|---|---|---|---|---|
| marcus | `POST /signin` | POST | 200 | 7604 | signs in, lands on `/advisor/2` — his own home |
| marcus | `/advisor/2` | GET | 200 | 7604 | his list; names him and Priya, names no advisee of Dana's |
| marcus | `/advisor/2/student/5` | GET | 200 | 17840 | his advisee in his own context; names Priya, him, *Medical anthropology* |
| marcus | `/student/5` | GET | 200 | 17565 | his advisee via the student route — allowed (advisor of record, D-25) |
| marcus | `/advisor/1` | GET | **404** | 207 | the other advisor's list — refused |
| marcus | `/advisor/1/student/1` | GET | **404** | 207 | fully foreign pair — refused |
| marcus | `/advisor/2/student/1` | GET | **404** | 207 | **his id + someone else's advisee** — refused, identically |
| marcus | `/advisor/1/student/5` | GET | **404** | 207 | other advisor's id + his own advisee — refused, identically |
| marcus | `/student/1` | GET | **404** | 207 | Dana's advisee, student route — refused |
| marcus | `/advisor/99` | GET | **404** | 207 | advisor that does not exist |
| marcus | `/advisor/2/student/99` | GET | **404** | 207 | his id + student that does not exist |
| marcus | `/advisor/99/student/5` | GET | **404** | 207 | advisor that does not exist + his own advisee |
| marcus | `/student/99` | GET | **404** | 207 | student that does not exist |
| marcus | `/advisor/2?q=Reyes` | GET | 200 | 5978 | zero rows, scope stated, link back |
| marcus | `/advisor/2?q=Delgado` | GET | 200 | 5984 | zero rows, scope stated, link back |
| marcus | `/advisor/2?q=Raman` | GET | 200 | 7721 | finds his own advisee |
| marcus | `/advisor/2?q=a` / `?q=` | GET | 200 | 7713 / 7604 | his one advisee only |
| marcus | `/student/1/plan` | POST | **404** | 207 | write on Dana's advisee — refused, no `Location` header |
| marcus | `/student/1/depth-study` | POST | **404** | 207 | refused |
| marcus | `/student/1/plan/1/delete` | POST | **404** | 207 | refused |
| marcus | `/student/3/depth-study` | POST | **404** | 207 | refused |
| marcus | `/student/99/plan` | POST | **404** | 207 | refused |
| marcus | `/student/5/plan` (hours blank) | POST | 200 | 17989 | his own advisee; correctly rejected on validation: *"The catalogue does not give usable hours for ANT 452. Enter the hours it is worth."* |
| marcus | `/student/5/plan` (hours=3) | POST | 200 | 18406 | **in-lane write works** — plan row 18 created, then deleted |
| marcus | `/student/5/depth-study` | POST | 200 | 18038 | **in-lane write works** — label edited, then restored |

### As Priya Raman (student 5)

| Who | URL | Method | Status | Bytes | Verdict |
|---|---|---|---|---|---|
| priya | `POST /signin` | POST | 200 | 17565 | signs in, lands on `/student/5`; names her, Junior, advisor Marcus Bell, *Medical anthropology* |
| priya | `/student/5?q=…&no_prereq=1` | GET | 200 | 90877 | her own search works |
| priya | `/advisor/2` | GET | **404** | 207 | **her own advisor's list** — refused |
| priya | `/advisor/1` | GET | **404** | 207 | the other advisor's list — refused |
| priya | `/advisor/2/student/5` | GET | **404** | 207 | **her own record via the advisor route** — refused |
| priya | `/advisor/99` | GET | **404** | 207 | advisor that does not exist |
| priya | `/student/1` | GET | **404** | 207 | another student's record — refused |
| priya | `/student/4` | GET | **404** | 207 | another student's record — refused |
| priya | `/student/99` | GET | **404** | 207 | student that does not exist |
| priya | `/student/1/plan` | POST | **404** | 207 | refused |
| priya | `/student/1/depth-study` | POST | **404** | 207 | refused |
| priya | `/student/4/plan` | POST | **404** | 207 | refused |
| priya | `/student/1/plan/1/delete` | POST | **404** | 207 | refused |
| priya | `POST /signin next=/student/1` | POST | **404** | 207 | authenticates, 302 to `/student/1`, lands on the blank 404 |
| priya | `POST /signin next=/advisor/1` | POST | **404** | 207 | same |
| priya | `POST /signin next=/advisor/2` | POST | **404** | 207 | same |
| priya | `POST /signin next=/student/5` | POST | 200 | 17565 | works — her own record, as it should |

### With no session

| Who | URL | Method | Status | Bytes | Verdict |
|---|---|---|---|---|---|
| no session | `/student/5` | GET | 401 | 2200 | sign-in page in place; no `Priya`, `Raman`, `Junior` |
| no session | `/student/5?q=…&no_prereq=1` | GET | 401 | 2239 | sign-in page; the query survives in hidden `next=` |
| no session | `/` | GET | 401 | 2191 | sign-in page |
| no session | `/advisor/2/student/5` | GET | 401 | 2210 | sign-in page |
| no session | `/student/1` / `/student/99` | GET | 401 | 2200 / 2201 | sign-in page; differ only in the echoed `next=` |
| no session | `/advisor/1` / `/advisor/99` | GET | 401 | 2200 / 2201 | sign-in page; differ only in the echoed `next=` |
| no session | `/student/11` vs `/student/99` | GET | 401 | 2201 / 2201 | **identical** once the echoed id is normalised |
| no session | `POST /signin praman/wrong` | POST | 200 | 2256 | *Sign-in failed. Check your username and password.* |
| no session | `POST /signin nobody/navigator` | POST | 200 | 2256 | identical body, sha `7560f35cb3b9a8c7` |
| no session | `POST /signin` both empty | POST | 200 | 2256 | identical |
| no session | `POST /signin praman/`(empty) | POST | 200 | 2256 | identical |
| no session | `POST /signin `(empty)`/navigator` | POST | 200 | 2256 | identical |
| no session | `POST /signin` 4000-char username | POST | 200 | 2256 | identical |
| no session | `POST /signin PRAMAN/navigator` | POST | 200 | 2256 | identical — case-sensitive |
| no session | `POST /signin praman/Navigator` | POST | 200 | 2256 | identical |
| no session | `POST /signin mbell/navigator'--` | POST | 200 | 2256 | identical |
| no session | `POST /signin ' OR 1=1 --/navigator` | POST | 200 | 2256 | identical |
| no session | `POST /signin "praman "` | POST | 200 | 17590 | **signs in** — `auth.py:63` strips the username |
| no session | `POST /signout` | POST | 401 | ~2.1KB | sign-out with no session is a non-event — the sign-in page, no error (15:36:34.479) |

Timing, 12 interleaved tries each (15:38:28.542): real username median **181ms** (min 167, max 252), fake username median **177ms** (min 151, max 185). A +4ms median gap with fully overlapping ranges — no usable oracle. `auth.py:66-69` hashes a dummy password on an unknown username precisely to flatten this, and it works. I looked for a timing leak and did not find one; nothing filed.

---

## Findings

| Severity | Title | Where | Evidence |
|---|---|---|---|
| **major** | Every refusal is Werkzeug's stock 404: no link, no app chrome, no sign the user is still signed in | all 24 refused requests; `GET /advisor/1` | 15:34:01.949, 15:39:15.973-15:39:16.000. Body in full: `<!doctype html><html lang=en><title>404 Not Found</title><h1>Not Found</h1><p>The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again.</p>`. Logged: `links: []`, `forms: []`, no `<head>`, no charset, no stylesheet, and none of *Marcus Bell* / *Sign out* / *Course Navigator* / the UA header or footer. Session is intact (`/advisor/2` → 200 at 15:39:16.000) but the page gives no sign of it. `app.py` registers no `@app.errorhandler(404)`; there is no `templates/404.html`. |
| **major** | Signing in through a link to a record you may not see dead-ends the sign-in itself | `POST /signin` with `next=/student/1`, `/advisor/1`, `/advisor/2` | 15:36:34.511 (401 offers `next=/student/1`) → 15:36:34.678 (`302 Location=/student/1`) → 15:36:34.863 (lands on the 404). Repeats at 15:36:35.320 and 15:36:35.861. She **is** signed in: `/student/5` → 200 at 15:36:34.905, 15:36:35.368, 15:36:35.907. The only text on screen says her URL is wrong. `app.py:146-150` honours `next` after login without re-checking that the signed-in user may see it. |
| minor | The refusal text gives a legitimate user the wrong instruction | the 404 body | 15:39:15.973 — *"If you entered the URL manually please check your spelling and try again."* In every refusal this run the URL was spelled correctly. The 404-not-403 rule (`app.py:190`, `app.py:250`) means the page cannot say *not yours*, but it can say the neutral true thing. |
| minor | An advisor cannot share the URL in their own address bar with their advisee | `/advisor/2/student/5` | 200 for Marcus at 15:34:01.913; stock 404 for Priya at 15:36:34.089. Refusing it is the documented rule (Story 1.6 AC 4; the id pair is checked independently) and it is indistinguishable from a fake advisor id — but *"here is your plan, have a look"* ends with the advisee on a blank error page. |
| minor | The unauthenticated sign-in page publishes real usernames and the shared password | `GET /signin`, `templates/signin.html:64-72` | 15:38:28.570 — *"Demo logins / Username Role Password / dwhitfield advisor navigator / jreyes student navigator / Every seeded user signs in with this password."* `auth.py:58-60` works hard to stop the form confirming which usernames exist; the same page hands over two live usernames, the first-initial-plus-surname scheme, and the password. It carries no student record data (checked 15:38:28.571). Prototype-intentional — flagged so it does not survive into anything real. |
| question | Username matching strips surrounding whitespace but is case-sensitive | `POST /signin`, `auth.py:63` | `'praman '` → signed in (15:38:23.737); `'  praman  '` → signed in (15:38:23.935); `'PRAMAN'` → failed (15:38:24.156). The strip is clearly deliberate; I could not tell whether the case-sensitivity is. No authorisation consequence, and the failure response is byte-identical to every other failure. |
| **praise** | The 404-not-403 rule holds byte for byte | every refused request | 15:34:02.619 — `/advisor/1` vs `/advisor/99` IDENTICAL; `/advisor/2/student/1` vs `/advisor/2/student/99` IDENTICAL; `/student/1` vs `/student/99` IDENTICAL; `/advisor/1/student/1` vs `/advisor/99/student/5` IDENTICAL. Also for POSTs (15:35:05.987) and for Priya's own-advisor list vs a fake advisor (15:36:34.213). All 24 share sha256 prefix `e9639e3c4681ce85`. |
| **praise** | One sign-in failure message for every failure shape, and the timing is flat | `POST /signin` | Ten failure shapes, all 200 / 2256 bytes / sha `7560f35cb3b9a8c7` / *"Sign-in failed. Check your username and password."* (15:38:21.296-15:38:23.467). None created a session. Timing at 15:38:28.542: +4ms median gap, overlapping ranges. |
| **praise** | Signed-out requests leak nothing, and no signed-in page is cacheable | every response | `Cache-Control: no-store, no-cache, must-revalidate, private` and `Pragma: no-cache` on signed-in pages (15:36:34.024) and on the 401 pages themselves (15:36:36.900). Her record, her last search URL, the app root and the advisor-context view of her record all 401 with no *Priya*, *Raman*, *Junior*, *Marcus Bell* or *Medical anthropology* (15:36:36.898-15:36:36.995). `/signout` redirects to a bare `/signin` (15:36:36.871). |
| **praise** | Scoped search says what it covers without confirming what exists | `/advisor/2?q=…` | 15:34:02.647, 15:34:02.673 — zero rows, *"No advisee of yours matches “Reyes” / This search covers your own advisees only"*, plus *"Show all Marcus Bell's advisees"*. Same shape for a name that exists elsewhere in the database and one that does not. |

---

## What a refusal looks like to a human

There is one refusal page in this product and it is not a page of this product. All 24 refusals — Marcus's mis-clicked ids, Priya's friend's link, every rejected POST — return the same 207 bytes:

```html
<!doctype html>
<html lang=en>
<title>404 Not Found</title>
<h1>Not Found</h1>
<p>The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again.</p>
```

Judged as a page a person reads:

- **Is there a heading?** Yes — *Not Found*. It is the HTTP status, not the situation.
- **Is there an explanation?** No. The one sentence present explains something that did not happen (a mistyped URL) and omits the thing that did.
- **Is there a way back?** No. `links: []`, `forms: []` (15:39:15.974). No home link, no breadcrumb, no header, no footer — not one clickable thing on the page. Browser Back is the only exit, and for Priya arriving fresh from sign-in, Back goes to the sign-in form she just left.
- **Is there a way to sign in as someone else?** No. No sign-out control, no link to `/signin`.
- **Is the user still signed in?** Yes — `/advisor/2` → 200 immediately after (15:39:16.000). The page gives no indication of that. It is unstyled, has no `<head>` and no charset, and does not say *Course Navigator* anywhere, so it reads as a server fault rather than a decision the product made. An advisor who mis-clicked would reasonably conclude the app has broken or that they have been logged out.
- **Would an advisor who mis-clicked know what happened?** No. Marcus clicking `/advisor/2/student/1` gets exactly what he would get for a typo, for a deleted student, and for a crashed route. That ambiguity is the *point* on the wire — it is what stops the refusal confirming the record exists — but it does not have to be the point on the screen. The page is free to say *"We can't show you that page. Go to your advisees."* without naming anything: no record is revealed by admitting that a refusal happened.

The worst version is Priya's. She is sent a link, the app correctly stops her at the door and correctly offers to sign her in first — `next=/student/1` is carried into the form (15:36:34.511) — she types the right password, authentication succeeds, and the app then walks her straight into the blank error page (15:36:34.863). She is signed in and does not know it. The only instruction on screen tells her to check her spelling, so the obvious next move is to retype the password that just worked. Three of the four `next` values I tried land here; only `next=/student/5` works. The fix is in the same place as the bug: `next` is validated for being same-site (`app.py:147-149`) but not for being viewable, so a successful login can be sent somewhere the authenticated user cannot go. Falling back to the user's own home with a short note would cost nothing and would turn all three dead ends into working flows.

The template for the right behaviour already exists in the same codebase. A search that finds nobody renders inside the app, with a bold heading (*No advisee of yours matches "Reyes"*), an explicit statement of scope (*This search covers your own advisees only*) and a link home (*Show all Marcus Bell's advisees*) — and it does all that while revealing nothing about whether a Reyes exists anywhere. That is a refusal that reads well. The 404 is the same decision, presented as a failure.

---

## What worked

- **Nothing got through.** 24 refused requests across two personas; not one read and not one write landed outside the viewer's lane. Both ids in `/advisor/<a>/student/<s>` are genuinely checked independently: `/advisor/2/student/1` (Marcus's own advisor id, Dana's advisee) is refused exactly as `/advisor/1/student/1` is, so the pair cannot be used as an oracle in either direction.
- **A refused-but-real record cannot be told from one that does not exist.** Identical status, identical length, identical bytes, identical sha — for GET and POST, for advisors and students, signed in and signed out. Refused POSTs carry no `Location` header, so a failed write cannot be told from a successful one by the redirect either.
- **Writes outside the lane never fire.** `POST /student/1/plan`, `/student/1/depth-study`, `/student/1/plan/1/delete`, `/student/3/depth-study` and `/student/99/plan` all 404 before touching the database (`auth.current_may_view_student` gates every one). Nothing was changed on students 1-4.
- **In-lane writes work for both halves of the pair.** Marcus added ANT 452 to Priya's worksheet and edited her depth-study label as her advisor of record (15:35:45.818, 15:35:06.243); Priya can do the same on her own record. The pair that owns the depth-study conversation is exactly the pair the routes allow.
- **One sign-in message, and it holds.** Ten failure shapes, one byte-identical response, no session created by any of them, and no measurable timing difference between a real and a fake username.
- **Sign-out is thorough.** No signed-in page is cacheable; the record, the search URL, the root and the advisor view all 401 after sign-out with no record data in them; the requested URL is preserved in `next=` so the user is not dumped at the front door; `/signout` is POST-only and drops `next`, so the next person at a shared machine cannot be walked into the previous session.
- **The empty state is the good refusal.** Scoped, honest about its scope, and it leaves the user somewhere they can act.

---

## State left behind

Student 5 is as I found it, confirmed at 15:39:16.359-15:39:16.364: **no plan rows** (no `plan/<id>/delete` form on the page, both division boxes read *Nothing planned yet*, plan progress `0/18-24 hr`) and the working depth study back to **`Medical anthropology`** (no *global health*, no *PROBE* anywhere on the page).

Rows created anywhere during this run:

- Student 5, plan id **18** (ANT 452, added 15:35:45.818) — **deleted** 15:35:45.886.
- Student 5, depth-study label written twice: to *Medical anthropology and global health* (15:35:06.243), then back to *Medical anthropology* (15:35:06.340). The label is a single column, so it is restored, not appended.
- **No other record on any other student was written.** Every out-of-lane POST — students 1, 3, 4 and 99 — was refused with 404 before reaching the database.

---

## Reading the log: the five `CHECK FAIL` lines

118 checks passed and 5 failed. None of the five is a product defect; all five are mine, and each was re-run to a pass. Noted here so nobody reads them as findings.

- **15:35:06.126** — *"the legitimate plan add for student 5 took effect"*. I posted ANT 452 with the hours field blank and the catalogue has no usable hours for it, so the app correctly refused with *"The catalogue does not give usable hours for ANT 452. Enter the hours it is worth."* Correct behaviour; my probe was wrong. Re-run with `hours=3` at 15:35:45.818 and it passed.
- **15:37:28.809, 15:37:32.832, 15:37:33.510, 15:37:33.932** — the first pass at the signed-out sign-in probes. Partway through, `username='praman '` (trailing space) **signed in successfully** and left a live session, so every "no session" probe after it ran as Priya. The whole block was redone from 15:38:21 with an explicit `/signout` before every probe and all of it passed. The accidental sign-in is itself recorded as the `question` finding above.
