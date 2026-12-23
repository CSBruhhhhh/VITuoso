# VITuoso

*Become a VITuoso.*

**Chaitanya Shukla** · Registration number: 26BDS0119

VITuoso predicts VIT grade cutoffs for a course and faculty, and shows how sure it is.

> All class stats and reviews in this project are **simulated**. Faculty appear only as "Faculty A" to "Faculty H".

## The problem

VIT uses relative grading: your grade depends on your class's average and spread, not
just your marks. Every course + slot + faculty is its own class. During FFCS
registration you choose a faculty without knowing how their past classes were graded.
Calculators can work out your grade once you know your class's stats. VITuoso predicts
the cutoffs before that, from past classes.

## What it does

### Sigma: predict the cutoffs
Pick a course and faculty to see a low, middle and high cutoff for each grade. Below it is
the faculty's marking style: lenient, rewards good answers, compares with the best answer,
keeps the average steady, or strict.

![Predicted cutoff ranges for each grade](docs/sigma.png)

### Where do I stand: FAT marks needed
Enter your marks so far to see the FAT mark each grade needs.

![Table of FAT marks needed for each grade](docs/standing.png)

### Courses: difficulty by module
Anonymous reviews give each module a difficulty score, and say whether good notes were
enough. The course score is a weighted average of its modules.

![Module-wise difficulty and weekly hours for each course](docs/courses.png)

## How Sigma works

A faculty with six past classes tells you more than a faculty with one. So Sigma blends
two averages: the faculty's own past classes, and all past classes of the course. The
more classes the faculty has, the more their own history counts. This is called
**empirical-Bayes shrinkage**.

```
w          = k / (k + s2 / tau2)
prediction = w * faculty_average + (1 - w) * course_average
range      = prediction ± 1.645 * sqrt((1 - w) * tau2 + s2)
```

| Symbol | Meaning |
|---|---|
| `k` | how many past classes this faculty has for the course, with older ones counting less |
| `tau2` | how much faculty averages differ from each other |
| `s2` | how much one faculty's classes vary between semesters |
| `w` | trust in the faculty's own history, from 0 to 1 |

Recent semesters count more, because a faculty's marking can change over time. The newest
semester counts as 1, the one before it as 0.9, then 0.81, and so on. Both averages use
these weights.

For example, in the demo data for Object Oriented Programming, a faculty with 1 past
class gets `w = 0.51`, and one with 5 gets `w = 0.81`.

Sigma does this for the class mean and again for the class SD. It then applies VIT's
grading rules to the low, middle and high class mean. The range aims to cover 90% of
likely class means. It does not include the uncertainty in the SD.

The confidence label only counts past classes: 4 or more is high, 2 or 3 is medium, and
0 or 1 is low.

## How module difficulty is weighted

A hard module matters more when it is more likely to cost you marks.

| Module | Usually tested in | Weight |
|---|---|---|
| 1 | CAT-1 and FAT | 1.0 |
| 2 | either CAT, and FAT | halfway between Modules 1 and 3 |
| 3 | CAT-2 and FAT | 0.8 if notes were enough, up to 1.1 if they were not |
| 4 | usually CAT-2, and FAT | halfway between Modules 3 and 5 |
| 5 | FAT only | 1.3 |

CAT-2 is usually open book, so good notes can save you from a hard Module 3. If even notes
don't help, it counts slightly more than Module 1, because it comes when events, clubs and
projects pile up.

Modules 4 and 5 count most. You learn them just before the FATs, while every other subject
is finishing too. FATs run in slot order (A1, A2, B1, B2 and so on), so an early slot leaves
less time to catch up. Choosing your slot adds up to 0.5 to Module 5's difficulty and 0.25 to
Module 4's: the full amount for A1, down to nothing for G2.

These numbers are choices based on experience, not measured values.

## How marking style is decided

Students report how a faculty marks. A style is shown only with at least 5 reports and more
than half agreeing. It describes marking, not teaching, and does not change Sigma's numbers:
lenient or strict marking already shows up in the class averages Sigma learns from.

## Grading rules used

These come from VIT's
[FFCS Academic Regulations 5.0](https://vit.ac.in/sites/default/files/academic/FFCS-Academic-Regulations-5.0.pdf),
sections 9.1, 9.4, 9.5 and 9.7.

| Grade | Minimum total |
|---|---|
| S | mean + 1.5 SD, and at least 90 |
| A | mean + 0.5 SD |
| B | mean − 0.5 SD |
| C | mean − 1 SD |
| D | mean − 1.5 SD |
| E (pass) | 50, or mean − 2 SD if that is lower |

- If nobody reaches the S line, S goes to the top 3 students or top 5%, whichever is
  more, if they have at least 80.
- Totals are rounded up. Cutoffs are rounded to the nearest whole number.
- Classes of 10 or fewer use fixed cutoffs: 90, 80, 70, 60, 55 and 50.
- Theory and lab are combined by credits. A course with 3 theory credits and 1 lab credit
  counts 75% theory and 25% lab, while OOP has 2 of each, so it counts 50/50. The credits
  come from VIT's [2026–27 CSE curriculum](https://vit.ac.in/wp-content/uploads/2026/08/BAI-2026-2027.pdf).
- Passing also needs 40 in the FAT, and 50 in the lab if there is one.

## How it is built

![Browser to FastAPI routers to the kernel and its four parts, with SQLite connected only to the routers](docs/architecture.png)

- **Kernel** (`app/kernel/`): the grading rules, and the place where features plug in.
- **Parts** (`app/parts/`): Sigma, standing, difficulty and marking style. They never
  import each other.
- **Routers** (`app/routers/`): check the input, read the database and run a part.

The kernel and parts never touch the database, so the maths can be tested on its own.

**Tech:** Python, FastAPI, Pydantic, SQLite (`sqlite3`, no ORM), Jinja2, HTMX, pytest.

## Run it

You need Python 3.11 or newer.

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python seed.py
uvicorn app.main:app --reload
```

On macOS or Linux, use `source venv/bin/activate` for the second line.

Then open http://localhost:8000 for the app, or http://localhost:8000/docs for the API.
Run the tests with `pytest`. Running `seed.py` again resets the demo data.

## From v1 to v2

My first big build was the Mega Freshers' Guide Portal: mostly front end, AI-assisted,
with Supabase doing the back end. VITuoso starts from the other side, with my own
database, API and calculations first and the page last.

## Limitations

- The data is simulated, so the predictions say nothing about real faculty.
- Only class averages are known, so the app assumes marks follow a bell curve. It has to
  estimate the top scores, which affects the S cutoff most, especially in small classes.
- With few past classes, the amount of variation is itself a rough estimate.
- Which module is in which exam varies by course and faculty, so the usual pattern is used.
- Nothing stops one person from sending many reviews or reports.
- The 0.9 for older semesters is a choice, not something measured from real classes. In a
  simulation it made almost no difference when marking stayed steady, and cut the error by
  2–4% when marking drifted.

## Privacy

- Only class averages, spreads and sizes are stored. Marks you type in are never saved.
- Reviews and marking reports are anonymous. Marking reports only offer five fixed choices,
  so nobody can write comments about a faculty.
- VITuoso never logs in to VTOP.

## How I used AI

- **Me:** the problem, the idea of a kernel with plug-in parts, and the decisions on the
  grading rules. I checked the totals against my own semester 1 marks and questioned the
  S and pass rules until they matched VIT's regulations. I also noticed that a faculty's
  marking can drift, and chose to count recent semesters more. The marking styles and the
  way modules are weighted were my ideas too.
- **Claude Code:** wrote the back end and tests from a written spec, the final page design,
  and this README.
- **Antigravity:** made the first version of the pages and the architecture diagram.
