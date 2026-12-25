# VITuoso

*Become a VIrTuoso.*

**[Try it live: vituoso.onrender.com](https://vituoso.onrender.com)**
(the first visit can take about a minute, because the free server sleeps when nobody is using it)

[![tests](https://github.com/CSBruhhhhh/VITuoso/actions/workflows/tests.yml/badge.svg)](https://github.com/CSBruhhhhh/VITuoso/actions/workflows/tests.yml)

**Chaitanya Shukla** · Registration number: 26BDS0119

VITuoso predicts VIT grade cutoffs for a course and faculty, and shows how sure it is.

![The startup screen: the logo on five strings, and a question about your branch](docs/start.png)

> The classes and reviews Sigma learns from are **simulated**, and faculty appear only as "Faculty A" to
> "Faculty H". The only real data is four of my own classes, used to check the grading
> rules and offered as a choice on the GPA tab.

## Does it work?

**The grading rules: yes, on real classes.** VIT published the average, SD and cutoffs of four of my
own first-semester classes. From the average and SD alone, VITuoso works out all 20 of their A to E
cutoffs exactly. S is harder, because it went to the top 3 students, so it is an estimate.

| Real class (Fall 2026) | Average | SD | A to E correct | S: VIT / VITuoso |
|---|---|---|---|---|
| Applied Chemistry | 89.82 | 6.05 | 5 of 5 | 97 / 99 |
| Basic Engineering | 85.00 | 5.92 | 5 of 5 | 93 / 94 |
| Technical English | 82.93 | 4.40 | 5 of 5 | 89 / 90 |
| Multivariable Calculus | 85.80 | 10.04 | 5 of 5 | 97 / 97 |

**Sigma's predictions: yes, but only tested on simulated classes.** `python backtest.py` hides each
past class, predicts it from the others, and measures how many marks the A to D cutoffs are off:

| Average error in marks | Classes | Sigma | Course average | Faculty's own average |
|---|---|---|---|---|
| Demo data | 234 | **1.96** | 3.04 | 1.97 |
| 30 other simulated data sets | 7,409 | **1.98** | 3.24 | 1.99 |

Sigma is about 35–39% better than just using the course average. It only ties with the faculty's own
average, except when the faculty has a single other class (2.27 against 2.37). The simulation gives every
faculty a habit, which is exactly what Sigma looks for, so real classes would be a harder test. Its 90%
range contained the hidden class average 87% of the time.

## The problem

VIT uses relative grading: your grade depends on your class's average and spread, not
just your marks. Every course + slot + faculty is its own class. During FFCS
registration you choose a faculty without knowing how their past classes were graded.
Calculators can work out your grade once you know your class's stats. VITuoso predicts
the cutoffs before that, from past classes.

## What it does

### Sigma: predict the cutoffs
Pick a course and faculty to see the class's predicted bell curve, with a low, middle and high
cutoff for each grade, and the mark below which you fail. Each dot under the curve is one student. The course and faculty lists can be
searched, so "dsa" finds Data Structures and Algorithms. If you know a class's average and SD, you
can add it, and Sigma uses it straight away.

![Bell curve with a line at each grade's cutoff, and the likely range for each](docs/sigma.png)

### Where do I stand: FAT marks needed
Enter your marks so far to see the FAT mark each grade needs. Each grade is a piano key: a
longer key means you need more marks. It works for every course if you know your class's average and SD.
If you don't, say if your class is chill, normal or cracked, and the cutoffs move with it.

![Piano keys whose lengths show the FAT mark needed for each grade](docs/standing.png)

### GPA: what this semester could end with
Type each course's total, or a range like 78 to 88 if you are not sure. VITuoso plays out the semester
10,000 times, each time with totals from your ranges and cutoffs from Sigma's, and counts how often
your GPA is 9 or more. A sound wave shows where all of them ended. It also finds the course where 5
more marks would help most, and shows how many FAT marks each course is from its next grade, and what
one FAT mark is worth there. You can set a class type for each course here too, type your own cutoffs,
or for four courses use the ones VIT published for a real class. Each grade is a note from my own
font: higher is better, and bigger means more credits.

![A likely GPA with its chances, and one note per course for its grade](docs/gpa.png)

### Courses: difficulty by module
Anonymous reviews give each module a difficulty score, and say whether good notes were
enough. The course score is a weighted average of its modules. Each module is a note, and a
higher note is a harder module. Green is easy, yellow is tough and red is very hard. Each course has
its own FAT slot, because FATs run in slot order.

![Five notes per course, one for each module's difficulty](docs/courses.png)

### My courses
On your first visit, a startup screen asks for your branch, or you can skip it. There is no account and
no login. Pick your school and branch, like SCOPE: CSE (Data Science), then press your semester on an octave of
piano keys, and its usual courses are pinned for quick access. You can add or remove any course. All
19 branches are there. For four of them only part of the list could be found, and the page says so.

There are 407 real courses (`data/courses.csv`), with codes, names and credits from VIT's public
curricula and Academic Council minutes. **Which semester they are in is an estimate**
(`data/semester_courses.csv`), because VIT does not publish it. It follows the rules VIT does publish:
a code's first digit is its level, prerequisites come first, and a semester has at most 27 credits.
The codes are for students who joined in 2025-26 or later. 14 courses have demo data. The rest say "no past
classes yet" until someone adds one.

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

The demo's reports are invented, but their mix follows real opinions: public student comments about
47 VIT teachers, of whom 26 seemed lenient, 10 strict, 8 generous to good answers and 3 mixed. That is
thin evidence, mostly one or two comments each, so only these totals are used and no teacher is named.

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
less time to catch up. Choosing a course's slot adds up to 0.5 to Module 5's difficulty and 0.25 to
Module 4's: the full amount for A1, down to nothing for G2.

## Grading rules used

These come from VIT's
[FFCS Academic Regulations 5.0](https://vit.ac.in/sites/default/files/academic/FFCS-Academic-Regulations-5.0.pdf),
sections 9.1, 9.4, 9.5, 9.7, 9.9 and 9.10.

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
- One FAT mark is worth 0.4 of the total in a theory-only course, and 0.3 in most courses with a lab
  (75% theory x 0.4). Totals are rounded up, so a course at 95.70 needs 2 more to show 97: 96.30.
- The GPA is the average grade point (S 10, A 9, B 8, C 7, D 6, E 5, F 0), weighted by credits.
- Reval grades use the existing grade band, with no recalculation of the mean or SD (section 9.9).
- Labs, projects and soft skills courses always use the fixed cutoffs above. So there
  is nothing to predict, and "Where do I stand" and the module reviews leave them out.

## Assumptions

These numbers were set by hand. They are my own estimates, not measured values, and should be
learned from real data later.

| Assumption | Value | Where |
|---|---|---|
| Marks each marking style adds to the class mean | lenient +1.5, rewards good answers +0.5, compares with the best answer 0, keeps the average steady 0, strict −1.5 | `marking.py` |
| Marks a class type adds to the class average | chill −5, normal 0, cracked +8 | `sigma.py` |
| Marking styles of the 8 simulated faculty | 4 lenient, 2 strict, 1 rewards good answers, 1 mixed | `seed.py` |
| Module weights | Module 1: 1.0, CAT-2 modules: 0.8 to 1.1, Module 5: 1.3 | `difficulty.py` |
| Extra difficulty for an early FAT slot | up to 0.25 for Module 4 and 0.5 for Module 5 | `difficulty.py` |
| Which exams test each module | the table above | `difficulty.py` |
| Totals inside the range you type | every one is equally likely | `gpa.py` |
| Cutoffs inside Sigma's range | a bell curve, with all of a class's cutoffs moving together | `gpa.py` |
| Theory's share if you call a theory-only course embedded | 75% | `routers/gpa.py` |
| Pull towards the average difficulty | counts as 5 extra reviews | `difficulty.py` |
| Difficulty before any reviews exist | 3 out of 5 | `routers/reviews.py` |
| Which semester each branch takes a course in | from VIT's rules on levels, prerequisites and credits | `semester_courses.csv` |
| Reviews, and class stats, allowed from one IP address | 5 of each an hour, and no exact repeats | `spam.py` |
| Class stats that are believable | average 30 to 100, SD 1 to 25, size 5 to 200 | `schemas.py` |
| When a course counts as "too easy" | below 1.5 out of 5 | `difficulty.html` |
| Most hours a week a review can claim | 25 | `schemas.py` |
| Reports needed before a marking style counts | 5 | `marking.py` |
| How much each older semester counts | 0.9 times the next one | `sigma.py` |
| Variance used when there is too little data | 4 | `sigma.py` |
| Smallest class SD and variance allowed | 1 and 0.01 | `sigma.py` |
| Past classes needed for each confidence label | 2 for medium, 4 for high | `sigma.py` |

## How it is built

![Browser to FastAPI routers to the kernel and its four parts, with SQLite connected only to the routers](docs/architecture.png)

- **Kernel** (`app/kernel/`): the grading rules, and the place where features plug in.
- **Parts** (`app/parts/`): Sigma, standing, GPA and difficulty. They never call each other.
  `marking.py` is a small helper that only Sigma uses.
- **Routers** (`app/routers/`): check the input, read the database and run a part.

The kernel and parts never touch the database, so the maths can be tested on its own.

The page is made of HTML templates that HTMX updates, plain CSS, and eight small JavaScript files
in `app/static/`: the scroll wheel, the tabs, the sounds, the strings, the moving numbers, your pinned
courses, the GPA rows and the FAT slots.

**The page is an instrument.** The movements show what the numbers mean, and there is no animation
library. The five strings in the header follow the wave equation: every point is pulled towards the
points beside it, and that one rule makes the waves (`strings.js`). Move the mouse across them to play
them. In Sigma, a class of students falls and piles up into the bell curve, and a light then draws the
curve and plays each cutoff as it passes. If your device is set to reduce motion, nothing moves.

**The grade letters are my own font.** `tools/make_font.py` draws S and A to F out of note heads, stems
and beams, so F really is a sixteenth note. The other fonts are free ones (see
`app/static/fonts/LICENSES.txt`).

**Sound** is optional and off until you turn it on. Then a piano plays when you change tab, pick a
subject, click a course, or work out your FAT marks or GPA, and a higher mark is a higher note. There are
no audio files: `sound.js` builds each note by adding sine waves together, and records it the first time
so that many notes at once don't make it crackle.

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
Run the tests with `pytest`, and the backtest with `python backtest.py`. Running `seed.py` again
resets the demo data.

**How it is online:** `render.yaml` sets it up on [Render](https://render.com)'s free plan, and every push
to GitHub updates it. The demo data is made again at every restart, so anything visitors add is temporary.

## From v1 to v2

My first big build was the Mega Freshers' Guide Portal: mostly front end, AI-assisted,
with Supabase doing the back end. VITuoso starts from the other side, with my own
database, API and calculations first and the page last.

## Limitations

- The data is simulated, so the predictions say nothing about real faculty.
- Only class averages are known, so the app assumes marks follow a bell curve. It has to
  estimate the top scores, which affects the S cutoff most, especially in small classes.
- The GPA tab is only as good as its cutoffs. Sigma's come from simulated classes, and my own real ones
  had averages 6 to 13 marks higher. That is why "cracked" exists, but its +8 is a guess, so type your
  real cutoffs if you know them. The tab also treats courses as separate, though a bad week can hurt
  all of them.
- With few past classes, the amount of variation is itself a rough estimate.
- Which module is in which exam varies by course and faculty, so the usual pattern is used.
- The spam limit is basic. People on the same Wi-Fi can share one IP address, so they share the
  5 an hour, and restarting the app resets the count. Nobody checks whether added class stats are true.
- Nothing stops one person from sending many marking reports. Fake ones can move
  a predicted class mean by at most 1.5 marks.
- The 0.9 for older semesters is a choice, not something measured from real classes. In a
  simulation it made almost no difference when marking stayed steady, and cut the error by
  2–4% when marking drifted.

## Future work

- Learn the marking-style shifts (`STYLE_SHIFT`) and the module weights from data. Once real
  class data exists, compare each style's real class means with the course average, and use
  the difference instead of my estimates.
- Read a student's timetable to fill in their courses and FAT slots.

## Privacy

- Only class averages, spreads and sizes are stored. Marks you type in are never saved.
- No individual marking reports are stored, only a tally per course and faculty. Nothing is
  used until at least 5 reports exist, and the tallies are never shown.
- Marking reports only offer five fixed choices, so nobody can write comments about a faculty.
- Module reviews are stored one by one, without names. They are about the course, not the faculty.
- To limit spam, the app remembers the IP address behind each review and class, in memory only. It
  counts for an hour, is forgotten when the next one after that arrives, and never goes in the database.
- Your branch, pinned courses and FAT slots are saved in your own browser. Only the slots are sent to
  the server, to work out the difficulty, and it does not store them.
- The four real classes are totals only: no faculty, class numbers or anyone's marks.
- VITuoso never logs in to VTOP.

## How I used AI

- **Me:** the problem, the idea of a kernel with plug-in parts, and the decisions on the
  grading rules. I checked the totals against my own semester 1 marks and questioned the
  S and pass rules until they matched VIT's regulations. I also noticed that a faculty's
  marking can drift, and chose to count recent semesters more. The marking styles and the
  way modules are weighted were my ideas too, and so were the GPA tab, the music and physics
  look, the sound-wave slot picker and the idea of a font made of notes.
- **Claude Code:** wrote the back end, the backtest, the font script and the tests, the final page
  design, and this README.
- **Antigravity:** made the first version of the pages and the architecture diagram.
