"""Course Navigator -- Flask prototype.

Two roles, student and advisor (D-20, D-25). Signing in takes a credential
(D-33, Story 1.5): the role picker that stood in for authentication is gone, and
every route but the sign-in page requires a session. AR16 is reversed.

    python app.py      ->  http://127.0.0.1:5000
"""

import os
import re
from urllib.parse import urlsplit

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   url_for)

import auth
import config
import db
import plan
import rank
import rank_llm

TERM = os.environ.get("NAVIGATOR_TERM", "202710")
TERM_LABEL = "Spring 2027"

# auto -- use the LLM reranker when a credential is present, else TF-IDF.
# tfidf / llm force one. The fallback is deliberate: a graded demo must not
# depend on a network round trip.
RANKER = os.environ.get("NAVIGATOR_RANKER", "auto")

# How many rows per group the page shows. It lives here and not in rank.py on
# purpose: grouping has to be uncapped so the stage-2 pool is drawn before any
# display cut, so this cap is applied to what comes BACK from the reranker.
DISPLAY_LIMIT = 40

# The phrase box's placeholder is the student's three most recent searches.
# These stand in before they have made any -- three plausible depth studies,
# chosen to show the SHAPE of a phrase (a subject area in plain words) rather
# than to suggest what to study. D-17 is why they are examples and not
# autocomplete: students cannot describe what fits, and a dropdown of real
# vocabulary would put words in their mouth. A greyed example does not.
DEFAULT_PHRASES = ("environmental policy", "cognitive science", "urban planning")

# One recent phrase can be a 120-character depth-study label (the requirement
# links search it), and three of those make an unreadable placeholder.
PLACEHOLDER_PHRASE_MAX = 32


def same_site_path(value):
    """`value` if it is a safe same-site path to redirect to, else None.

    Both `next` (sign-in) and `back` (the plan forms) are attacker-supplied and
    both end up in a Location header, so both come through here.

    This used to be `v.startswith("/") and not v.startswith("//")`, and a prefix
    test is not enough. Two strings passed it and still left the origin:

      /<TAB>/example.com   second character is not "/", so the guard passed --
                           and then redirect() strips the tab per the URL spec
                           and emits `Location: //example.com`, protocol-relative
                           and unambiguously off-site.
      /\\example.com        emitted verbatim; browsers normalise the backslash
                           to a slash and resolve it to https://example.com.

    A third, /<CR>/example.com, reached Werkzeug and raised ValueError("Header
    values must not contain newline characters") -- an unhandled 500 on
    /signin, reachable with no session at all.

    So: strip the characters a URL parser would strip BEFORE deciding, reject
    anything with a scheme or a host, reject backslashes outright (no legitimate
    path here contains one), and require a single leading slash.
    """
    if not value:
        return None
    # Tab, LF and CR are removed from URLs by the WHATWG parser wherever they
    # appear, so the guard has to judge the string the browser will see.
    cleaned = value.translate({0x09: None, 0x0A: None, 0x0D: None})
    if cleaned != value or "\\" in cleaned:
        return None
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in cleaned):
        return None
    parts = urlsplit(cleaned)
    if parts.scheme or parts.netloc:
        return None
    if not cleaned.startswith("/") or cleaned.startswith("//"):
        return None
    return cleaned


# The record routes, as (pattern, how to check it). Only these are worth
# landing on after sign-in; `next` pointing anywhere else is dropped rather
# than followed, so this list does not have to stay exhaustive to be safe.
_STUDENT_PATH = re.compile(r"^/student/(\d+)/?$")
_ADVISOR_PATH = re.compile(r"^/advisor/(\d+)/?$")
_ACTING_PATH = re.compile(r"^/advisor/(\d+)/student/(\d+)/?$")


def may_land_on(user, target):
    """True when `user` may actually see the page `next` names.

    Authorisation itself still lives on the routes -- this does not grant
    anything, it only avoids redirecting someone into a refusal they cannot act
    on. The query string is ignored: it carries search controls, never
    authority (Story 1.6).
    """
    path = urlsplit(target).path
    if path == "/":
        return True
    conn = db.connect()
    try:
        m = _STUDENT_PATH.match(path)
        if m:
            return auth.may_view_student(conn, user, int(m.group(1)))
        m = _ADVISOR_PATH.match(path)
        if m:
            return auth.may_view_advisor(user, int(m.group(1)))
        m = _ACTING_PATH.match(path)
        if m:
            return (auth.may_view_advisor(user, int(m.group(1)))
                    and auth.may_view_student(conn, user, int(m.group(2))))
    finally:
        conn.close()
    return False


def phrase_placeholder(recent):
    phrases = [r["phrase"] for r in recent][:3] or list(DEFAULT_PHRASES)
    return "e.g. " + ", ".join(
        p if len(p) <= PLACEHOLDER_PHRASE_MAX
        else p[:PLACEHOLDER_PHRASE_MAX - 1].rstrip() + "…"
        for p in phrases)

app = Flask(__name__)
# Read at import, not lazily: a missing or default secret must stop the process
# rather than surface later as a forgeable session (Story 1.5, AC 5). config
# raises MissingSecret, a SystemExit, with instructions for generating one.
app.secret_key = config.secret_key()

# Everything else requires a session. `static` is exempt or the sign-in page
# renders unstyled; `signin` is exempt or there is no way in.
PUBLIC_ENDPOINTS = {"static", "signin"}

# The plan table is added to an existing database here rather than by a
# rebuild -- see db.PLANNED_COURSE_DDL. Once, at import, not per request.
with db.connect() as _conn:
    db.ensure_plan_table(_conn)
_conn.close()

_index = None


@app.before_request
def require_sign_in():
    """Serve the sign-in page for any unauthenticated request (AC 1).

    Served, not redirected: the criterion says the sign-in page is served, and
    keeping the requested URL lets `next` return the user where they were going
    after they sign in. The response carries no student or advisor data at all.
    """
    if request.endpoint in PUBLIC_ENDPOINTS:
        return None
    conn = db.connect()
    try:
        user = auth.current_user(conn)
    finally:
        conn.close()
    if user is None:
        return render_template(
            "signin.html", term_label=TERM_LABEL, signed_out=None,
            next_url=request.full_path if request.query_string else request.path), 401
    g.user = user
    return None


@app.template_global()
def url_with(**changes):
    """This same page with some query parameters changed, added or dropped.

    A parameter set to None is removed. Everything else in the URL -- the
    route's own arguments and every other search control -- is carried through
    untouched, which is the point: a link that changes the display cap must not
    silently drop the phrase or the requirement filter the way the old "Show
    every result" link did.
    """
    args = dict(request.args.to_dict(), **changes)
    args = {k: v for k, v in args.items() if v is not None}
    return url_for(request.endpoint, **dict(request.view_args or {}, **args))


@app.context_processor
def inject_signed_in_user():
    """The header names the signed-in user on every page (AC 4, UX-DR5)."""
    return {"signed_in_user": getattr(g, "user", None)}


@app.after_request
def never_cache_private_pages(response):
    """No signed-in page may sit in the browser cache (Story 1.7, AC 2).

    Clearing the session only stops the SERVER answering. The threat this story
    names is a shared advising-office machine, and a cached page is served by
    the browser itself -- the next person presses Back and reads the record
    without a request ever reaching Flask. `/static` is left cacheable: the
    stylesheet is not private.
    """
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
        response.headers["Pragma"] = "no-cache"
    return response


@app.errorhandler(404)
@app.errorhandler(405)
def refusal(error):
    """The branded page for a refusal (Story 1.6).

    404 is not an edge case here, it is the authorisation model: a request for
    a record you may not see is answered exactly like a request for one that
    does not exist, so that a refusal cannot be used to discover who exists.
    That makes this the most-reached page in the whole scoping design, and
    until now it was Werkzeug's stock white Times page -- no stylesheet, no
    chrome, no mention of the product, no way back, and no sign that the
    session was still live. It is. An advisor who mis-clicked read it as a
    crash or a logout.

    Deliberately says the same thing for "not yours" and "not there", because
    distinguishing them is the leak. `signed_in_user` comes from the context
    processor, so the page can offer the way back without asserting anything
    about the record that was asked for.
    """
    code = getattr(error, "code", 404)
    return render_template("error.html", code=code,
                           term_label=TERM_LABEL), code


@app.errorhandler(500)
def server_error(error):
    """Same page for an unhandled exception, so a crash is not a blank screen.

    debug=False since Story 1.5, so there is no traceback on screen either way;
    without this there was no styling either. The traceback still goes to the
    log via Flask's own logger.
    """
    return render_template("error.html", code=500,
                           term_label=TERM_LABEL), 500


@app.route("/signout", methods=["POST"])
def signout():
    """End the session (Story 1.7).

    POST only. A GET sign-out fires from anything that fetches a URL -- a
    prefetching browser, an `<img src="/signout">` on any page the user
    visits -- which logs people out at a distance.

    Redirects to a BARE /signin with no `next`. Carrying `next` would send the
    next person who signs in straight back into the previous user's acting-as
    view, which is exactly what AC 3 forbids.
    """
    auth.logout()
    return redirect(url_for("signin", signed_out=1))


@app.route("/signin", methods=["GET", "POST"])
def signin():
    error = None
    next_url = request.values.get("next") or ""
    if request.method == "POST":
        conn = db.connect()
        try:
            user = auth.authenticate(conn, request.form.get("username"),
                                     request.form.get("password"))
        finally:
            conn.close()
        if user is not None:
            auth.login(user)
            # Same-site AND viewable. Same-site alone sent a correct sign-in
            # straight into abort(404): a student following a link to a record
            # she may not see typed the right password and landed on a blank
            # error page, still signed in, with the only words on screen telling
            # her to check her spelling. `next` is a convenience, so when it
            # does not lead anywhere this user may go, it is dropped silently
            # and they land on their own page -- which is where they would have
            # arrived had the link never carried one.
            target = same_site_path(next_url)
            if target and may_land_on(user, target):
                return redirect(target)
            endpoint, kwargs = auth.home_endpoint_for(user)
            return redirect(url_for(endpoint, **kwargs))
        # AC 3: one message for both halves. Saying which was wrong turns the
        # form into a way to find out which usernames exist.
        error = "Sign-in failed. Check your username and password."
    return render_template("signin.html", error=error, next_url=next_url,
                           signed_out=request.args.get("signed_out"),
                           term_label=TERM_LABEL)


def get_index():
    """TF-IDF index over the term's offerings. Built once, reused."""
    global _index
    if _index is None:
        conn = db.connect()
        offerings = db.offerings_for_term(conn, TERM)
        conn.close()
        _index = rank.Index(offerings)
        app.logger.info("indexed %d offerings for %s", len(offerings), TERM)
    return _index


@app.route("/")
def home():
    """Open the signed-in user's own view (AC 2).

    This used to list every `app_user` for the caller to pick from. D-33 removed
    the picker outright rather than keeping it as a bypass: a public list of who
    exists, each name a working link into their record, was the thing the
    credential is for. `base.html` still links here, so the endpoint stays.
    """
    endpoint, kwargs = auth.home_endpoint_for(g.user)
    return redirect(url_for(endpoint, **kwargs))


@app.route("/student/<int:student_id>")
def student_view(student_id):
    # Story 1.6: the student, or their advisor of record (D-25). The refusal is
    # abort(404) and not 403 on purpose -- see the note on _results_page.
    if not auth.current_may_view_student(student_id):
        abort(404)
    # WHO is looking, not which URL they used. An advisor reaching an advisee
    # through this route rather than /advisor/<id>/student/<id> saw the
    # student's own view: no acting-as strip, no link back to the advisee
    # list, and a header reading "Rosa Delgado - student" next to "Signed in
    # as Dana Whitfield ADVISOR". Because the acting-as treatment on the other
    # URL is unmistakable, its absence here did not read as "you have left the
    # advisor view"; it read as an ordinary page. Both routes stay (1.6 and
    # test_scoping expect 200 on each), but they now render the same truth.
    if g.user["role"] == "advisor":
        return _results_page(student_id, viewer_role="advisor",
                             advisor_id=g.user["advisor_id"])
    return _results_page(student_id, viewer_role="student")


@app.route("/advisor/<int:advisor_id>")
def advisor_view(advisor_id):
    # Story 1.6, AC 4: a student requesting an advisor route gets the same
    # response as a request for an advisor who does not exist.
    if not auth.may_view_advisor(g.user, advisor_id):
        abort(404)
    conn = db.connect()
    advisor = conn.execute("SELECT * FROM advisor WHERE advisor_id = ?",
                           (advisor_id,)).fetchone()
    if not advisor:
        abort(404)
    # Story 7.6: the name query lives in the query string (UX-DR22), so an
    # advisor can copy the URL and reopen the same result. Narrowing happens in
    # the SQL below, before the outstanding_buckets loop -- that loop costs ten
    # queries per advisee, and AC 6 is that non-matching advisees never pay it.
    query = (request.args.get("q") or "").strip()
    rows = db.advisees(conn, advisor_id, query)
    summary = []
    for s in rows:
        outstanding = db.outstanding_buckets(conn, s["student_id"])
        summary.append({
            "student": s,
            "open_count": sum(1 for r in outstanding if not r["satisfied"]),
            # name AND code: the name is displayed, the code is what the link
            # to that requirement's own search carries.
            "open_reqs": [{"name": r["name"], "code": r["code"]}
                          for r in outstanding if not r["satisfied"]],
        })
    conn.close()
    return render_template("advisor.html", advisor=advisor, summary=summary,
                           query=query, term_label=TERM_LABEL)


@app.route("/advisor/<int:advisor_id>/student/<int:student_id>")
def advisor_student_view(advisor_id, student_id):
    # BOTH ids are attacker-controlled and both are checked. Checking only the
    # advisor half would let any advisor read any student by putting their own
    # id in the first segment; checking only the advisee half would let them
    # name someone else in it.
    if not (auth.may_view_advisor(g.user, advisor_id)
            and auth.current_may_view_student(student_id)):
        abort(404)
    return _results_page(student_id, viewer_role="advisor", advisor_id=advisor_id)


# ---------------------------------------------------------------------------
# Depth-study plan
# ---------------------------------------------------------------------------
#
# Both routes are POST. They change a record, and a GET that writes fires from
# a prefetch or an <img src>, exactly as Story 1.7 argued for sign-out.
#
# Authorisation is the same `current_may_view_student` the read routes use, so
# an advisor of record can edit a plan while acting for their advisee (FR29)
# and nobody else can. abort(404) rather than 403, matching Story 1.6: a 403
# would confirm the student exists.


def _plan_return(student_id):
    """Back to the page the form was posted from.

    `back` is honoured only when it is a same-site relative path -- the same
    rule the sign-in `next` field follows, and for the same reason: without
    it the field is an open redirect. See same_site_path() for why a prefix
    test was not enough. Falls back to the student's own view, which is where
    a student posting from their own page would land anyway.
    """
    back = same_site_path(request.form.get("back") or "")
    if back:
        return redirect(back)
    return redirect(url_for("student_view", student_id=student_id))


# The working depth-study label is editable by the student and by their
# advisor of record -- the same pair the plan routes allow, because deciding a
# depth study is the conversation those two have. It is free text by design
# (D-22): there is no controlled vocabulary to pick from, and ranking reads
# the typed phrase rather than this label, so a wrong value here misleads a
# reader but cannot corrupt a result.
DEPTH_STUDY_MAX = 120


@app.route("/student/<int:student_id>/depth-study", methods=["POST"])
def depth_study_edit(student_id):
    if not auth.current_may_view_student(student_id):
        abort(404)
    label = (request.form.get("depth_study_label") or "").strip()
    if len(label) > DEPTH_STUDY_MAX:
        flash("A working depth study is at most %d characters. That one is %d."
              % (DEPTH_STUDY_MAX, len(label)), "depth")
        return _plan_return(student_id)
    conn = db.connect()
    try:
        db.set_depth_study(conn, student_id, label)
    finally:
        conn.close()
    return _plan_return(student_id)


@app.route("/student/<int:student_id>/plan", methods=["POST"])
def plan_add(student_id):
    if not auth.current_may_view_student(student_id):
        abort(404)
    # Which box the form was posted from, so an error reopens that box and
    # not the other one. Unknown values fall back to the section-level
    # channel rather than being trusted into a category name.
    box = request.form.get("division")
    if box not in ("upper", "lower"):
        box = None
    channel = "plan:%s" % box if box else "plan"

    conn = db.connect()
    try:
        subject = request.form.get("subject")
        number = request.form.get("course_number")
        # The catalogue is consulted for BOTH hours and title, but it only
        # ever fills a blank: a student planning against a different catalog
        # year must be able to overrule the one term this database holds.
        catalog = None
        if subject and number:
            catalog = db.catalog_course(conn, subject.strip(), number.strip())
        entry, error = plan.parse_entry(
            subject, number, request.form.get("title"),
            request.form.get("hours"),
            catalog_hours=catalog["credits"] if catalog else None)
        if error:
            flash(error, channel)
            return _plan_return(student_id)
        # The form lives inside one of the two boxes, so it is making a claim
        # about what goes in it. Filing a 100-level course under the Upper
        # division box would be silently correct -- the division is derived
        # from the number either way -- and silently not what was asked for.
        if box and entry["division"] != box:
            flash("%s %s is a %s-division course. Add it from the %s division "
                  "box." % (entry["subject"], entry["course_number"],
                            entry["division"], entry["division"]), channel)
            return _plan_return(student_id)
        if not entry["title"] and catalog:
            entry["title"] = catalog["title"]
        _, error = db.add_planned_course(conn, student_id, entry)
        if error:
            flash(error, channel)
    finally:
        conn.close()
    return _plan_return(student_id)


@app.route("/student/<int:student_id>/plan/<int:plan_id>/delete",
           methods=["POST"])
def plan_delete(student_id, plan_id):
    if not auth.current_may_view_student(student_id):
        abort(404)
    conn = db.connect()
    try:
        # A plan_id that is not this student's deletes nothing and says so,
        # rather than reporting a success that did not happen.
        if not db.delete_planned_course(conn, student_id, plan_id):
            flash("That course is not in the plan.", "plan")
    finally:
        conn.close()
    return _plan_return(student_id)


def _results_page(student_id, viewer_role, advisor_id=None):
    conn = db.connect()
    student = db.get_student(conn, student_id)
    if not student:
        abort(404)

    outstanding = db.outstanding_buckets(conn, student_id)
    numeric = db.numeric_progress(conn, student_id)
    # D-22: read and displayed, never fed to ranking or requirement closure.
    planned = db.planned_courses(conn, student_id)
    plan_progress = plan.progress(planned)
    phrase = (request.args.get("q") or "").strip()
    show_all = request.args.get("show") == "all"
    # ?req=<requirement code> narrows every list to the courses that close that
    # one requirement. Validated against THIS student's outstanding set rather
    # than trusted: an unknown or already-satisfied code filters nothing, and
    # `req` is None in the template so the page does not claim it did.
    req_code = (request.args.get("req") or "").strip()
    req = next((r for r in outstanding
                if r["code"] == req_code and not r["satisfied"]), None)
    # A code that named nothing open. The filter is correctly ignored, but the
    # page used to ignore it in silence, so a bookmark saved against a
    # requirement since completed reopened looking like a working filter over
    # a set it was no longer narrowing. Say so instead.
    req_unknown = bool(req_code) and req is None

    groups = rank.group_results([])
    matched = True
    n_req_hidden = 0
    meta = {"ranker": "tfidf"}
    # A bare ?req= with no phrase is a real request and now answered: every
    # course offered this term that closes that one requirement. It is what the
    # requirement links lead to for a student with no depth study recorded --
    # previously those links were not links at all, so a freshman had five
    # requirement names on screen and no way to ask what closes any of them.
    #
    # rank() takes the empty phrase without special-casing: similarity() of no
    # tokens is zero for every offering, so `score` collapses to bucket_score
    # alone, the courses that close nothing drop out at `if score <= 0`, and
    # every surviving row sits below RELEVANCE_FLOOR. The ranked set is
    # therefore empty by construction and the browse list is the whole answer,
    # which is exactly what the page says it is showing.
    if phrase or req:
        idx = get_index()
        results = rank.rank(idx, outstanding, phrase)
        # What the PHRASE found, before any screen narrows it. `matched` is
        # computed from this and not from the filtered set: measured after the
        # screens, a filter that emptied the results was reported as the phrase
        # having failed, so clicking a requirement could answer "Nothing
        # offered this term fits 'Cognitive Science'" one click after the same
        # phrase returned 58 courses. Those 58 still fit; none of them closed
        # that one requirement, which is a different sentence and now a
        # different message (see `narrowed_to_none` below).
        matched = any(r["relevance_score"] >= rank.RELEVANCE_FLOOR
                      for r in results)

        # The requirement screen runs before grouping and before the cap.
        # Screening after the cap would hide rows the page had already counted,
        # so the stated totals would describe a different set than the one on
        # screen -- the D-21 failure mode.
        if req:
            results, n_req_hidden = rank.filter_requirement(results, req["code"])
        # Inside one requirement every row closes the same thing, so the
        # closure sort key is dead weight and relevance is the only ordering
        # left that means anything. That is what the link promises.
        groups = rank.group_results(results, order_by_relevance=bool(req))

        use_llm = RANKER == "llm" or (RANKER == "auto" and rank_llm.available())
        if use_llm and groups["relevant"]:
            try:
                groups, meta = rank_llm.rerank_groups(groups, phrase, outstanding)
            except Exception as e:
                # Never let the ranker take the page down. TF-IDF order stands,
                # and because rerank_groups() does not mutate its argument the
                # grouping here is still the full deterministic one.
                app.logger.warning("LLM rerank failed, using TF-IDF: %s", e)
                meta = {"ranker": "tfidf", "fallback_from": "llm",
                        "error": type(e).__name__}

        # Cap for DISPLAY only, and only now -- after stage 2 has chosen from
        # the whole pool. counts stay pre-cap so the page can say how many
        # exist, not just how many it is showing.
        #
        # The uncertain-and-closing rows are selected BEFORE the cap and placed
        # at the head of the set. rank.py forces their relevance to 0, which
        # sorts them last inside every bucket tier -- for student 2 / "climate
        # policy" they sit at positions 161, 162, 317-319, 406, 414 and 423 of
        # 480, so a straight [:40] deleted all eight.
        #
        # They are no longer LISTED: the template drops them from the browse
        # list. The hoist stays because `requirement_only` is also what
        # save_search() persists, and dropping it here would silently stop
        # recording them. Whether not listing them is consistent with D-21
        # ("shown, never hidden") is an open question, not a settled one.
        uncertain = [r for r in groups["requirement_only"]
                     if r["flag"] == "topic_uncertain"]
        browse = [r for r in groups["requirement_only"]
                  if r["flag"] != "topic_uncertain"]
        # `browse` is counted pre-cap: it is `requirement_only` minus the
        # uncertain rows, which is the set the collapsed list's "N of M"
        # measures against now that the uncertain rows are not listed.
        counts = dict(groups["counts"], browse=len(browse))
        # ?show=all lifts the cap. Without it the cap was a dead end rather
        # than a summary: "showing 40 of 65" with no pagination and no link
        # meant 25 courses closing the student's only open requirement could
        # not be reached from the page at all, and the single link offered
        # dropped the requirement filter instead of extending the list. The
        # cap stays the default because the full set is long, not because the
        # rest should be unreachable.
        limit = None if show_all else DISPLAY_LIMIT
        groups = dict(groups, counts=counts,
                      relevant=groups["relevant"][:limit],
                      requirement_only=(uncertain[:limit] + browse[:limit]))
        # Group 2 is a badged view of the DISPLAYED group 1, so it is derived
        # from the capped list and can never hold a row group 1 does not show.
        groups["both"] = [r for r in groups["relevant"] if r["bucket_score"] > 0]

        # FR15 (D-17) is decided ABOVE, on the unfiltered results, and
        # deliberately not here. Measured at this point it answered a
        # different question -- "is anything left after the screens" -- and
        # reported a filter emptying the set as the student's words having
        # failed. `narrowed_to_none`, passed to the template below, is the
        # one that belongs at this point in the pipeline.
        #
        # (The old phrase_matched() could not express FR15 at all:
        # normalisation divides by the term's own maximum, so the normalised
        # max is always exactly 1.0 whenever any raw cosine is nonzero.)

        # Story 1.6, AC 6: the actor is whoever is signed in. This used to be a
        # SELECT for the app_user owning the id in the PATH, which answers "who
        # is this page about" rather than "who asked for it" -- identity by
        # assertion. The two coincide except in the one case the audit trail
        # most needs right: an advisor searching on a student's behalf (FR29).
        # Only a typed phrase is a search. A bare ?req= is the student opening
        # a requirement to see what closes it, and recording it as a search
        # would put an empty phrase into the recent-phrase list and into the
        # audit trail as though they had asked for nothing.
        if phrase:
            db.save_search(conn, student_id, g.user["user_id"], TERM, phrase,
                           groups)

    # One row per phrase: the requirement links all search the same
    # depth-study words, so without the grouping this is five copies of one
    # phrase. MAX(request_id) keeps the ordering on recency rather than on
    # created_at, whose one-second resolution ties within a page load.
    recent = conn.execute("""
        SELECT phrase, MAX(created_at) AS created_at
        FROM search_request WHERE student_id = ?
        GROUP BY phrase ORDER BY MAX(request_id) DESC LIMIT 3
    """, (student_id,)).fetchall()
    conn.close()

    return render_template(
        "results.html", student=student, outstanding=outstanding,
        numeric=numeric, phrase=phrase, groups=groups, counts=groups["counts"],
        plan=plan_progress, planned=planned,
        recent=recent, phrase_placeholder=phrase_placeholder(recent),
        matched=matched, meta=meta, viewer_role=viewer_role, advisor_id=advisor_id,
        term_label=TERM_LABEL,
        req=req, n_req_hidden=n_req_hidden, req_unknown=req_unknown,
        show_all=show_all, display_limit=DISPLAY_LIMIT,
        # True when the phrase DID match but a screen left nothing of it. The
        # page says something different in that case than when the phrase
        # itself found nothing -- see the two callouts in results.html.
        narrowed_to_none=bool(phrase) and bool(req) and matched
        and groups["counts"]["relevant"] == 0)


@app.template_filter("hours")
def hours(value):
    """3.0 -> "3", 4.5 -> "4.5".

    Credits are REAL because half-hour courses exist, but almost every course
    is a whole number and "3.0 hr" reads like a measurement. %g drops the
    trailing zero without rounding the halves away -- which `|round|int`,
    the obvious Jinja spelling, silently does.
    """
    try:
        return "%g" % float(value)
    except (TypeError, ValueError):
        return value


@app.template_filter("meeting")
def meeting(o):
    days = o.get("days") or ""
    if not days and not o.get("begin_time"):
        return "time TBA"
    return "{} {}-{}".format(days or "--", o.get("begin_time") or "?",
                             o.get("end_time") or "?")


if __name__ == "__main__":
    if not os.path.exists(db.DB_PATH):
        raise SystemExit(
            "navigator.db not found. Run:\n"
            "  python ingest.py --reset\n"
            "  python seed.py\n"
            "  python descriptions.py --from-csv")
    # Templates are recompiled when their file changes. Jinja ties auto_reload
    # to `debug` by default, and debug is off below for good reasons -- so a
    # template was compiled once, on its first render, and every edit after
    # that was invisible until the process was restarted. Worse, it was
    # invisible PER TEMPLATE: signin.html had not been rendered yet when an
    # edit landed, so it picked the change up and results.html did not, and
    # the app served a half-updated build that looked like the edit had only
    # partly worked. This is the dev-server entry point, so it is turned on
    # here rather than on `app`: under a real WSGI server the process is
    # restarted on deploy and the stat() per render buys nothing.
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    # debug=False since Story 1.5: the Werkzeug debugger executes arbitrary
    # code through the browser on any traceback, which cannot sit beside a
    # credential store. It was already running with use_reloader=False, because
    # on Python 3.14 the watchdog reloader picks up changes inside the standard
    # library and restarts in a loop, so nothing is lost but the error pages.
    # Neither flag is what reloads templates -- the config line above is.
    app.run(debug=False, port=5000, use_reloader=False)
