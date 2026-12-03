"""Tests for the `next` and `back` redirect guard (app.same_site_path).

Both fields are attacker-supplied and both end up in a Location header. The
guard used to be a prefix test -- `v.startswith("/") and not
v.startswith("//")` -- and the two strings that defeated it are the reason this
file exists. They are not hypothetical; agent-driven user testing walked out of
the origin with both:

    /<TAB>/example.com   passes a prefix test because the second character is
                         not "/", and then redirect() strips the tab per the
                         URL spec and puts `//example.com` on the wire.
    /\\example.com        is emitted verbatim and normalised by the browser to
                         https://example.com.

A third, /<CR>/example.com, reached Werkzeug and raised ValueError("Header
values must not contain newline characters") -- an unhandled 500 on /signin,
reachable with no session at all.

The assertions below are therefore about the LOCATION HEADER, not about the
status code: a 302 to the wrong host is the bug, and every one of these inputs
produced a 302.

The second half covers a usability defect in the same field. `next` was checked
for being same-site but never for being VIEWABLE, so a correct sign-in could
redirect straight into abort(404): the user was signed in, on a blank error
page, told to check their spelling.

Needs the seeded database (python seed.py). No API key, no pytest.

    python test_redirect_guard.py
"""

import os

os.environ.setdefault("NAVIGATOR_RANKER", "tfidf")
os.environ.setdefault("NAVIGATOR_SECRET_KEY",
                      "testsuite-" + "a1b2c3d4" * 8)

import app as appmod

PASS, FAIL = [], []


def check(desc, ok, evidence):
    (PASS if ok else FAIL).append((desc, evidence))
    print("%-4s %-62s %s" % ("PASS" if ok else "FAIL", desc[:62], evidence))


def client():
    return appmod.app.test_client()


def signed_in(username="tlindqvist"):
    c = client()
    c.post("/signin", data={"username": username, "password": "navigator"})
    return c


# The strings that must never reach the Location header, each with the reason
# it is dangerous. Tab/CR/LF are stripped by URL parsers AFTER a naive guard
# has already approved them; the backslash is normalised to a slash by every
# major browser; the rest are the obvious forms.
HOSTILE = [
    ("/\t/example.com", "tab is stripped, leaving a protocol-relative URL"),
    ("/\r/example.com", "CR raises in Werkzeug -- was an unhandled 500"),
    ("/\n/example.com", "LF, same"),
    ("/\\example.com", "browsers read the backslash as a slash"),
    ("//example.com", "protocol-relative"),
    ("///example.com", "three slashes, still protocol-relative"),
    ("https://example.com", "absolute, other host"),
    ("http://example.com", "absolute, other host"),
    ("javascript:alert(1)", "scheme that is not navigation at all"),
    ("\\/example.com", "backslash first"),
    ("/\t\t//example.com", "two tabs"),
]

SAFE = ["/student/3", "/student/3?q=climate", "/advisor/1", "/"]


def offsite(location):
    """True when a Location header leaves this origin.

    Judged the way a browser judges it: strip what a URL parser strips, then
    look for a host. A bare "//host" or "/\\host" is off-site even though
    neither has a scheme.
    """
    if location is None:
        return False
    cleaned = location.translate({0x09: None, 0x0A: None, 0x0D: None})
    cleaned = cleaned.replace("\\", "/")
    return cleaned.startswith("//") or "://" in cleaned


def main():
    print("=" * 96)
    print("1  same_site_path() rejects every hostile value")
    for value, why in HOSTILE:
        check("rejected: %r (%s)" % (value, why),
              appmod.same_site_path(value) is None,
              repr(appmod.same_site_path(value)))
    for value in SAFE:
        check("accepted: %r" % value, appmod.same_site_path(value) == value,
              repr(appmod.same_site_path(value)))
    check("empty is rejected", appmod.same_site_path("") is None, "None")
    check("None is rejected", appmod.same_site_path(None) is None, "None")

    print()
    print("2  POST /signin next= never emits an off-site Location, never 500s")
    for value, why in HOSTILE:
        c = client()
        r = c.post("/signin", data={"username": "tlindqvist",
                                    "password": "navigator", "next": value})
        loc = r.headers.get("Location")
        check("next=%r -> stays on site" % value, not offsite(loc),
              "%s %s" % (r.status_code, loc))
        check("next=%r -> not a 500" % value, r.status_code != 500,
              r.status_code)

    print()
    print("3  POST a plan form back= never emits an off-site Location")
    # plan/<id>/delete with an id that is not this student's writes nothing --
    # it flashes "That course is not in the plan." and redirects -- so it is
    # the safe vehicle for exercising `back` without touching any record.
    for value, why in HOSTILE:
        c = signed_in()
        r = c.post("/student/3/plan/999999/delete", data={"back": value})
        loc = r.headers.get("Location")
        check("back=%r -> stays on site" % value, not offsite(loc),
              "%s %s" % (r.status_code, loc))
        check("back=%r -> not a 500" % value, r.status_code != 500,
              r.status_code)

    print()
    print("4  a safe back= is still honoured")
    c = signed_in()
    r = c.post("/student/3/plan/999999/delete", data={"back": "/student/3?q=x"})
    check("back=/student/3?q=x is followed",
          r.headers.get("Location", "").endswith("/student/3?q=x"),
          r.headers.get("Location"))

    print()
    print("5  next= is dropped when it names a record the user may not see")
    # Priya (student 5) is advised by Marcus (advisor 2). Nothing about
    # student 1 or advisor 1 is hers.
    for value in ("/student/1", "/advisor/1", "/advisor/1/student/1"):
        c = client()
        r = c.post("/signin", data={"username": "praman",
                                    "password": "navigator", "next": value})
        loc = r.headers.get("Location", "")
        check("next=%s lands on her own page, not a 404" % value,
              loc.endswith("/student/5"), "%s %s" % (r.status_code, loc))
        # The point of the fix: she must not be signed in and staring at an
        # error. Follow it and confirm the destination actually renders.
        r2 = c.post("/signin", data={"username": "praman",
                                     "password": "navigator", "next": value},
                    follow_redirects=True)
        check("next=%s then renders her record" % value,
              r2.status_code == 200 and b"Priya Raman" in r2.data,
              r2.status_code)

    print()
    print("6  next= is honoured when it DOES name something she may see")
    c = client()
    r = c.post("/signin", data={"username": "praman", "password": "navigator",
                                "next": "/student/5?q=anthropology"},
               follow_redirects=False)
    check("her own record with a query string is kept",
          r.headers.get("Location", "").endswith("/student/5?q=anthropology"),
          r.headers.get("Location"))

    print()
    print("=" * 96)
    print("%d passed, %d failed" % (len(PASS), len(FAIL)))
    for desc, evidence in FAIL:
        print("  FAIL %s -- %s" % (desc, evidence))
    print("ALL PASS" if not FAIL else "FAILURES ABOVE")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
