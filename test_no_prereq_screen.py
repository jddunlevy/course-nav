"""Guard: the prerequisite screen stays removed.

The result page used to carry a "hide courses with a listed prerequisite"
checkbox, backed by rank.has_prerequisite() -- a regex over Banner's
sectionText and the catalog description. It was removed because there is no
prerequisite entity in this schema (schema.sql:12), so the screen matched 376
of 9,621 offerings and reported the other 9,245 as clean whether or not they
had one. MATH 125 and BSC 115 both carry real prerequisites and both came back
clean. A filter wrong about ~96% of its own subject matter is not a filter, and
the caveat the page printed under it did not make it one.

This file is a guard, not a feature test: the removal is easy to undo by
accident -- a stray `no_prereq` in a URL, a reintroduced regex, a template
restored from an older revision -- and the failure mode is a control that
silently lies to a student about registration. If the screen ever comes back it
needs a prerequisite TABLE, at which point this file is what to delete.

    python test_no_prereq_screen.py
"""
import os
import re

os.environ["NAVIGATOR_RANKER"] = "tfidf"
os.environ.setdefault("NAVIGATOR_SECRET_KEY", "testsuite-" + "a1b2c3d4" * 8)

import rank
import app as appmod

PASS, FAIL = [], []


def check(desc, got, want):
    ok = got == want
    (PASS if ok else FAIL).append(desc)
    print("%-4s %-62s got %r" % ("PASS" if ok else "FAIL", desc[:62], got))
    return ok


# --------------------------------------------------------------- 1. the module
print("1  rank.py carries no prerequisite screen")

for name in ("has_prerequisite", "filter_no_prereq", "PREREQ_RE",
             "PREREQ_PATTERNS"):
    check("rank.%s is gone" % name, hasattr(rank, name), False)

# The per-row flag the screen filtered on. A row still carrying it means the
# regex is back somewhere, whether or not anything filters on it yet.
idx = appmod.get_index()
rows = rank.rank(idx, [], "climate policy")
check("rank() returns rows to inspect", bool(rows), True)
check("no row carries a has_prereq flag",
      [k for r in rows[:200] for k in r if "prereq" in k.lower()], [])


# ---------------------------------------------------------------- 2. the pages
print()
print("2  neither role's page offers the control")

client = appmod.app.test_client()
client.post("/signin", data={"username": "dwhitfield", "password": "navigator"})
student = appmod.app.test_client()
student.post("/signin", data={"username": "rdelgado", "password": "navigator"})

PHRASE = "q=climate+policy"
PAGES = [("advisor", client, "/advisor/1/student/2?" + PHRASE),
         ("student", student, "/student/2?" + PHRASE)]

for who, c, path in PAGES:
    r = c.get(path)
    check("%s page renders" % who, r.status_code, 200)
    body = r.get_data(as_text=True)
    check("%s: no no_prereq control" % who, "no_prereq" in body, False)
    check("%s: no prerequisite copy" % who,
          bool(re.search(r"prerequisite", body, re.I)), False)

# A bookmark or a hand-typed URL from the old build must be inert rather than
# half-honoured: the parameter is ignored, and the page must not change shape
# or counts because it was there.
def headline(body):
    m = re.search(r"(\d+) courses? fit", body)
    return int(m.group(1)) if m else None


for who, c, path in PAGES:
    plain = c.get(path).get_data(as_text=True)
    stale = c.get(path + "&no_prereq=1")
    check("%s: a stale no_prereq URL still renders" % who, stale.status_code, 200)
    stale_body = stale.get_data(as_text=True)
    check("%s: and is ignored, not half-honoured" % who,
          headline(stale_body), headline(plain))
    check("%s: and says nothing about prerequisites" % who,
          bool(re.search(r"prerequisite", stale_body, re.I)), False)

print()
print("%d assertions, %d passed, %d failed"
      % (len(PASS) + len(FAIL), len(PASS), len(FAIL)))
raise SystemExit(1 if FAIL else 0)
