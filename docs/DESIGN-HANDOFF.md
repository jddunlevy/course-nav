# Handoff: dashboard visual design needs a real pass

## Read this first

**Load the `frontend-design` skill before touching any CSS.** The previous
session did not, and that is the root cause of what follows: a dozen
incremental edits appended to one stylesheet with no layout pass between them.
Do not continue that pattern. Read the whole of `static/style.css` and
`templates/results.html` before editing either.

This is a Flask + Jinja + plain-CSS prototype. No build step, no framework, no
JS except seven lines for a cookie dismissal. Keep it that way.

---

## Run it

```
python app.py          # http://127.0.0.1:5000
```

Demo logins (seeded, password `navigator` for all):
`jreyes` (student) · `dwhitfield` (advisor).

**Flask caches compiled templates** — `debug=False` is deliberate (the
Werkzeug debugger cannot sit beside a credential store, Story 1.5). After any
template edit you must restart the process; a reload will serve the old HTML
and waste your time. Check for a stale `app.py` already holding port 5000 —
on Windows a second process binds the same port without complaining and you
will debug the wrong server.

Full suite, all twelve must stay green:

```
for t in test_auth test_signout test_result_page test_advisor_row \
         test_advisor_search test_req_link test_scoping test_prereq \
         test_rank test_rank_llm test_plan test_depth_study; do
  python $t.py; done
```

---

## The problem

Screenshot symptom: a signed-in page where the universal footer floats in the
middle of the viewport with half a screen of background photograph below it,
two full-width bars stacked at the top, four identical dark rounded boxes with
no hierarchy between them, and a cookie banner marooned at the bottom of the
image unconnected to anything.

Concretely, in rough priority order:

1. **No page-height model.** `body` is not a flex column and `main` does not
   grow, so on a short page the footer sits wherever content ends. The footer
   is required by UA to be at the end of the page with nothing after it; right
   now there is a photograph after it. This is the worst one and probably the
   cheapest to fix.
2. **Two competing bars.** The UA brand bar (`#9E1B32`) and the app masthead
   (`var(--crimson)` → same family, darker in dark theme) stack to ~70px of
   chrome saying almost the same thing. They need to become one visual unit or
   be differentiated deliberately — a thin brand strip and a distinct app bar,
   not two slabs.
3. **Panels have no hierarchy.** `.panel` is applied uniformly, so the identity
   block, the search, the plan and the requirements all read with equal weight.
   The search is the primary action and looks like a sibling of a collapsed
   accordion.
4. **Frosted panels do not read on a dark photograph.** `--panel` is
   `rgba(22,24,29,.82)` with `backdrop-filter: blur(14px)`. Over a dark night
   photo this is nearly invisible — the boxes separate from the ground by a
   hairline border only.
5. **Dead horizontal space.** Content is capped near 1000px in a 2000px
   viewport. Minerva defines `content: 58rem` and `wide: 77rem`; neither is
   used. Phase 3 of the branding plan (container + spacing migration) was never
   done.
6. **Collapsed-by-default everything.** Three of the four panels are closed
   `<details>`, so the signed-in landing page is mostly empty boxes. Reconsider
   which should be open on arrival.
7. **Thirteen separate `button {` rules.** Search, plan-add, depth-form,
   sign-in, cookie, and more each restate the same crimson button. There is no
   shared button component. Same for the four near-identical `<details>`
   summary treatments.
8. **`static/style.css` is 1240 lines across 24 appended numbered sections.**
   Several later sections override earlier ones. It wants consolidation, not
   another section 25.

The **sign-in screen is good** — leave it alone unless something there is
actually broken. The work is the signed-in pages.

---

## Decisions already made — do not relitigate

These were explicitly chosen by the user in this project. Changing them needs
their say-so.

| Decision | Choice |
|---|---|
| Type | **Figtree** stands in for Proxima Nova (commercial licence not held) |
| Headings | **Keep Spectral serif** — deliberate departure from Minerva's all-sans |
| UA brand chrome | **Wanted** — brand bar, universal footer, cookie notice |
| Sign-in chrome | **None** — that screen stays clean, all three blocks emptied |
| Backdrop | **Keep the photograph** on signed-in pages, UA colours on top |
| Theme | Sign-in light, dashboard dark, via `data-theme` on `<html>` |

---

## Constraints that must hold

**UA Minerva** (`web.ua.edu/design`) is the brand system. The palette in
`:root` is already correct — every token names its ramp step and carries a
measured contrast ratio. **Do not invent colours.** Two traps, both documented
in the stylesheet header and both already navigated:

- `neutral-500 #757C88` is the intuitive dim-text grey and is **4.20:1** —
  fails AA. Dim text is `neutral-600 #5F646D` (5.95:1).
- `positive-600 #308B3A` is the intuitive "complete" green and is **4.30:1** —
  same problem. The status mark uses `positive-700 #23672B` (6.89:1).

Requirements: WCAG 2.2 AA (4.5:1 normal, 3:1 large). Underline reserved for
links. Paragraph measure 50–120 characters, ideally ~70.

**Project rules encoded in the codebase** — the stylesheet and templates carry
comments explaining each; read them before overriding:

- **UX-DR27** — meaning never carried by colour alone. Every state has a glyph
  *and* a word. This also happens to be a Minerva rule.
- **UX-DR25** — course codes and titles are never truncated. They are what the
  product exists to surface.
- **UX-DR33** — wide content scrolls inside its own container, never the page
  body.
- **UX-DR34** — an absent value is stated, never left blank.
- **D-22** — the depth study is the student's own words, not a controlled
  record. The plan worksheet is styled with dashed borders against the
  requirement cards' solid ones specifically so the two are never confused.
  Nothing in ranking reads it.
- **NFR4** — webfonts are progressive enhancement. The fallback stacks must
  carry the design alone if Google Fonts never loads.
- **Motion** — all of it is scroll-driven (`animation-timeline: scroll()` /
  `view()`), never time-based. The user explicitly rejected a timed Ken Burns
  as "choppy and nauseating." Everything is wrapped in both `@supports` and
  `prefers-reduced-motion: no-preference`. Keep both wrappers.

---

## Things that will bite you

- **Two tests locate elements by HTML string.** `test_result_page.py` finds the
  browse list with `h.find('<details class="browse')` — a prefix match, because
  adding a second class to that element once produced a phantom "0 rows
  rendered" failure. If you restructure that markup, fix the locator rather
  than the markup.
- **`test_auth.py` requires the literal string `not signed in`** on the
  sign-in page. It currently lives in `.signin-foot`.
- **`test_signout.py` requires `action="/signout"` to be absent** from the
  sign-in page.
- **The UA brand chrome is a rebuild, not the official code.** The real markup
  is behind a UA Box link needing a login. The wordmark is set in type because
  the Capstone A and the real wordmark are licensed assets this prototype does
  not have. The footer says "not an official University site" out loud — that
  line stays until it stops being true.
- **Do not add the UA marks** or anything implying official status.
- **Background images**: `static/img/explore-bg1-web.jpg` (2400px, 270KB) is a
  downscale of the user's 16MB original, which is still there. Sign-in uses
  `signin-bg2.jpg`. `signin-bg.jpg`, `signin-bg1.jpg` and `explore-bg0.jpg` are
  unused.

---

## Where things are

```
static/style.css        1240 lines, 24 numbered sections — the problem
templates/base.html     brand bar, masthead, footer, cookie notice; all blocks
templates/results.html  493 lines — the student/advisee page, the main screen
templates/advisor.html  advisee list
templates/signin.html   leave alone
app.py                  routes; phrase_placeholder(); hours filter
plan.py                 depth-study rules, no DB, unit-testable
db.py                   SQLite access, including planned_course
docs/UX Design.md       the original UX spec the comments refer to
```

Last commit: `47e9b0c ui-ux phase 1`. Uncommitted at handoff:
`static/style.css`, `templates/base.html`, `templates/signin.html`.
**The user commits and pushes himself — prepare changes, never run
`git commit` or `git push`.** This repo's log has no `Co-Authored-By` trailer;
do not add one.

---

## Suggested approach

Do not start by editing. Start by loading `frontend-design`, reading
`style.css` end to end, and deciding a layout model for the signed-in page —
page height, container widths, the relationship between the two bars, and what
visual weight each panel should carry. Then consolidate: one button component,
one panel component with explicit variants, one `<details>` treatment. Then
fix the specific defects.

Verify in the browser, not just in tests — the test suite passed completely
while the page looked like the screenshot. Screenshots at 1440px and 2000px
wide, both themes, and with the plan and requirements panels open as well as
closed.
