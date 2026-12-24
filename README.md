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
Pick a course and faculty to see the class's predicted bell curve, with a low, middle and high
cutoff for each grade. The course and faculty lists can be searched, so "dsa" finds Data
Structures and Algorithms.

![Bell curve with a line at each grade's cutoff, and the likely range for each](docs/sigma.png)

### Where do I stand: FAT marks needed
Enter your marks so far to see the FAT mark each grade needs. Each grade is a piano key: a
longer key means you need more marks.

![Piano keys whose lengths show the FAT mark needed for each grade](docs/standing.png)

### Courses: difficulty by module
Anonymous reviews give each module a difficulty score, and say whether good notes were
enough. The course score is a weighted average of its modules. Each module is a note, and a
higher note is a harder module.

![Five notes per course, one for each module's difficulty](docs/courses.png)

## How Sigma works

A faculty with six past classes tells you more than a faculty with one. So Sigma blends
two averages: the faculty's own past classes, and all past classes of the course. The
more classes the faculty has, the more their own history counts. This is called
**empirical-Bayes shrinkage**.

```
w          = k / (k + s2 / tau2)
prior      = course_average + shift
prediction = w * faculty_average + (1 - w) * prior
range      = prediction ± 1.645 * sqrt((1 - w) * tau2 + s2 + (1 - w) * spread)
```

| Symbol | Meaning |
|---|---|
| `k` | how many past classes this faculty has for the course, with older ones counting less |
| `tau2` | how much faculty averages differ from each other |
| `s2` | how much one faculty's classes vary between semesters |
| `w` | trust in the faculty's own history, from 0 to 1 |
| `shift` | how many marks the faculty's marking style moves the starting guess |
| `spread` | how much the marking-style reports disagree |

Recent semesters count more, because a faculty's marking can change over time. The newest
semester counts as 1, the one before it as 0.9, then 0.81, and so on. Both averages use
these weights.

For example, in the demo data for Object Oriented Programming, a faculty with 1 past
class gets `w = 0.51`, and one with 5 gets `w = 0.81`.

**Marking style is only a starting point.** Students can report how a faculty marks:
lenient, rewards good answers, compares with the best answer, keeps the average steady, or
strict. Only the count of each style is kept. With at least 5 reports for that course and
faculty, the average report moves the starting guess by up to 1.5 marks (`shift`). If reports
disagree, the range gets wider (`spread`). This matters most for a faculty with no past
classes, and fades as `w` grows, because real class averages are better evidence. The style is
never shown in the app: reports can only be sent, through the API.

Sigma does this for the class mean and again for the class SD, where `shift` and `spread` are
0. It then applies VIT's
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

## Assumptions

These numbers were set by hand. They are my own estimates, not measured values, and should be
learned from real data later.

| Assumption | Value | Where |
|---|---|---|
| Marks each marking style adds to the class mean | lenient +1.5, rewards good answers +0.5, compares with the best answer 0, keeps the average steady 0, strict −1.5 | `marking.py` |
| Module weights | Module 1: 1.0, CAT-2 modules: 0.8 to 1.1, Module 5: 1.3 | `difficulty.py` |
| Extra difficulty for an early FAT slot | up to 0.25 for Module 4 and 0.5 for Module 5 | `difficulty.py` |
| Which exams test each module | the table above | `difficulty.py` |
| Pull towards the average difficulty | counts as 5 extra reviews | `difficulty.py` |
| Difficulty before any reviews exist | 3 out of 5 | `routers/reviews.py` |
| Reports needed before a marking style counts | 5 | `marking.py` |
| How much each older semester counts | 0.9 times the next one | `sigma.py` |
| Variance used when there is too little data | 4 | `sigma.py` |
| Smallest class SD and variance allowed | 1 and 0.01 | `sigma.py` |
| Past classes needed for each confidence label | 2 for medium, 4 for high | `sigma.py` |

## How it is built

![Browser to FastAPI routers to the kernel and its three parts, with SQLite connected only to the routers](docs/architecture.png)

- **Kernel** (`app/kernel/`): the grading rules, and the place where features plug in.
- **Parts** (`app/parts/`): Sigma, standing and difficulty. They never call each other.
  `marking.py` is a small helper that only Sigma uses.
- **Routers** (`app/routers/`): check the input, read the database and run a part.

The kernel and parts never touch the database, so the maths can be tested on its own.

The page is made of HTML templates that HTMX updates, plain CSS, and three small JavaScript files
in `app/static/`: the scroll wheel, the tabs, and the "Play the notes" button.

**Tech:** Python, FastAPI, Pydantic, SQLite (`sqlite3`, no ORM), Jinja2, HTMX, pytest.

## Run it

You need Python 3.11 or newer. Download or clone this project, open a terminal inside its
folder (the one with `seed.py` in it), and run these one at a time:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python seed.py
uvicorn app.main:app --reload
```

On macOS or Linux, use `source venv/bin/activate` for the second line. If PowerShell says
that running scripts is disabled, use Command Prompt instead.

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
- Nothing stops one person from sending many reviews or reports. Fake marking reports can move
  a predicted class mean by at most 1.5 marks.
- The 0.9 for older semesters is a choice, not something measured from real classes. In a
  simulation it made almost no difference when marking stayed steady, and cut the error by
  2–4% when marking drifted.

## Future work

- Learn the marking-style shifts (`STYLE_SHIFT`) and the module weights from data. Once real
  class data exists, compare each style's real class means with the course average, and use
  the difference instead of my estimates.

## Privacy

- Only class averages, spreads and sizes are stored. Marks you type in are never saved.
- No individual marking reports are stored, only a tally per course and faculty. Nothing is
  used until at least 5 reports exist, and the tallies are never shown.
- Marking reports only offer five fixed choices, so nobody can write comments about a faculty.
- Module reviews are stored one by one, without names. They are about the course, not the faculty.
- VITuoso never logs in to VTOP.

## How I used AI

- **Me:** the problem, the idea of a kernel with plug-in parts, and the decisions on the
  grading rules. I checked the totals against my own semester 1 marks and questioned the
  S and pass rules until they matched VIT's regulations. I also noticed that a faculty's
  marking can drift, and chose to count recent semesters more. The marking styles and the
  way modules are weighted were my ideas too, and so was the music and physics look.
- **Claude Code:** wrote the back end and tests from a written spec, the final page design,
  and this README.
- **Antigravity:** made the first version of the pages and the architecture diagram.
