"""Tests for editing the working depth-study label.

The label is free text (D-22), so there is almost no validation to test. What
is worth testing is who may write it and what the write does to the rest of
the page:

  1. the student and their advisor of record may edit it; nobody else may,
     and the refusal is a 404 rather than a 403 (Story 1.6);
  2. clearing it must land on ONE empty state. A stored "" and a stored NULL
     both render as "not recorded" but only one of them is the absence the
     requirement links test for, so an empty box has to write NULL;
  3. the label feeds the requirement links' `q=` parameter. Changing it has
     to change those links, or the student edits a label and the page keeps
     searching the old words.

No API key, no network. Needs the seeded database.

    python test_depth_study.py
"""
import os
os.environ["NAVIGATOR_RANKER"] = "tfidf"
os.environ.setdefault("NAVIGATOR_SECRET_KEY", "testsuite-" + "a1b2c3d4" * 8)

import db
import app as appmod

PASS, FAIL = [], []
PASSWORD = "navigator"


def check(desc, got, want):
    ok = got == want
    (PASS if ok else FAIL).append(desc)
    print("%-4s %-64s got %r" % ("PASS" if ok else "FAIL", desc[:64], got))
    return ok


def signed_in(username):
    c = appmod.app.test_client()
    c.post("/signin", data={"username": username, "password": PASSWORD})
    return c


def label_of(student_id):
    conn = db.connect()
    try:
        return conn.execute(
            "SELECT depth_study_label FROM student WHERE student_id = ?",
            (student_id,)).fetchone()["depth_study_label"]
    finally:
        conn.close()


def main():
    passed = True

    conn = db.connect()
    student = conn.execute("""
        SELECT u.username, u.student_id, s.advisor_id, s.depth_study_label
          FROM app_user u JOIN student s ON s.student_id = u.student_id
         WHERE u.role = 'student' AND s.advisor_id IS NOT NULL LIMIT 1
    """).fetchone()
    advisor = conn.execute("""
        SELECT username FROM app_user WHERE role = 'advisor' AND advisor_id = ?
    """, (student["advisor_id"],)).fetchone()
    stranger = conn.execute("""
        SELECT u.username, u.student_id FROM app_user u
         WHERE u.role = 'student' AND u.student_id != ? LIMIT 1
    """, (student["student_id"],)).fetchone()
    conn.close()

    sid = student["student_id"]
    original = student["depth_study_label"]
    url = "/student/%d/depth-study" % sid

    # ---- the student edits their own --------------------------------------
    c = signed_in(student["username"])
    passed &= check("GET is not allowed", c.get(url).status_code, 405)

    c.post(url, data={"depth_study_label": "  marine ecology  "})
    passed &= check("the student can set it", label_of(sid), "marine ecology")
    passed &= check("  and it is trimmed", label_of(sid), "marine ecology")

    page = c.get("/student/%d" % sid).get_data(as_text=True)
    passed &= check("the new label is on the page", "marine ecology" in page, True)
    passed &= check("  in an editable control",
                    'name="depth_study_label"' in page, True)

    # ---- clearing lands on one empty state --------------------------------
    c.post(url, data={"depth_study_label": "   "})
    passed &= check("an empty box clears it to NULL", label_of(sid), None)
    page = c.get("/student/%d" % sid).get_data(as_text=True)
    passed &= check("  and the page says so once", "not recorded" in page, True)

    # ---- the length cap ----------------------------------------------------
    c.post(url, data={"depth_study_label": "marine ecology"})
    c.post(url, data={"depth_study_label": "x" * 200})
    passed &= check("an over-long label is refused", label_of(sid), "marine ecology")
    passed &= check("  and the student is told why",
                    "at most 120 characters"
                    in c.get("/student/%d" % sid).get_data(as_text=True), True)
    passed &= check("exactly 120 is accepted",
                    (c.post(url, data={"depth_study_label": "y" * 120}),
                     label_of(sid))[1], "y" * 120)

    # ---- the advisor of record edits it too -------------------------------
    a = signed_in(advisor["username"])
    a.post(url, data={"depth_study_label": "set by the advisor"})
    passed &= check("the advisor of record can edit it",
                    label_of(sid), "set by the advisor")

    # ---- nobody else -------------------------------------------------------
    other = signed_in(stranger["username"])
    r = other.post(url, data={"depth_study_label": "set by a stranger"})
    passed &= check("another student is refused", r.status_code, 404)
    passed &= check("  and the label is untouched",
                    label_of(sid), "set by the advisor")

    anon = appmod.app.test_client()
    r = anon.post(url, data={"depth_study_label": "set by nobody"})
    passed &= check("a signed-out request is refused", r.status_code in (401, 404), True)
    passed &= check("  and the label is untouched",
                    label_of(sid), "set by the advisor")

    # ---- the label drives the requirement links ---------------------------
    # The links search the depth-study words. If editing the label did not
    # change them, a student would rename their depth study and keep getting
    # results for the old one.
    c.post(url, data={"depth_study_label": "urban hydrology"})
    page = c.get("/student/%d" % sid).get_data(as_text=True)
    passed &= check("requirement links carry the new label",
                    "urban+hydrology" in page or "urban%20hydrology" in page, True)
    passed &= check("  and not the old one", "set+by+the+advisor" in page, False)

    # Put the seeded value back: this suite edits a real student record.
    conn = db.connect()
    db.set_depth_study(conn, sid, original)
    conn.close()
    passed &= check("the seeded label is restored", label_of(sid), original)

    print()
    print("%d assertions, %d passed, %d failed"
          % (len(PASS) + len(FAIL), len(PASS), len(FAIL)))
    print("ALL PASS" if passed and not FAIL else "FAILURES ABOVE")
    return 0 if passed and not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
