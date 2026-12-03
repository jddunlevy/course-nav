"""Tests for the open-requirement link and the ?req= filter it carries.

Each outstanding requirement on the advisor roster and on the result page links
to the sections offered this term that CLOSE it, ranked against the student's
own depth-study words. A student with NO label gets the same link without the
`q`, and the page then lists every course that closes the requirement, in
subject order, saying on screen that nothing is ranked. Those links used to be
plain text, on the reasoning that an unranked list would be indistinguishable
from a ranked one -- which left Noor Haddad, seeded with no label, holding a
column of five requirement names and nothing to click.

Three things can go wrong quietly, so each is checked against the DATABASE
rather than against a fixture written out here:

  1. the filter keeps a course that closes something else, which would make the
     page's own heading false;
  2. the counts keep describing the unfiltered set, which is the D-21 failure
     mode -- stated totals that belong to a different list than the one shown;
  3. the narrowed list stays in closure order, which is the one ordering that
     says nothing once every row closes the same requirement.

Needs the seeded database (python seed.py). No API key, no pytest.

    python test_req_link.py
"""

import html as htmlmod
import os
import re

os.environ.setdefault("NAVIGATOR_RANKER", "tfidf")
os.environ.setdefault("NAVIGATOR_SECRET_KEY",
                      "testsuite-" + "a1b2c3d4" * 8)

import app as appmod
import db
import rank

ADVISOR_ID = 1


def check(name, got, want):
    ok = got == want
    print("{:4s} {:62s} got {!r}".format("PASS" if ok else "FAIL", name, got))
    return ok


def row_of(html, student_name):
    """One advisee's whole <tr>, as rendered."""
    m = re.search(r"<tr>\s*<td>\s*<strong>" + re.escape(student_name)
                  + r"</strong>.*?</tr>", html, re.S)
    return m.group(0) if m else ""


def links_in(fragment):
    """(href, text) for every anchor in a fragment, HTML-unescaped."""
    return [(htmlmod.unescape(h), htmlmod.unescape(t).strip())
            for h, t in re.findall(r'<a href="([^"]+)"[^>]*>(.*?)</a>',
                                   fragment, re.S)]


def cards_of(html):
    """Every rendered result card's inner HTML, unescaped."""
    return [htmlmod.unescape(c) for c in
            re.findall(r'<li class="[^"]*">(.*?)</li>', html, re.S)]


def headline(html):
    m = re.search(r"(\d+) courses? fit", html)
    return int(m.group(1)) if m else None


def main():
    passed = True
    conn = db.connect()
    client = appmod.app.test_client()
    client.post("/signin",
                data={"username": "dwhitfield", "password": "navigator"})

    advisees = db.advisees(conn, ADVISOR_ID)
    labelled = [s for s in advisees if s["depth_study_label"]]
    unlabelled = [s for s in advisees if not s["depth_study_label"]]
    passed &= check("fixture: an advisee with a label", bool(labelled), True)
    passed &= check("fixture: an advisee without one", bool(unlabelled), True)

    roster = client.get("/advisor/{}".format(ADVISOR_ID)).get_data(as_text=True)

    # 1 -- every open requirement on the roster is a link, and it carries BOTH
    # the student's own words and the requirement it was clicked from.
    for s in labelled:
        open_reqs = [r for r in db.outstanding_buckets(conn, s["student_id"])
                     if not r["satisfied"]]
        got = [(h, t) for h, t in links_in(row_of(roster, s["name"]))
               if "req=" in h]
        passed &= check("{}: every open requirement links".format(s["name"]),
                        len(got), len(open_reqs))
        passed &= check("{}: link text is the requirement name".format(s["name"]),
                        [t for _, t in got],
                        [r["name"] for r in open_reqs])
        want_q = "q=" + s["depth_study_label"].replace(" ", "+")
        passed &= check("{}: every link carries their own words".format(s["name"]),
                        all(want_q in h for h, _ in got), True)
        passed &= check("{}: every link carries the requirement code".format(s["name"]),
                        sorted(re.search(r"req=([^&]+)", h).group(1) for h, _ in got),
                        sorted(r["code"] for r in open_reqs))

    # 2 -- no label: the links are still there, carrying the requirement code
    # and nothing to rank by. The page they lead to has to say so itself,
    # which is checked at 2b below.
    for s in unlabelled:
        row = row_of(roster, s["name"])
        open_reqs = [r for r in db.outstanding_buckets(conn, s["student_id"])
                     if not r["satisfied"]]
        got = [(h, t) for h, t in links_in(row) if "req=" in h]
        passed &= check("{}: no label, still every link".format(s["name"]),
                        len(got), len(open_reqs))
        passed &= check("{}: link text is the requirement name".format(s["name"]),
                        [t for _, t in got], [r["name"] for r in open_reqs])
        passed &= check("{}: no label means no q= to rank by".format(s["name"]),
                        [h for h, _ in got if re.search(r"[?&]q=", h)], [])
        passed &= check("{}: every link carries the requirement code".format(s["name"]),
                        sorted(re.search(r"req=([^&]+)", h).group(1) for h, _ in got),
                        sorted(r["code"] for r in open_reqs))

    # 2b -- and following one answers with the courses that close it. This is
    # the whole point of the change: an unranked list is a worse answer than a
    # ranked one and a far better answer than a dead name.
    if unlabelled:
        s_un = unlabelled[0]
        un_reqs = [r for r in db.outstanding_buckets(conn, s_un["student_id"])
                   if not r["satisfied"]]
        target_un = un_reqs[0]
        bare = client.get("/advisor/{}/student/{}?req={}".format(
            ADVISOR_ID, s_un["student_id"], target_un["code"]))
        passed &= check("no-label req link renders", bare.status_code, 200)
        bare_html = bare.get_data(as_text=True)
        # Every row listed closes the requirement that was clicked. Checked
        # through rank() rather than by scraping, so the assertion is about
        # the set and not about the markup.
        idx = appmod.get_index()
        rows = rank.rank(idx, db.outstanding_buckets(conn, s_un["student_id"]), "")
        kept, _ = rank.filter_requirement(rows, target_un["code"])
        passed &= check("the unranked set is non-empty", bool(kept), True)
        passed &= check("every course in it closes the requirement",
                        all(any(b["requirement_code"] == target_un["code"]
                                for b in r["buckets_closed"]) for r in kept), True)
        passed &= check("the page lists the courses, not an empty state",
                        len(cards_of(bare_html)) > 0, True)
        # It must not claim a ranking it did not perform, and it must not
        # print a headline count about a phrase nobody typed.
        passed &= check("the page says nothing is ranked",
                        "Nothing here is ranked" in bare_html, True)
        passed &= check("no phrase headline on a page with no phrase",
                        headline(bare_html), None)
        passed &= check("no relevance score is shown",
                        'class="r-score"' in bare_html, False)
        # A search with no phrase is not a search and is not recorded.
        before = conn.execute(
            "SELECT COUNT(*) AS n FROM search_request WHERE student_id = ?",
            (s_un["student_id"],)).fetchone()["n"]
        client.get("/advisor/{}/student/{}?req={}".format(
            ADVISOR_ID, s_un["student_id"], target_un["code"]))
        after = conn.execute(
            "SELECT COUNT(*) AS n FROM search_request WHERE student_id = ?",
            (s_un["student_id"],)).fetchone()["n"]
        passed &= check("a bare ?req= is not recorded as a search",
                        after, before)

    # 3 -- the same link on the result page, for both roles, and never on a
    # requirement that is already satisfied.
    student = labelled[0]
    sid = student["student_id"]
    reqs = db.outstanding_buckets(conn, sid)
    satisfied = [r for r in reqs if r["satisfied"]]
    for role, path in [("advisor", "/advisor/{}/student/{}".format(ADVISOR_ID, sid)),
                       ("student", "/student/{}".format(sid))]:
        page = client.get(path).get_data(as_text=True)
        names = re.findall(r'<span class="req-name">(.*?)</span>', page, re.S)
        linked = [htmlmod.unescape(n) for n in names if "<a href=" in n]
        passed &= check("{} view: one link per open requirement".format(role),
                        len(linked), len([r for r in reqs if not r["satisfied"]]))
        passed &= check("{} view: links point at this student".format(role),
                        all("student/{}".format(sid) in n for n in linked), True)
        passed &= check("{} view: satisfied requirements are not links".format(role),
                        [r["name"] for r in satisfied
                         if any(r["name"] in n for n in linked)], [])

    # 4 -- following a link. Checked on the requirement with the most open
    # buckets, which is the one most likely to drag in a course that closes
    # something else.
    target = max((r for r in reqs if not r["satisfied"]),
                 key=lambda r: len(r["buckets"]))
    url = "/advisor/{}/student/{}?q={}&req={}".format(
        ADVISOR_ID, sid, student["depth_study_label"].replace(" ", "+"),
        target["code"])
    r = client.get(url)
    passed &= check("the link resolves", r.status_code, 200)
    page = r.get_data(as_text=True)
    text = htmlmod.unescape(page)
    passed &= check("the page names the requirement it is showing",
                    target["name"] in text, True)

    bucket_names = {b["name"] for b in target["buckets"]}
    cards = cards_of(page)
    passed &= check("the filtered page is not empty", bool(cards), True)
    off_target = [c for c in cards
                  if not any(b in c for b in bucket_names)]
    passed &= check("every rendered course closes that requirement",
                    off_target, [])

    # The counts have to describe the filtered set, so they are recomputed the
    # way the view does and compared against what the page says.
    idx = appmod.get_index()
    results = rank.rank(idx, reqs, student["depth_study_label"])
    kept, hidden = rank.filter_requirement(results, target["code"])
    groups = rank.group_results(kept, order_by_relevance=True)
    passed &= check("the headline count is the filtered count",
                    headline(page), groups["counts"]["relevant"])
    passed &= check("the page offers the way out of the narrowing",
                    "Show every result" in text, True)
    passed &= check("the narrowing actually removed something",
                    hidden > 0, True)

    # 5 -- ordering. Inside one requirement, relevance is the only key left.
    rel = [x["relevance_score"] for x in groups["requirement_only"]]
    passed &= check("group 3 is ordered on relevance alone",
                    rel, sorted(rel, reverse=True))
    passed &= check("the page says so rather than claiming it is unranked",
                    ("Ordered by relevance" in text,
                     "Not ranked against" in text), (True, False))
    shown = [float(x) for x in re.findall(r'title="relevance ([0-9.]+)', page)]
    passed &= check("the displayed relevance scores descend",
                    shown, sorted(shown, reverse=True))

    # 6 -- an unknown or satisfied code filters nothing AND claims nothing.
    plain = client.get("/advisor/{}/student/{}?q=public+health".format(
        ADVISOR_ID, sid)).get_data(as_text=True)
    for label, code in ([("unknown code", "NOT_A_CODE")]
                        + ([("satisfied code", satisfied[0]["code"])] if satisfied else [])):
        bogus = client.get("/advisor/{}/student/{}?q=public+health&req={}".format(
            ADVISOR_ID, sid, code)).get_data(as_text=True)
        passed &= check("{}: the result set is untouched".format(label),
                        headline(bogus), headline(plain))
        passed &= check("{}: the page claims no narrowing".format(label),
                        "Only courses that close" in bogus, False)

    # 7 -- filter_requirement on its own.
    passed &= check("filter_requirement partitions the set",
                    len(kept) + hidden, len(results))
    passed &= check("every kept row closes the requirement",
                    all(any(b["requirement_code"] == target["code"]
                            for b in x["buckets_closed"]) for x in kept), True)
    passed &= check("no dropped row closed it",
                    [x for x in results if x not in kept
                     and any(b["requirement_code"] == target["code"]
                             for b in x["buckets_closed"])], [])
    passed &= check("an unknown code keeps nothing",
                    rank.filter_requirement(results, "NOT_A_CODE"),
                    ([], len(results)))
    passed &= check("empty in, empty out", rank.filter_requirement([], "X"), ([], 0))

    # 8 -- the silent-Undefined guard, on the new URLs.
    import jinja2
    appmod.app.config["PROPAGATE_EXCEPTIONS"] = True
    appmod.app.jinja_env.undefined = jinja2.StrictUndefined
    appmod.app.jinja_env.cache = {}
    strict = []
    paths = ["/advisor/{}".format(ADVISOR_ID), url,
             # The phrase-less requirement page: its own render path, and the
             # one most likely to reach for a field the phrase set up.
             "/advisor/{}/student/{}?req={}".format(
                 ADVISOR_ID, sid, target["code"]),
             "/student/{}?q={}&req={}".format(
                 sid, student["depth_study_label"].replace(" ", "+"),
                 target["code"])]
    # meta.fallback_from is the project's one deliberate optional: on the
    # TF-IDF path meta has no such key and the template leans on Undefined
    # being falsy. test_result_page's X2 allows for it by name; so does this.
    BENIGN = "has no attribute 'fallback_from'"
    for p in paths:
        try:
            got = client.get(p)
            if got.status_code != 200:
                strict.append("{} -> {}".format(p, got.status_code))
        except jinja2.UndefinedError as e:
            if BENIGN not in str(e):
                strict.append("{} -> {}".format(p, e))
    passed &= check("no undefined field on any filtered page", strict, [])
    # Put the environment back. StrictUndefined is a probe for the block
    # above, not a setting for the rest of the file -- left on, it turns the
    # benign meta.fallback_from into an exception for every later check.
    appmod.app.jinja_env.undefined = jinja2.Undefined
    appmod.app.jinja_env.cache = {}

    conn.close()
    # ---------------------------------------------------------------
    # 4. the narrowing must not be reported as the PHRASE having failed
    #
    # FR15's callout ("Nothing offered this term fits X") fired whenever the
    # ranked set came back empty, and `matched` was measured AFTER ?req= had
    # filtered it. So following a requirement link could answer "Nothing
    # offered this term fits 'Cognitive Science'" one click after the very
    # same phrase returned 58 courses. The 58 still fit; none of them closed
    # that one requirement, which is a different sentence.
    print()
    print("4  a requirement filter that empties the set is not blamed on the phrase")
    c = appmod.app.test_client()
    c.post("/signin", data={"username": "dwhitfield", "password": "navigator"})

    conn = db.connect()
    student_id = 1
    phrase = (db.get_student(conn, student_id)["depth_study_label"] or "").strip()
    outstanding = [r for r in db.outstanding_buckets(conn, student_id)
                   if not r["satisfied"]]
    conn.close()

    unfiltered = c.get("/student/%d?q=%s" % (student_id, phrase)).get_data(as_text=True)
    phrase_fits = "Nothing offered this term fits" not in unfiltered
    passed &= check("the bare phrase matches something", phrase_fits, True)

    # Find a requirement whose narrowed list is empty -- the exact condition
    # that used to produce the false claim. If none is empty for this student
    # the case cannot arise and there is nothing to assert.
    emptied = None
    for r in outstanding:
        page = c.get("/student/%d?q=%s&req=%s" % (student_id, phrase, r["code"]))
        body = page.get_data(as_text=True)
        if "No course fits that phrase" in body:
            emptied = (r, body)
            break

    if emptied is None:
        passed &= check("no requirement empties the set for this student "
                        "(nothing to assert)", True, True)
    else:
        req, body = emptied
        passed &= check("does NOT claim the phrase fits nothing in the term",
                        "Nothing offered this term fits" in body, False)
        passed &= check("says the phrase matched but this requirement did not",
                        "Your phrase matches courses this term" in body, True)
        # Unescaped: requirement names carry "&" ("History & Social/Behavioral
        # Sciences"), which reaches the page as &amp;.
        passed &= check("names the requirement that came up empty",
                        req["name"] in htmlmod.unescape(body), True)
        passed &= check("offers the way out -- the same phrase, unfiltered",
                        "across every requirement" in body, True)

    # A ?req= code that names nothing open is ignored, which is right, but it
    # used to be ignored in silence -- so a bookmark saved against a
    # requirement since completed reopened looking like a working filter.
    print()
    print("5  a stale or unknown ?req= code says so")
    stale = c.get("/student/%d?q=%s&req=NOT_A_REQ" % (student_id, phrase))
    stale_body = stale.get_data(as_text=True)
    passed &= check("unknown req still renders the page", stale.status_code, 200)
    passed &= check("unknown req is called out",
                    "not one you still have open" in stale_body, True)

    print()
    print("ALL PASS" if passed else "FAILURES ABOVE")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
