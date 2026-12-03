"""Tests for the depth-study plan worksheet (plan.py, db.py, the two routes).

The rules are small; the places this can quietly lie are not:

  1. the lower target is a RANGE. 18 satisfies it and 24 is a ceiling, so a
     plan can be complete and over at once. Both states are asserted, because
     a single "percent done" would show neither;
  2. hours have two possible sources and the student's must win. The catalogue
     holds one term, and a student planning two years out is reading a
     different one;
  3. the routes write, so they are checked for the things writes get wrong --
     a GET that mutates, one student reaching another's rows, and a delete
     keyed on a plan_id without its owner.

No API key, no network. Needs the seeded database for the route checks.

    python test_plan.py
"""
import os
os.environ["NAVIGATOR_RANKER"] = "tfidf"
os.environ.setdefault("NAVIGATOR_SECRET_KEY", "testsuite-" + "a1b2c3d4" * 8)

import db
import plan
import app as appmod

PASS, FAIL = [], []
PASSWORD = "navigator"


def check(desc, got, want):
    ok = got == want
    (PASS if ok else FAIL).append(desc)
    print("%-4s %-64s got %r" % ("PASS" if ok else "FAIL", desc[:64], got))
    return ok


def row(number, credits):
    """A plan row as progress() sees it -- mappings, not database rows."""
    return {"course_number": number, "credits": credits}


def signed_in(username):
    c = appmod.app.test_client()
    c.post("/signin", data={"username": username, "password": PASSWORD})
    return c


def main():
    passed = True

    # ---- the shape of an entry --------------------------------------------
    # A prefix is 2-4 letters and a number is exactly 3 digits. Everything
    # else is rejected with a message that names the field.
    for subject in ["GEO", "CS", "MATH", "geo"]:
        entry, err = plan.parse_entry(subject, "101", hours="3")
        passed &= check("accepts prefix %r" % subject, err, None)
    passed &= check("stores the prefix upper case",
                    plan.parse_entry("geo", "101", hours="3")[0]["subject"], "GEO")

    for bad in ["G", "GEOLO", "GE0", "G3O", ""]:
        entry, err = plan.parse_entry(bad, "101", hours="3")
        passed &= check("rejects prefix %r" % bad, entry, None)
        passed &= check("  and says which field", "prefix" in (err or ""), True)

    for bad in ["12", "1234", "10a", ""]:
        entry, err = plan.parse_entry("GEO", bad, hours="3")
        passed &= check("rejects number %r" % bad, entry, None)
        passed &= check("  and says which field",
                        "course number" in (err or "").lower(), True)

    # ---- the division split ------------------------------------------------
    passed &= check("100 is lower", plan.division_of("100"), "lower")
    passed &= check("299 is lower", plan.division_of("299"), "lower")
    passed &= check("300 is upper", plan.division_of("300"), "upper")
    passed &= check("499 is upper", plan.division_of("499"), "upper")
    # The checklist names 100-499. A 500-level course is not quietly filed
    # under "upper" -- it is refused, and the message says the range.
    passed &= check("500 is neither", plan.division_of("500"), None)
    passed &= check("099 is neither", plan.division_of("099"), None)
    entry, err = plan.parse_entry("GEO", "500", hours="3")
    passed &= check("a 500-level course is refused", entry, None)
    passed &= check("  and the message states the range", "100-499" in err, True)

    # ---- where hours come from (the answer: both) -------------------------
    entry, err = plan.parse_entry("GEO", "101", hours=None, catalog_hours=4)
    passed &= check("blank hours fall back to the catalogue", entry["credits"], 4.0)
    passed &= check("  and the source is recorded", entry["hours_source"], "catalog")

    entry, err = plan.parse_entry("GEO", "101", hours="3", catalog_hours=4)
    passed &= check("typed hours beat the catalogue", entry["credits"], 3.0)
    passed &= check("  and the source is recorded", entry["hours_source"], "student")

    entry, err = plan.parse_entry("XYZ", "101", hours=None, catalog_hours=None)
    passed &= check("no hours and no catalogue entry is an error", entry, None)
    passed &= check("  and it asks for the hours",
                    "enter the hours" in (err or "").lower(), True)

    for bad in ["three", "0", "99", "-3"]:
        entry, err = plan.parse_entry("GEO", "101", hours=bad)
        passed &= check("rejects hours %r" % bad, entry, None)

    # Regression: the catalogue is not trusted further than a student is.
    # Banner files lab and discussion components as 0.0-credit sections, and
    # for 62 loaded courses those outnumber the real ones -- so the lookup can
    # hand back a zero. Accepting it put a course in the plan worth nothing.
    for bogus in [0, 0.0, 99]:
        entry, err = plan.parse_entry("GEO", "101", hours=None,
                                      catalog_hours=bogus)
        passed &= check("catalogue hours of %r are refused" % bogus, entry, None)
        passed &= check("  and the student is asked instead",
                        "enter the hours" in (err or "").lower(), True)

    # ---- the title is optional --------------------------------------------
    entry, _ = plan.parse_entry("GEO", "101", title="", hours="3")
    passed &= check("a blank title is stored as NULL", entry["title"], None)
    entry, _ = plan.parse_entry("GEO", "101", title="  Earth Systems  ", hours="3")
    passed &= check("a typed title is trimmed", entry["title"], "Earth Systems")

    # ---- the two targets ---------------------------------------------------
    p = plan.progress([row("301", 3), row("410", 3), row("101", 3)])
    passed &= check("upper hours count only 300-499", p["upper"]["done"], 6)
    passed &= check("lower hours count only 100-299", p["lower"]["done"], 3)
    passed &= check("upper target is 15", p["upper"]["minimum"], 15)
    passed &= check("upper is short of 15", p["upper"]["satisfied"], False)
    passed &= check("  and says how much is left", p["upper"]["remaining"], 9)

    p = plan.progress([row("3%02d" % i, 3) for i in range(5)])
    passed &= check("15 upper hours satisfies", p["upper"]["satisfied"], True)
    passed &= check("  with nothing remaining", p["upper"]["remaining"], 0)
    passed &= check("  and nothing over", p["upper"]["over"], 0)

    # The range rule, which is the whole reason the lower half is not one
    # number: satisfied at 18, and anything past 24 is flagged rather than
    # silently absorbed.
    p = plan.progress([row("101", 18)])
    passed &= check("18 lower hours satisfies", p["lower"]["satisfied"], True)
    passed &= check("  and is not over", p["lower"]["over"], 0)
    p = plan.progress([row("101", 24)])
    passed &= check("24 lower hours is still not over", p["lower"]["over"], 0)
    p = plan.progress([row("101", 27)])
    passed &= check("27 lower hours is complete", p["lower"]["satisfied"], True)
    passed &= check("  AND over by 3", p["lower"]["over"], 3)
    passed &= check("the lower label states the range",
                    p["lower"]["range_label"], "18–24")

    # ---- persistence -------------------------------------------------------
    conn = db.connect()
    db.ensure_plan_table(conn)
    student_id = conn.execute("SELECT MIN(student_id) AS i FROM student").fetchone()["i"]
    other_id = conn.execute("SELECT MAX(student_id) AS i FROM student").fetchone()["i"]
    # Only ever touch rows this file creates. The first version of this test
    # cleared the whole plan for the lowest and highest student_id, which on
    # the seeded database is somebody's actual worksheet -- a test suite that
    # deletes real records to make room for its own is a worse bug than
    # anything it could catch.
    conn.execute("DELETE FROM planned_course WHERE subject = 'ZZT'")
    conn.commit()

    def zzt(sid):
        return [r for r in db.planned_courses(conn, sid) if r["subject"] == "ZZT"]

    entry, _ = plan.parse_entry("ZZT", "301", title="Test Course", hours="3")
    plan_id, err = db.add_planned_course(conn, student_id, entry)
    passed &= check("a row is inserted", err, None)
    _, err = db.add_planned_course(conn, student_id, entry)
    passed &= check("the same course twice is refused", err is not None, True)
    passed &= check("  and the message names the course", "ZZT 301" in (err or ""), True)
    passed &= check("still one row", len(zzt(student_id)), 1)

    # A delete keyed on plan_id alone would reach across students.
    passed &= check("another student cannot delete it",
                    db.delete_planned_course(conn, other_id, plan_id), False)
    passed &= check("  so the row survives", len(zzt(student_id)), 1)
    passed &= check("the owner can delete it",
                    db.delete_planned_course(conn, student_id, plan_id), True)
    passed &= check("  and it is gone", len(zzt(student_id)), 0)

    # ---- the catalogue lookup ---------------------------------------------
    known = conn.execute("""
        SELECT c.subject, c.course_number FROM course c
          JOIN course_offering o ON o.course_id = c.course_id
         WHERE o.credits IS NOT NULL LIMIT 1
    """).fetchone()
    found = db.catalog_course(conn, known["subject"], known["course_number"])
    passed &= check("a loaded course is found", found is not None, True)
    passed &= check("  with a title", bool(found["title"]), True)
    passed &= check("  and hours", found["credits"] is not None, True)
    passed &= check("lower case input still finds it",
                    db.catalog_course(conn, known["subject"].lower(),
                                      known["course_number"]) is not None, True)
    passed &= check("an unknown course is not invented",
                    db.catalog_course(conn, "ZZT", "999"), None)

    # The same regression at the SQL end: for a course whose zero-credit
    # components outnumber its real sections, the lookup must still return the
    # real hours rather than winning a popularity vote with 0.0.
    mixed = conn.execute("""
        SELECT c.subject, c.course_number
          FROM course c
          JOIN course_offering o ON o.course_id = c.course_id
         GROUP BY c.course_id
        HAVING SUM(o.credits = 0) > SUM(o.credits > 0) AND SUM(o.credits > 0) > 0
         LIMIT 1
    """).fetchone()
    if mixed:
        got = db.catalog_course(conn, mixed["subject"], mixed["course_number"])
        passed &= check("zero-credit components do not win the hours vote (%s %s)"
                        % (mixed["subject"], mixed["course_number"]),
                        got["credits"] > 0, True)
    else:
        print("SKIP no mixed-credit course in this database")
    conn.close()

    # Hours render as a student would write them: no trailing .0, and halves
    # survive. `|round|int`, the obvious Jinja spelling, turns 4.5 into 4.
    fmt = appmod.app.jinja_env.filters["hours"]
    passed &= check("3.0 hours renders as 3", fmt(3.0), "3")
    passed &= check("4.5 hours survives rendering", fmt(4.5), "4.5")

    # ---- the routes --------------------------------------------------------
    conn = db.connect()
    user = conn.execute("""
        SELECT u.username, u.student_id FROM app_user u
         WHERE u.role = 'student' AND u.student_id IS NOT NULL LIMIT 1
    """).fetchone()
    conn.close()
    sid = user["student_id"]
    c = signed_in(user["username"])
    base = "/student/%d" % sid

    # A GET that writes fires from a prefetch. Both routes are POST only.
    passed &= check("GET /plan is not allowed",
                    c.get(base + "/plan").status_code, 405)

    c.post(base + "/plan", data={"subject": "zzt", "course_number": "301",
                                 "title": "", "hours": "3"})
    conn = db.connect()
    rows = [r for r in db.planned_courses(conn, sid) if r["subject"] == "ZZT"]
    conn.close()
    passed &= check("the route stores the entry", len(rows), 1)
    passed &= check("  upper cased", rows[0]["subject"], "ZZT")

    page = c.get(base).get_data(as_text=True)
    passed &= check("the plan renders on the page", "Depth-study plan" in page, True)
    passed &= check("  with the course on it", "ZZT 301" in page, True)
    passed &= check("  and the upper target stated", "/15 upper" in page, True)
    passed &= check("  and the lower range stated", "18–24 lower" in page, True)

    # A rejected entry has to say so on the page, not fail silently.
    c.post(base + "/plan", data={"subject": "TOOLONG", "course_number": "301"})
    passed &= check("a bad prefix is reported to the student",
                    "two to four letters" in c.get(base).get_data(as_text=True), True)

    # Each box has its own add form, so the form is making a claim about what
    # belongs in it. A lower-division number posted from the Upper box is
    # refused rather than quietly filed in the other box -- which is what
    # deriving the division from the number alone would have done.
    r = c.post(base + "/plan", data={"subject": "ZZT", "course_number": "105",
                                     "hours": "3", "division": "upper"})
    conn = db.connect()
    # Matched on BOTH fields. On course_number alone this also catches the
    # student's own PH 105, which is real worksheet data and nothing to do
    # with the entry under test -- the same trap as the ZZT guard above.
    passed &= check("a 100-level course is refused by the upper box",
                    [x for x in db.planned_courses(conn, sid)
                     if x["subject"] == "ZZT"
                     and x["course_number"] == "105"], [])
    conn.close()
    page = c.get(base).get_data(as_text=True)
    passed &= check("  and the message names the right box",
                    "Add it from the lower division box" in page, True)

    # The same entry through its own box goes in.
    c.post(base + "/plan", data={"subject": "ZZT", "course_number": "105",
                                 "hours": "3", "division": "lower"})
    conn = db.connect()
    passed &= check("  and the lower box accepts it",
                    len([x for x in db.planned_courses(conn, sid)
                         if x["subject"] == "ZZT"
                         and x["course_number"] == "105"]), 1)
    conn.close()

    # A division field that is absent or junk must not become a flash
    # category or a filter -- it falls back to the section-level channel and
    # the entry is judged on its number alone.
    c.post(base + "/plan", data={"subject": "ZZT", "course_number": "310",
                                 "hours": "3", "division": "../nonsense"})
    conn = db.connect()
    passed &= check("an unknown division value is ignored, not trusted",
                    len([x for x in db.planned_courses(conn, sid)
                         if x["course_number"] == "310"]), 1)
    conn.close()

    # Another student's plan is out of reach, and the refusal is a 404 -- a
    # 403 would confirm the row exists (Story 1.6).
    conn = db.connect()
    victim = conn.execute("""
        SELECT student_id FROM student WHERE student_id != ? LIMIT 1
    """, (sid,)).fetchone()["student_id"]
    conn.close()
    r = c.post("/student/%d/plan" % victim,
               data={"subject": "ZZT", "course_number": "302", "hours": "3"})
    passed &= check("posting to another student's plan is refused",
                    r.status_code, 404)
    conn = db.connect()
    passed &= check("  and nothing was written",
                    [x for x in db.planned_courses(conn, victim)
                     if x["subject"] == "ZZT"], [])

    # ------------------------------------------------------------------
    # A rejected add must be VISIBLE, and the hard case is the empty plan.
    #
    # The message was always in the HTML. The panel wrapping it opened only
    # `{% if planned or plan_errors %}`, and an add rejection flashes to
    # plan:upper / plan:lower -- which correctly reopens the inner
    # <details class="plan-edit"> and was then sealed inside a shut parent.
    # So a student with nothing planned yet got a reload, a closed panel, a
    # summary still reading 0, their typed values gone, and no error: the one
    # moment a beginner most needs the message is the one moment it did not
    # render. It appeared only once they already had a course planned.
    conn = db.connect()
    empty = conn.execute("""
        SELECT s.student_id FROM student s
         WHERE NOT EXISTS (SELECT 1 FROM planned_course p
                            WHERE p.student_id = s.student_id)
         LIMIT 1
    """).fetchone()
    conn.close()

    if empty is None:
        passed &= check("no student with an empty plan to test with", True, True)
    else:
        esid = empty["student_id"]
        conn = db.connect()
        user = conn.execute(
            "SELECT username FROM app_user WHERE student_id = ?",
            (esid,)).fetchone()["username"]
        conn.close()
        ec = signed_in(user)

        before = ec.get("/student/%d" % esid).get_data(as_text=True)
        passed &= check("the plan panel starts shut on an empty plan",
                        '<details class="plan panel" open>' in before, False)

        # hours="three" is the live route to a server-side rejection: subject
        # and course_number carry HTML patterns that stop a bad value in the
        # browser, and hours does not.
        bad = ec.post("/student/%d/plan" % esid,
                      data={"subject": "ZZT", "course_number": "302",
                            "hours": "three", "division": "upper",
                            "back": "/student/%d" % esid},
                      follow_redirects=True)
        body = bad.get_data(as_text=True)
        passed &= check("the rejection message is on the page",
                        "Hours must be a number" in body, True)
        passed &= check("and the panel holding it is OPEN",
                        '<details class="plan panel" open>' in body, True)
        passed &= check("nothing was added",
                        "ZZT" in body, False)

    # Clean up the rows this run made.
    conn = db.connect()
    conn.execute("DELETE FROM planned_course WHERE subject = 'ZZT'")
    conn.commit()
    conn.close()

    print()
    print("%d assertions, %d passed, %d failed"
          % (len(PASS) + len(FAIL), len(PASS), len(FAIL)))
    print("ALL PASS" if passed and not FAIL else "FAILURES ABOVE")
    return 0 if passed and not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
