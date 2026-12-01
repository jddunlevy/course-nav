"""The depth-study plan: what a student intends to count, and against what.

Two targets, both in HOURS:

    upper division   15 hours, from courses numbered 300-499
    lower division   18-24 hours, from courses numbered 100-299

The lower target is a range, and the range is the point: 18 satisfies it and
24 is the ceiling on what can count, so a plan can be both complete and over.
A single number could not say that, which is why `progress()` returns `done`,
`over` and `remaining` separately rather than one percentage.

Nothing here reads or writes the database, so the rules can be tested without
one. db.py persists; app.py routes; this module decides.
"""

import re

# A Banner subject is two to four letters (CS, GEO, MATH). Course numbers in
# this catalogue are always exactly three digits.
SUBJECT_RE = re.compile(r"^[A-Za-z]{2,4}$")
NUMBER_RE = re.compile(r"^[0-9]{3}$")

UPPER_TARGET = 15
LOWER_MIN = 18
LOWER_MAX = 24

# Hours a single course can plausibly carry. The ceiling is a typo guard, not
# a rule from the checklist: 12 is already far outside anything in the term.
MIN_CREDITS = 0.5
MAX_CREDITS = 12


def division_of(course_number):
    """'lower' for 100-299, 'upper' for 300-499, None for anything else.

    The sole authority on which bucket a course falls in. Both the validator
    and the progress totals call it, so a number can never be counted toward
    one target and displayed under the other.
    """
    try:
        n = int(course_number)
    except (TypeError, ValueError):
        return None
    if 100 <= n <= 299:
        return "lower"
    if 300 <= n <= 499:
        return "upper"
    return None


def parse_entry(subject, course_number, title=None, hours=None,
                catalog_hours=None):
    """Validate one typed entry. Returns (entry, error); exactly one is None.

    `catalog_hours` is what the catalogue says this course is worth, or None
    when the course is not in it. Typed hours win over it: the student is
    entering a plan, and they may be looking at a different catalog year than
    the single term loaded here. The catalogue only fills the gap when they
    leave the field empty.

    Unlike the sign-in form, every message here names exactly what is wrong.
    There is nothing to disclose -- a plan is the student's own -- and a form
    that will not say which of four fields it rejected is unusable.
    """
    subject = (subject or "").strip()
    course_number = (course_number or "").strip()
    title = (title or "").strip()

    if not subject:
        return None, "Enter a subject prefix, for example GEO."
    if not SUBJECT_RE.match(subject):
        return None, ("A subject prefix is two to four letters, for example "
                      "GEO. Got “%s”." % subject)
    if not course_number:
        return None, "Enter a three-digit course number, for example 101."
    if not NUMBER_RE.match(course_number):
        return None, ("A course number is exactly three digits, for example "
                      "101. Got “%s”." % course_number)

    division = division_of(course_number)
    if division is None:
        return None, ("A depth study counts courses numbered 100-499. "
                      "%s is outside that range." % course_number)

    credits, source, error = _resolve_hours(hours, catalog_hours, subject,
                                            course_number)
    if error:
        return None, error

    return {
        "subject": subject.upper(),
        "course_number": course_number,
        "title": title or None,
        "credits": credits,
        "division": division,
        "hours_source": source,
    }, None


def _resolve_hours(hours, catalog_hours, subject, course_number):
    """(credits, source, error). Typed hours first, catalogue second."""
    typed = (hours or "").strip() if isinstance(hours, str) else hours

    if typed in (None, ""):
        # An out-of-range catalogue value is treated as no value at all. The
        # alternative is accepting a number the same function would reject
        # from a student, which is how a course ends up in the plan counting
        # for zero hours.
        if catalog_hours is None or not (MIN_CREDITS <= float(catalog_hours)
                                         <= MAX_CREDITS):
            return None, None, (
                "The catalogue does not give usable hours for %s %s. "
                "Enter the hours it is worth."
                % (subject.upper(), course_number))
        return float(catalog_hours), "catalog", None

    try:
        credits = float(typed)
    except (TypeError, ValueError):
        return None, None, ("Hours must be a number, for example 3. "
                            "Got “%s”." % typed)
    if not (MIN_CREDITS <= credits <= MAX_CREDITS):
        return None, None, ("Hours must be between %g and %g. Got %g."
                            % (MIN_CREDITS, MAX_CREDITS, credits))
    return credits, "student", None


def progress(rows):
    """Totals for both halves of the plan.

    `rows` is any iterable of mappings with `course_number` and `credits` --
    database rows or plain dicts, since the rules do not care which.
    """
    return {
        "upper": _half([r for r in rows
                        if division_of(r["course_number"]) == "upper"],
                       UPPER_TARGET, UPPER_TARGET),
        "lower": _half([r for r in rows
                        if division_of(r["course_number"]) == "lower"],
                       LOWER_MIN, LOWER_MAX),
    }


def _half(rows, minimum, maximum):
    done = sum(float(r["credits"]) for r in rows)
    return {
        "rows": rows,
        "done": done,
        "minimum": minimum,
        "maximum": maximum,
        # Satisfied at the MINIMUM, per the range rule. A plan sitting at 19
        # lower-division hours is complete, not 5 short of 24.
        "satisfied": done >= minimum,
        "remaining": max(0, minimum - done),
        # Over the ceiling is a real state and gets said out loud: those hours
        # are planned but cannot all count.
        "over": max(0, done - maximum),
        "range_label": ("%g" % minimum if minimum == maximum
                        else "%g–%g" % (minimum, maximum)),
    }
