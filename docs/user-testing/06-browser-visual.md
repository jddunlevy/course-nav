# Browser pass — what the HTTP testing could not see

The five persona runs were HTTP-level: they read markup and server behaviour.
This pass drove the same app in Chrome to answer the questions markup cannot —
what the redesigned pages look like, whether the handoff's layout defects are
actually gone, and whether the findings filed over HTTP survive contact with a
real browser.

Target `http://127.0.0.1:5001`, Chrome, dark and light themes. Measurements are
from `getComputedStyle` / `getBoundingClientRect` in the page, not estimated
from screenshots.

**Two findings changed as a result of this pass.** One was over-stated by the
HTTP testing and is corrected below; one became sharper. That is the argument
for doing both kinds of testing rather than either.

---

## The handoff's layout defects are fixed

`../DESIGN-HANDOFF.md` listed eight defects in priority order. Measured at
1440px and 2560px, in both themes:

| # | Defect | State |
|---|---|---|
| 1 | No page-height model; footer floats mid-viewport with photograph below it | **Fixed.** `body` is `display:flex; flex-direction:column; min-height:100vh`, `main` is `flex: 1 0 auto`. Footer bottom is 1673px and `documentElement.scrollHeight` is 1673px — the footer ends exactly where the document ends, with nothing after it. |
| 2 | Two competing full-width bars | **Fixed.** A thin UA brand strip over a distinct app masthead, differentiated in height, weight and colour rather than two slabs. |
| 3 | Panels have no hierarchy | **Fixed.** The search is a raised card with a crimson top rule and the largest type on the page; the plan and requirements read as secondary. The primary action no longer looks like a sibling of a collapsed accordion. |
| 4 | Frosted panels invisible on a dark photograph | **Fixed.** Panels are solid surfaces with legible borders; the photograph is darkened behind them. At no width did a panel edge become ambiguous. |
| 5 | Dead horizontal space; Minerva's `content`/`wide` unused | **Fixed.** `main` measures exactly **1232px** (`wide: 77rem`) and the content column exactly **928px** (`content: 58rem`). Both tokens now used as specified. |
| 6 | Collapsed-by-default everything | **Fixed.** Outstanding requirements open on arrival; the plan opens when there is a plan. Only genuinely secondary disclosure stays shut. See the correction below — this interacts with a bug. |
| 7 | Thirteen separate `button {` rules | Not assessed — a stylesheet question, not a rendered one. |
| 8 | 1240 lines across 24 appended sections | Not assessed. The file is now 61,943 bytes. |

Nothing overflows horizontally: `body.scrollWidth === documentElement.clientWidth`
at both widths, so UX-DR33 holds at the page level.

**Contrast.** A walk of every leaf text element under `main`, `header` and
`footer`, comparing computed colour against the nearest opaque ancestor
background at WCAG 2.2 AA thresholds (4.5:1 normal, 3:1 large):

| Theme | Elements evaluated | Unresolvable | **AA failures** |
|---|---|---|---|
| dark | 140 | 0 | **0** |
| light | — | 0 | **0** |

The two traps the handoff warned about — `neutral-500` at 4.20:1 for dim text
and `positive-600` at 4.30:1 for the complete mark — were both avoided. The
palette discipline held.

**Accessible names are specific**, not generic: every delete control reads
"Remove PH 451 from the plan", and the theme toggle names its destination
("Switch to the light theme"), which is correct for a button.

---

## Correction: finding 10 is narrower than reported, and still real

The HTTP testing reported that the first add mistake on an empty plan produces
no visible error. The mechanism it blamed was right; the example it used was
wrong, and a browser shows why.

**The example does not reach the server.** The agent's repro was a 100-level
course submitted from the Upper division box. In Chrome that submit never
happens: the number field carries `pattern="[34][0-9]{2}"` with
`title="Three digits, 300–499"`, and the browser blocks it with a native bubble
anchored to the field. The subject field is likewise `required` with
`pattern="[A-Za-z]{2,4}"`. Over raw HTTP there is no such gate, which is why the
agent saw a server error the browser never produces. Client-side validation here
is good work and the HTTP pass gave it no credit.

**But the bug is live by another route.** The hours field has **no `pattern`** —
only `inputmode="decimal"`, which is a keyboard hint and validates nothing. So:

> Signed in as Noor Haddad (empty plan), opened the plan panel, opened the Upper
> division box, entered `PY` / `301` / hours `three`, pressed Add.
>
> Result: the page reloaded, the plan panel **collapsed again**, the summary
> still read `0/15 upper · 0/18–24 lower`, the typed values were gone, and no
> error appeared anywhere on screen. The Add button simply appeared not to work.

Read out of the resulting DOM:

```
message        "Hours must be a number, for example 3. Got “three”."
inner  details.plan-edit   open: true    <- box-level reopen works correctly
outer  details.plan.panel  open: false   <- and is defeated one level up
```

So the box-level error handling is exactly right and is sealed inside a parent
that `results.html:351` only opens `{% if planned or plan_errors %}`. The fix is
that condition; the box channels (`plan:upper`, `plan:lower`) need to be in it.
A second, independent improvement would be giving hours a pattern so the browser
catches it the way it already catches the other two fields.

Severity holds at major: a first-time student with an empty plan, making the one
mistake client validation does not cover, gets silence.

---

## Confirmed visually, and worse than it reads

**Every row says "strong match".** On `?q=climate+policy`, the first seven
results score 1.00, 0.94, 0.91, 0.72, 0.64, 0.64, 0.64 — and all seven carry the
identical caption *"strong match to your phrase"*. Seeing the scores printed in
the same row as the undifferentiated label makes the problem obvious in a way
the HTML did not.

**Graduate courses rank first for undergraduates.** The same search, run for
**Rosa Delgado, a Sophomore**, returns PSC 664 *Public Policy Analysis* at #1,
CJ 686 at #5 and BEF 639 at #6. All three are courses the plan form will refuse
as "outside that range". The header says *"55 courses fit — showing the top 40"*,
so the 15 it will not show are the only place the plannable ones might be.

**The stock 404 is worse in context than on paper.** `/student/1` as a student
who may not see it renders Werkzeug's blank white Times page — in a product
whose entire identity is a dark crimson theme. The jump from the dark app to a
bare white serif page reads unmistakably as a crash. The session is still live
and nothing says so.

**The advisor context strip is good, and that is the problem.**
`/advisor/1/student/2` carries a clear amber bar — `← Advisees · You are acting
as Rosa Delgado` — plus "advisor view" in the header. `/student/2`, the same
record for the same signed-in advisor, has **no strip, no Advisees link**, and a
header reading "Rosa Delgado · student" beside "Signed in as Dana Whitfield
ADVISOR". Every `back` field on that page is `/student/2`. Because the
advisor-context treatment is so clearly marked, its absence does not read as
"you have left the advisor view" — it reads as an ordinary page, and a save made
there silently drops the advisor out of their context.

---

## New, from the browser only

- **The search placeholder is showing test residue.** Noor Haddad's box reads
  *"e.g. environmental policy, cognitive science, psychology"* — phrases typed by
  the persona agents, surfacing through `search_request` as her three most recent
  searches. This is the residue noted in `SUMMARY.md` made visible: it is not an
  internal artifact, it is on the screen a demo audience would see.
- **The ranker states its own limits, well.** Results carry *"Ranked on fit to
  your phrase by TF-IDF only. No reranking credential configured."* — an honest
  disclosure of a degraded mode, which is rarer than it should be.
- **Requirement links depend on the depth-study label.** On Rosa's page the open
  requirements are links into their own search; on Noor's page, who has no label,
  the same requirements render as plain text. This corroborates the HTTP finding
  that blanking the label removes the only route from "what I owe" into "what
  closes it" — and visually it is invisible, since nothing marks the difference
  between a requirement that links and one that does not.

---

## Not covered

No mobile or narrow-viewport pass (Chrome refused to resize below the maximized
window; the 1440px measurements were taken in a same-origin iframe, which gives a
true viewport for media queries but cannot emulate touch or a device pixel
ratio). No keyboard-only traversal, no screen-reader pass, no reduced-motion
check of the scroll-driven animations, and no print styles.
