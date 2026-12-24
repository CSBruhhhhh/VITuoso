"""Does Sigma work? Hide each past class, predict it from the others, and measure the error.

Run it with: python backtest.py

Sigma is compared with two simpler guesses:
  course average:  every faculty gets the average of the whole course
  faculty average: only the faculty's own past classes, however few there are

IMPORTANT: the classes are SIMULATED, and the simulation gives every faculty a habit,
which is exactly what Sigma looks for. So this shows that the maths does its job when
faculty have habits. It does not show how accurate Sigma would be at VIT.
"""

from statistics import fmean

import seed
from app import db as database
from app.kernel import grading
from app.parts import sigma

# The cutoffs that move with the class. E is almost always 50, and S is rarely below 90, so
# including them would make every method look better than it is.
GRADES = ["A", "B", "C", "D"]
METHODS = ["sigma", "course average", "faculty average"]


def simple_guess(rows):
    """Return the cutoffs you get by just averaging some past classes."""
    return grading.cutoffs(
        fmean(row["mean"] for row in rows),
        fmean(row["sd"] for row in rows),
        round(fmean(row["n"] for row in rows)),
    )


def cutoff_error(guess, truth):
    """Return how many marks a guess is off, averaged over the grades."""
    return fmean(abs(guess[grade] - truth[grade]) for grade in GRADES)


def backtest(rows):
    """Hide each class of one course in turn. Return one result per hidden class.

    Marking style reports are left out: the simulated ones were written to match the
    simulated classes, so using them would be cheating.
    """
    results = []
    for hidden in rows:
        others = [row for row in rows if row["id"] != hidden["id"]]
        own = [row for row in others if row["faculty_id"] == hidden["faculty_id"]]
        if not others:
            continue
        truth = grading.cutoffs(hidden["mean"], hidden["sd"], hidden["n"])
        prediction = sigma.predict(others, own)
        middle = {grade: band["mid"] for grade, band in prediction["cutoffs"].items()}
        results.append({
            "own_classes": len(own),
            "sigma": cutoff_error(middle, truth),
            "course average": cutoff_error(simple_guess(others), truth),
            # With no classes of their own, the course average is all there is.
            "faculty average": cutoff_error(simple_guess(own or others), truth),
            "in_range": prediction["mean"]["low"] <= hidden["mean"] <= prediction["mean"]["high"],
        })
    return results


def backtest_database(random_seed=seed.RANDOM_SEED):
    """Fill a temporary database with simulated classes and backtest every course."""
    db = database.connect(":memory:")
    seed.fill(db, random_seed)
    results = []
    for course in database.get_courses(db):
        results += backtest(database.get_class_stats(db, course["code"]))
    db.close()
    return results


def summarise(results):
    """Return the average error of each method, and how often the range was right."""
    summary = {method: fmean(result[method] for result in results) for method in METHODS}
    summary["in_range"] = fmean(result["in_range"] for result in results)
    return summary


def print_table(title, results):
    """Print one line per group: all classes, then by how much history the faculty has."""
    print(f"\n{title}")
    print(f"{'':32}{'classes':>8}{'sigma':>8}{'course avg':>12}{'faculty avg':>13}")
    groups = [
        ("all", lambda k: True),
        ("faculty's first class", lambda k: k == 0),
        ("1 other class by the faculty", lambda k: k == 1),
        ("2 or 3 others", lambda k: 2 <= k <= 3),
        ("4 or more others", lambda k: k >= 4),
    ]
    for name, belongs in groups:
        group = [result for result in results if belongs(result["own_classes"])]
        if group:
            s = summarise(group)
            print(f"{name:32}{len(group):>8}{s['sigma']:>8.2f}{s['course average']:>12.2f}"
                  f"{s['faculty average']:>13.2f}")


if __name__ == "__main__":
    print("Average cutoff error in marks (A to D), on SIMULATED classes. Smaller is better.")
    demo = backtest_database()
    print_table("The demo data", demo)

    # One set of random numbers could be lucky, so repeat it with 30 others.
    many = []
    for number in range(1, 31):
        many += backtest_database(random_seed=number)
    print_table("30 other simulated data sets", many)
    print(f"\nThe class average was inside Sigma's 90% range "
          f"{summarise(many)['in_range']:.0%} of the time.")
