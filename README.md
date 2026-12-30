# The Press That Never Happened: Evaluating Defensive Decisions Before the First Touch

Code for my CSAS 2027 Data Challenge entry. Coaches tell the nearest defender to close down *while the ball is
traveling*. I test that instruction against holding, in the NWSL 2025 and WSL 2024/25, using SkillCorner event and
tracking data.

**Short on time?** Open `tool/go_or_hold.html` in any browser, then run the quick check below. Neither needs the
challenge data.

## 1. Quick check, without the challenge data

You need Python 3.11 or newer (tested on 3.11 and 3.14). Run everything from this folder.

On a Mac or Linux:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tests/test_outcomes.py
.venv/bin/python tests/test_go_hold.py
```

On Windows, in PowerShell or Command Prompt:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python tests\test_outcomes.py
.venv\Scripts\python tests\test_go_hold.py
```

- `test_outcomes.py` takes seconds. It checks worked cases, such as the ball getting 10 meters past after 4.9, 5.0
  and 5.1 seconds, and compares the timing code with a slower version written separately. It also checks that a
  comparison with nobody on one side is reported as unavailable (N/A), not as a number.
- `test_go_hold.py` takes a few minutes. It makes up 60 matches in which going has a known effect and the raw
  comparison is misleading, runs the whole analysis on them, and fails unless the known effect comes back.

## 2. Reproduce the results

On Windows, use `copy` for `cp` and `.venv\Scripts\python` for `.venv/bin/python`.

```bash
cp .env.example .env                                   # then add your SkillCorner username and password
.venv/bin/python scripts/01_download.py --editions 1093 892 --tracking --report   # NWSL 2025 and WSL 2024/25
.venv/bin/python scripts/02_build_tables.py            # one table of possessions
.venv/bin/python scripts/06_go_hold.py                 # the planned analysis
.venv/bin/python scripts/07_teams.py                   # do teams differ?
.venv/bin/python scripts/09_after_the_fact.py          # other numbers the report quotes
.venv/bin/python scripts/11_details.py                 # extra measurements for the review
.venv/bin/python scripts/12_review.py                  # the exploratory review
.venv/bin/python scripts/08_go_figures.py              # figures, last because they use all the tables
```

The download is about 25 GB and takes a few hours. It can be stopped and restarted. The other steps take minutes.
Tables go to `outputs/tables` and figures to `outputs/figures`.

The report uses the 255 matches that had event data on December 16, 2026. SkillCorner was still adding matches then, so
`--report` keeps to those 255, with the same 50 for planning and 205 for the test. `06_go_hold.py` stops if any of them
is missing. A saved table is only reused while the code that made it is unchanged.

The numbers come from the files SkillCorner served on December 30, 2026. It had revised seven of the matches by then
(`corrections.md`, section 6). If it revises more, a later download can give slightly different numbers.

| In the report | Made by | Output |
|---|---|---|
| Table 1 | `06`, and `12` for the exploratory rows | `go_tests.csv`, `review_definitions.csv`, `review_danger.csv` |
| Table 2 | arithmetic: 3 m + 5 m/s x pass time | |
| Figure 1, an illustration with typical distances | `12`, `08` | `review_pace.csv`, `go1_decision.pdf` |
| Figure 2 | `06`, `12`, `08` | `go2_checks.pdf` |
| Figure 3, and the curve in the tool | `12`, `08` | `review_curve.csv`, `go3_distance.pdf` |
| Figure 4 | `12`, `08` | `review_followups.csv`, `review_side_rates.csv`, `go4_side.pdf` |
| Figure 5 | a picture of the tool with three made-up clips | |
| Team go rates | `07` | `go_reliability.csv` |
| Hidden-factor check, counts per match | `09` | printed |
| Every other review number | `12` | `review_*.csv`, explained in `review_results.md` |

## 3. What each file does

**Written before the results.** `analysis_plan.md` has every definition, the hypotheses and the rule for what counts as
confirmed. I wrote it using the 50 planning matches, before analyzing any other match. `next_test.md` fixes a test of the
3-meter pattern on matches that weren't out yet.

**Written after.** `review_plan.md` is a second plan, for challenging the main result. Everything under it is
exploratory. `review_results.md` has all of what it found, including what didn't work. `corrections.md` lists five
mistakes I found in my own code, with the numbers before and after each fix, and what changed when SkillCorner revised
seven matches.

| Shared code in `csas/` | What it does |
|---|---|
| `config.py` | Folders and constants. Reads the SkillCorner login from `.env` |
| `api.py`, `load.py` | Download matches, and turn their event files into one table |
| `matches.py` | Which 255 matches the report uses, and the check that all are there |
| `tracking.py` | Player positions at chosen moments |
| `approach.py` | For each completed pass: the nearest defender, the situation at release, and how fast she closed |
| `outcomes.py` | What happened after the first touch: played through, when, where and by whom |
| `routes.py`, `details.py` | Which side the attack got past on, and the review's extra measurements |
| `measure.py` | Runs the measuring for every match and saves the tables |
| `decisions.py` | What counts as going or holding, and who could have arrived |
| `effects.py` | The estimates, with standard errors clustered by match |
| `review/` | The review, one file per topic: `definitions.py` (part A), `distance.py` (B1, B2), `team.py` (B3, B4), `cost.py` (C), `followups.py` (D, E), `players.py` (F). `common.py` and `resampling.py` are shared by them |

| Script in `scripts/` | What it does |
|---|---|
| `00_list_editions.py` | Lists the competitions a login can open |
| `01_download.py`, `02_build_tables.py` | Download the data and build the table of possessions |
| `06_go_hold.py` | The planned analysis: hypotheses, falsification checks and sensitivity |
| `07_teams.py` | Team go rates, and whether they repeat |
| `08_go_figures.py` | Figures 1 to 4, from the tables only |
| `09_after_the_fact.py` | Hidden-factor check and descriptive numbers |
| `10_new_matches.py` | The test in `next_test.md`. Runs once, when at least 50 new matches are out |
| `11_details.py`, `12_review.py` | The review. `12_review.py A B1` runs only those parts |

The rest: `tool/go_or_hold.html` is the film-review tool, which works offline and keeps your clips in your browser.
`matches_used.json` lists the 255 matches as hashed ids. `requirements.txt` pins the package versions I tested,
`.env.example` is a blank login file, and `csas/__init__.py`, `csas/review/__init__.py` and `scripts/_path.py` make the
shared code importable. Script numbers 03 to 05 belong to an earlier question I set aside.

The GitHub repo also has a few files that aren't in the submission ZIP: `report/` (the report's text and the scripts that
build the PDF and the ZIP) and the earlier question's code, listed in `earlier_project.md`. No result here uses them.

## Data handling

No challenge data is included. Downloads and single-pass tables go to `data/`, which is git-ignored. `outputs/tables`
holds league and team summaries only, and the pitch scenes in the report are illustrations, not real plays.
