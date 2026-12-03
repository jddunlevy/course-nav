"""SQLite access for the Course Navigator.

One module, one connection helper, and the queries the views need. No ORM:
the schema is the deliverable and it should stay readable as SQL.
"""

import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "navigator.db")
SCHEMA = os.path.join(HERE, "schema.sql")
REFERENCE = os.path.join(HERE, "reference_data.sql")


def connect(path=DB_PATH, timeout=10.0):
    conn = sqlite3.connect(path, timeout=timeout)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    # Make a writer wait for the lock rather than raise immediately. Without
    # this, a search run during descriptions.py dies with "database is locked".
    # Journal mode is set once in create(); switching it needs an exclusive
    # lock, so it cannot be done from an ordinary connection.
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


def create(path=DB_PATH, drop=False):
    """Build an empty database with reference data loaded."""
    if drop and os.path.exists(path):
        os.remove(path)
    conn = connect(path)
    # WAL lets readers keep working while a writer holds the lock -- e.g. a
    # search during a descriptions.py run. Set once, at creation; it persists.
    conn.execute("PRAGMA journal_mode = WAL")
    with open(SCHEMA, encoding="utf-8") as f:
        conn.executescript(f.read())
    with open(REFERENCE, encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    return conn


def bucket_map(conn):
    """Banner attribute description -> bucket_id, for the 12 allowlisted only."""
    return {r["banner_attribute"]: r["bucket_id"]
            for r in conn.execute("SELECT banner_attribute, bucket_id FROM gen_ed_bucket")}


def outstanding_buckets(conn, student_id):
    """Buckets the student still needs, with hours remaining.

    A requirement is satisfied by hours anywhere in its bucket union (D-28), so
    remaining hours are computed per requirement and then attributed to every
    bucket in that union. A section tagged with any of those buckets can close it.

    The must-include clauses (one Literature, one History) are tracked separately:
    a bucket stays outstanding while its own min_hours is unmet even if the pool
    total is already satisfied.
    """
    rows = conn.execute("""
        SELECT r.requirement_id, r.code, r.name, r.hours_needed, r.min_courses,
               r.lab_hours_needed,
               -- DISTINCT matters: a course carrying two buckets from the SAME
               -- requirement's union (SPA 101 is both World Language and
               -- Humanities) would otherwise have its credits counted twice and
               -- overstate progress -- marking a requirement satisfied and
               -- hiding a course the student still needs.
               COALESCE((
                   SELECT SUM(credits) FROM (
                       SELECT DISTINCT cc.completed_id, cc.credits
                       FROM completed_course cc
                       JOIN completed_course_bucket ccb
                            ON ccb.completed_id = cc.completed_id
                       JOIN requirement_bucket rb2 ON rb2.bucket_id = ccb.bucket_id
                       WHERE cc.student_id = ?
                         AND rb2.requirement_id = r.requirement_id
                   )
               ), 0) AS hours_done
        FROM requirement r
        WHERE r.rule_kind = 'bucket'
        ORDER BY r.system, r.code
    """, (student_id,)).fetchall()

    out = []
    for r in rows:
        needed = r["hours_needed"]
        done = r["hours_done"] or 0
        if needed is not None:
            remaining = max(needed - done, 0)
            satisfied = remaining == 0
        else:
            satisfied = done > 0
            remaining = 0 if satisfied else (r["min_courses"] or 1) * 3

        buckets = conn.execute("""
            SELECT b.bucket_id, b.code, b.name, rb.is_must_include, rb.min_hours,
                   COALESCE((
                       SELECT SUM(cc.credits)
                       FROM completed_course cc
                       JOIN completed_course_bucket ccb ON ccb.completed_id = cc.completed_id
                       WHERE cc.student_id = ? AND ccb.bucket_id = b.bucket_id
                   ), 0) AS bucket_hours_done
            FROM requirement_bucket rb
            JOIN gen_ed_bucket b ON b.bucket_id = rb.bucket_id
            WHERE rb.requirement_id = ?
        """, (student_id, r["requirement_id"])).fetchall()

        open_buckets = []
        for b in buckets:
            must_unmet = (b["is_must_include"]
                          and (b["bucket_hours_done"] or 0) < (b["min_hours"] or 0))
            if not satisfied or must_unmet:
                open_buckets.append({
                    "bucket_id": b["bucket_id"],
                    "code": b["code"],
                    "name": b["name"],
                    "must_include": bool(b["is_must_include"]),
                    "must_unmet": bool(must_unmet),
                })

        out.append({
            "requirement_id": r["requirement_id"],
            "code": r["code"],
            "name": r["name"],
            "hours_needed": needed,
            "hours_done": done,
            "hours_remaining": remaining,
            "lab_hours_needed": r["lab_hours_needed"],
            "satisfied": satisfied and not any(b["must_unmet"] for b in open_buckets),
            "buckets": open_buckets,
        })
    return out


def numeric_progress(conn, student_id):
    """Hours-total requirements. Displayed only; never ranked on."""
    rows = conn.execute(
        "SELECT * FROM requirement WHERE rule_kind = 'numeric' ORDER BY code").fetchall()
    out = []
    for r in rows:
        if r["min_course_level"]:
            done = conn.execute("""
                SELECT COALESCE(SUM(credits), 0) FROM completed_course
                WHERE student_id = ?
                  AND CAST(REPLACE(course_number, '-', '') AS INTEGER) >= ?
            """, (student_id, r["min_course_level"])).fetchone()[0]
        else:
            done = conn.execute(
                "SELECT COALESCE(SUM(credits), 0) FROM completed_course WHERE student_id = ?",
                (student_id,)).fetchone()[0]
        out.append({
            "code": r["code"], "name": r["name"],
            "hours_needed": r["hours_needed"], "hours_done": done,
            "note": r["note"],
            # depth-study rules need a depth-study flag we do not collect in v1
            "approximate": r["code"].startswith("NC_"),
        })
    return out


# The undergraduate range, and the sole reason this module knows about course
# numbers at all. It mirrors plan.division_of(): lower is 100-299, upper is
# 300-499, and anything outside that pair is not a course this product can
# recommend. Keeping the bound here rather than in rank.py means the number
# never enters the index, so every count the page states is already a count of
# plannable courses -- a filter applied later would have had to be explained in
# the totals.
#
# Without it the ranker recommended what the plan form then refused: 3,302 of
# the 9,621 sections offered in 202710 are numbered 500 and above, and for a
# sophomore searching "climate policy" the first, fifth and sixth results were
# PSC 664, CJ 686 and BEF 639 -- graduate courses whose add is rejected with
# "outside that range". The 7 sections numbered below 100 are excluded by the
# same rule and for the same reason.
UNDERGRADUATE_MIN = 100
UNDERGRADUATE_MAX = 499


def offerings_for_term(conn, term):
    """Every offered undergraduate section with its text and its buckets.

    Sections outside UNDERGRADUATE_MIN..MAX are not returned at all -- see the
    note on those constants.
    """
    rows = conn.execute("""
        SELECT o.offering_id, o.crn, o.term, o.section, o.credits, o.days,
               o.begin_time, o.end_time, o.schedule_type, o.instructors,
               o.seats_available, o.open_section, o.is_special_topics,
               o.section_text,
               c.subject, c.course_number, c.title, c.description,
               c.topic_uncertain
        FROM course_offering o
        JOIN course c ON c.course_id = o.course_id
        WHERE o.term = ?
          AND CAST(c.course_number AS INTEGER) BETWEEN ? AND ?
    """, (term, UNDERGRADUATE_MIN, UNDERGRADUATE_MAX)).fetchall()

    buckets = {}
    for r in conn.execute("""
        SELECT oa.offering_id, b.bucket_id, b.code, b.name
        FROM offering_attribute oa
        JOIN gen_ed_bucket b ON b.bucket_id = oa.bucket_id
        WHERE oa.bucket_id IS NOT NULL
    """):
        buckets.setdefault(r["offering_id"], []).append(
            {"bucket_id": r["bucket_id"], "code": r["code"], "name": r["name"]})

    out = []
    for r in rows:
        d = dict(r)
        d["buckets"] = buckets.get(r["offering_id"], [])
        out.append(d)
    return out


def get_student(conn, student_id):
    return conn.execute("""
        SELECT s.*, a.name AS advisor_name
        FROM student s LEFT JOIN advisor a ON a.advisor_id = s.advisor_id
        WHERE s.student_id = ?
    """, (student_id,)).fetchone()


def advisees(conn, advisor_id, name_query=None):
    """This advisor's students, optionally narrowed to part of a name.

    The name filter is ANDed into the SAME query as advisor_id rather than
    applied to the rows afterwards. That is the whole of Story 7.6's AC 3 on the
    scoping side: a student who is not this advisor's advisee cannot be returned,
    by construction rather than by a second step someone can later drop. It is
    also AC 6 -- the caller loops `outstanding_buckets` over whatever comes back,
    at ten queries each, so the narrowing has to happen before that loop.

    Matching is on a substring, case-insensitively: SQLite's LIKE folds case for
    ASCII. The LIKE wildcards are escaped, so a query of "%" looks for a literal
    percent sign instead of returning the whole roster.
    """
    sql = "SELECT * FROM student WHERE advisor_id = ?"
    params = [advisor_id]
    q = (name_query or "").strip()
    if q:
        # "/" as the escape character rather than a backslash: it needs no
        # doubling in a Python literal, so what is written here is what SQLite
        # receives.
        esc = q.replace("/", "//").replace("%", "/%").replace("_", "/_")
        sql += " AND name LIKE ? ESCAPE '/'"
        params.append("%" + esc + "%")
    return conn.execute(sql + " ORDER BY name", params).fetchall()


# groups dict key -> recommendation.result_group value. Ordered as displayed.
RESULT_GROUPS = (("relevant", "relevance"), ("both", "both"),
                 ("requirement_only", "requirement_only"))


def save_search(conn, student_id, actor_user_id, term, phrase, groups):
    """Persist one search and the three displayed result groups.

    `rank` restarts at 1 within each group, because a position only means
    anything relative to the group it was shown in. A dual-fit course is stored
    twice -- once as 'relevance', once as 'both' -- which is the overlap the
    table's UNIQUE (request_id, offering_id, result_group) exists to allow.
    """
    cur = conn.execute(
        "INSERT INTO search_request (student_id, actor_user_id, term, phrase)"
        " VALUES (?, ?, ?, ?)",
        (student_id, actor_user_id, term, phrase))
    request_id = cur.lastrowid
    for key, label in RESULT_GROUPS:
        for i, r in enumerate(groups.get(key) or [], 1):
            cur = conn.execute("""
                INSERT INTO recommendation
                    (request_id, offering_id, rank, score, bucket_score,
                     relevance_score, flag, result_group, reason)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (request_id, r["offering_id"], i, r["score"], r["bucket_score"],
                  r["relevance_score"], r["flag"], label, r["reason"]))
            rec_id = cur.lastrowid
            for b in r["buckets_closed"]:
                conn.execute(
                    "INSERT INTO recommendation_bucket (recommendation_id, bucket_id)"
                    " VALUES (?, ?)", (rec_id, b["bucket_id"]))
    conn.commit()
    return request_id


# ---------------------------------------------------------------------------
# Depth-study plan
# ---------------------------------------------------------------------------

# Kept as DDL here as well as in schema.sql so an existing navigator.db gains
# the table without a rebuild. ingest.py --reset is a 14 MB, multi-minute job
# and nobody should have to run it to try a planning worksheet.
PLANNED_COURSE_DDL = """
CREATE TABLE IF NOT EXISTS planned_course (
    plan_id       INTEGER PRIMARY KEY,
    student_id    INTEGER NOT NULL REFERENCES student(student_id),
    subject       TEXT NOT NULL,
    course_number TEXT NOT NULL,
    title         TEXT,
    credits       REAL NOT NULL,
    hours_source  TEXT NOT NULL CHECK (hours_source IN ('catalog', 'student')),
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (student_id, subject, course_number)
)
"""


def ensure_plan_table(conn):
    """Idempotent. Called once at app start, not per request."""
    conn.execute(PLANNED_COURSE_DDL)
    conn.commit()


def catalog_course(conn, subject, course_number):
    """Title and typical hours for a course, or None if it is not loaded.

    Hours live on the OFFERING, not the course, because Banner carries them
    per section -- and a handful of courses are variable-credit, so the same
    course_id has several. The most common value is the honest answer to
    "what is this course worth"; MAX would quietly promote every variable
    course to its ceiling.

    Zero-credit sections are excluded before the vote. In Banner a 0.0 is a
    lab, discussion or recitation component rather than a course worth no
    hours, and for 62 of the loaded courses those components OUTNUMBER the
    real sections -- GEO 101 has 45 at 0.0 against 8 at 4.0, so a plain
    popularity vote returns zero and the plan silently counts the course for
    nothing. Where every section is 0.0 the answer is NULL, which sends the
    student to the hours field instead of inventing a number.
    """
    row = conn.execute("""
        SELECT c.title,
               (SELECT o.credits
                  FROM course_offering o
                 WHERE o.course_id = c.course_id AND o.credits > 0
                 GROUP BY o.credits
                 ORDER BY COUNT(*) DESC, o.credits DESC
                 LIMIT 1) AS credits
          FROM course c
         WHERE c.subject = ? AND c.course_number = ?
    """, (subject.upper(), course_number)).fetchone()
    return row


def planned_courses(conn, student_id):
    """The student's plan, oldest first -- the order they built it in.

    Each row carries `in_catalog`: whether a course with that subject and
    number exists in the loaded catalogue at all. The plan deliberately
    ACCEPTS codes that do not (D-22, and a student planning against a
    different catalog year has to be able to overrule the one term this
    database holds), so this is a note and never a rejection -- but without
    it a typo was indistinguishable from a real course: `PS 101` for `PY 101`
    was filed in silence, shown as "title not recorded", and its hours counted
    toward the division total like any other row.
    """
    return conn.execute("""
        SELECT p.*,
               EXISTS (SELECT 1 FROM course c
                        WHERE c.subject = p.subject
                          AND c.course_number = p.course_number) AS in_catalog
          FROM planned_course p
         WHERE p.student_id = ?
         ORDER BY p.plan_id
    """, (student_id,)).fetchall()


def add_planned_course(conn, student_id, entry):
    """Insert one validated entry. Returns (plan_id, error).

    The duplicate check is the UNIQUE constraint, caught rather than
    pre-queried: a SELECT-then-INSERT is a race, and this one is cheap to let
    the database settle.
    """
    try:
        cur = conn.execute("""
            INSERT INTO planned_course
                (student_id, subject, course_number, title, credits, hours_source)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (student_id, entry["subject"], entry["course_number"],
              entry["title"], entry["credits"], entry["hours_source"]))
        conn.commit()
        return cur.lastrowid, None
    except sqlite3.IntegrityError:
        conn.rollback()
        return None, ("%s %s is already in the plan."
                      % (entry["subject"], entry["course_number"]))


def delete_planned_course(conn, student_id, plan_id):
    """Remove one row. student_id is in the WHERE clause, not just the URL:
    without it, any plan_id would delete any student's row."""
    cur = conn.execute("""
        DELETE FROM planned_course WHERE plan_id = ? AND student_id = ?
    """, (plan_id, student_id))
    conn.commit()
    return cur.rowcount > 0


def set_depth_study(conn, student_id, label):
    """Write the working depth-study label. Returns True if a row changed.

    D-22 holds: this is a free-text working label, not a controlled value.
    There is no vocabulary to validate against and ranking never reads it --
    it reads the typed phrase -- so the only rules are a trim and a length
    cap. An empty string clears it back to "not recorded" rather than
    storing a blank, so the page has one way to say "nothing here".
    """
    label = (label or "").strip() or None
    cur = conn.execute("""
        UPDATE student SET depth_study_label = ? WHERE student_id = ?
    """, (label, student_id))
    conn.commit()
    return cur.rowcount > 0
