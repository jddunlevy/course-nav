"""Guard: no page arrives with a disclosure already expanded.

Every <details> on a signed-in page is reference material the reader opens when
they want it -- the depth-study plan, the outstanding requirements, the browse
list, the depth-study editor, the demo logins. Arriving with two or three of
them already open made the record column a wall of cards before the reader had
asked anything, and it is an easy thing to put back by accident: one `open`
attribute, or one `{% if %}` that opens a panel because it merely has content.

There is exactly one case where a panel must open itself, and it is the
opposite failure: a validation message flashed into a box INSIDE a disclosure
is a message nobody reads. That is asserted here too, so the rule above cannot
be tightened into hiding errors.

Also checked: the header states one identity. It used to carry a `who` label
beside "Signed in as X ROLE" that, on every page, printed the same name and the
same role a second time.

Needs the seeded database (python seed.py). No API key, no pytest.

    python test_collapsed_on_load.py
"""
import os
import re

os.environ.setdefault("NAVIGATOR_RANKER", "tfidf")
os.environ.setdefault("NAVIGATOR_SECRET_KEY", "testsuite-" + "a1b2c3d4" * 8)

import app as appmod
import db

PASS, FAIL = [], []


def check(desc, got, want):
    ok = got == want
    (PASS if ok else FAIL).append(desc)
    print("%-4s %-62s got %r" % ("PASS" if ok else "FAIL", desc[:62], got))
    return ok


def open_details(html):
    """The class of every <details> rendered expanded."""
    out = []
    for tag in re.findall(r"<details\b[^>]*>", html):
        if re.search(r"\bopen\b", tag):
            m = re.search(r'class="([^"]*)"', tag)
            out.append(m.group(1) if m else tag)
    return out


conn = db.connect()
ADVISOR_ID = 1
advisees = db.advisees(conn, ADVISOR_ID)
labelled = next(s for s in advisees if s["depth_study_label"])
unlabelled = next(s for s in advisees if not s["depth_study_label"])
req = next(r for r in db.outstanding_buckets(conn, unlabelled["student_id"])
           if not r["satisfied"])

client = appmod.app.test_client()
client.post("/signin", data={"username": "dwhitfield", "password": "navigator"})

PAGES = [
    ("the sign-in screen", "/signin"),
    ("the advisee roster", "/advisor/%d" % ADVISOR_ID),
    ("a student's page, no search", "/advisor/%d/student/%d"
     % (ADVISOR_ID, labelled["student_id"])),
    ("a ranked result page", "/advisor/%d/student/%d?q=climate+policy"
     % (ADVISOR_ID, labelled["student_id"])),
    ("a requirement with no phrase", "/advisor/%d/student/%d?req=%s"
     % (ADVISOR_ID, unlabelled["student_id"], req["code"])),
]

print("1  nothing is expanded on arrival")
for name, path in PAGES:
    r = client.get(path)
    check("%s renders" % name, r.status_code, 200)
    check("%s: nothing pre-expanded" % name,
          open_details(r.get_data(as_text=True)), [])


# The requirement page's course list is the whole of its answer, so it must be
# VISIBLE -- collapsing it to honour the rule above would be the dead end the
# links were changed to fix. It is a panel rather than a disclosure, which is
# how both rules hold at once.
print()
print("2  but the page whose only content is a list still shows it")
bare = client.get("/advisor/%d/student/%d?req=%s"
                  % (ADVISOR_ID, unlabelled["student_id"], req["code"])
                  ).get_data(as_text=True)
check("the courses are listed, not folded away",
      len(re.findall(r'<li class="[^"]*">', bare)) > 0, True)
check("and the list is not inside a <details>",
      "<details" in bare.split('class="panel panel-results browse"')[-1]
      .split("</section>")[0], False)


# The one case that MUST open itself.
print()
print("3  a rejected plan entry reopens the panel holding its message")
back = "/advisor/%d/student/%d" % (ADVISOR_ID, labelled["student_id"])
posted = client.post("/student/%d/plan" % labelled["student_id"],
                     data={"division": "upper", "subject": "GEO",
                           "course_number": "101",  # lower-division, from the
                           "hours": "", "title": "",  # upper-division box
                           "back": back},
                     follow_redirects=True)
check("the rejection lands back on the page", posted.status_code, 200)
rejected = posted.get_data(as_text=True)
check("the panel carrying the message is open",
      [c for c in open_details(rejected) if "plan" in c] != [], True)
check("and the message itself is on the page",
      "upper division box" in rejected or "lower-division course" in rejected,
      True)

conn.close()


print()
print("4  the header states one identity, not the same one twice")
for name, path in PAGES[1:]:
    body = client.get(path).get_data(as_text=True)
    head = body[body.find("<header"):body.find("</header>") + 9]
    check("%s: the signed-in advisor is named once" % name,
          head.count("Dana Whitfield"), 1)
    check("%s: and their role once" % name,
          len(re.findall(r"\badvisor\b", head, re.I)), 1)

print()
print("%d assertions, %d passed, %d failed"
      % (len(PASS) + len(FAIL), len(PASS), len(FAIL)))
raise SystemExit(1 if FAIL else 0)
