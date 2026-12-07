# Scholarship Ranking Audit Tool

**FIP AI-Native Internship · Intermediate stage · Python Programming pathway · EdTech capstone**

Ranks scholarship applicants with transparent, repeatable rules - and shows its working. Every score is
explained, ties are never broken in secret, bad spreadsheet rows are reported instead of guessed at, and an
automatic fairness review checks whether awards look very uneven between groups.

| | |
|---|---|
| **Demo video (3-5 min)** | `<PASTE YOUR VIDEO LINK HERE>` |
| **Presentation (PDF)** | [docs/Scholarship_Ranking_Audit_Tool.pdf](docs/Scholarship_Ranking_Audit_Tool.pdf) |
| **Source code** | this repository |

This is a command-line tool, so there is no live website. Everything runs locally with the steps under
[How to run](#how-to-run). All data in this repository is **synthetic** (made up).

## Screenshots

| | |
|---|---|
| ![Ranking run](Screenshots/01_rank_command.png) **1. `python main.py rank`** - summary, rejected rows, ranking, cut-off tie, fairness flags | ![Explain](Screenshots/02_explain_applicant.png) **2. `python main.py explain A401`** - the working behind one score |
| ![Fairness](Screenshots/03_fairness_report.png) **3. Fairness report** - award rates by group | ![Rejected](Screenshots/04_rejected_rows.png) **4. Rejected rows** with the reason for each |
| ![Audit trail](Screenshots/05_audit_trail.png) **5. Audit trail** (`audit_trail.json`) | ![Tests](Screenshots/06_tests_passing.png) **6. `pytest`** - all tests passing |

## The problem

Scholarship scoring is hard to verify. Scores sit in spreadsheets nobody can re-check, ties get settled
informally, and nobody can say why one applicant beat another or whether the outcome treats groups evenly.

## What it does (the four required parts)

| Required part | How it is done | Code |
|---|---|---|
| 1. Criteria import | Scoring rules (criteria, weights, number of awards, tie-breakers) are read from `data/criteria.json` and checked: weights must add up to 100, tie-breakers must name real criteria, and so on. Applicants are read from a CSV. | `src/loader.py` |
| 2. Rules-based scorer | Each criterion turns a value into points (a number on a scale, or a label such as `low` income, times its weight). The total is the sum. No hidden rules. | `src/scorer.py` |
| 3. Tie handling | Ties are settled by the tie-breaker criteria in order. Applicants who are still identical share a rank. If such a tie falls across the cut-off, **nobody is silently picked** - all are marked `TIE_AT_CUTOFF` for a committee decision. | `src/ranking.py` |
| 4. Audit trail | `audit_trail.json` records, for every applicant and criterion, the raw value, the share, the weight and the points, plus fingerprints (SHA-256) of the exact input files. | `src/audit.py` |

Main challenge - **fairness checks and reproducible rankings**:

- *Reproducible:* no randomness anywhere. The same inputs always give byte-identical output files (tested).
  Input row order does not change the ranking (tested).
- *Fairness checks:* zone, school type and gender are **never used in scoring** (tested). After ranking, they are used
  only to compare award rates between groups. See [Design decisions](#design-decisions).

## How to run

Needs Python 3.10 or newer (tested on Python 3.12).

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

python main.py rank               # score, rank, write everything to output/
python main.py explain A401       # explain one applicant's score
python main.py --help

pytest                            # run the tests
black --check . && ruff check .   # formatting and lint
```

Use your own files with `--criteria`, `--applicants` and `--output-dir`:

```bash
python main.py rank --criteria my_criteria.json --applicants my_applicants.csv --output-dir results
```

To rebuild the synthetic sample data (same result every time, fixed random seed):

```bash
python -m tools.make_sample_data
```

## Inputs

**`data/criteria.json`** - the scholarship rules. The sample has 5 criteria worth 100 points in total:

| Criterion | Column | Weight | How points are given |
|---|---|---|---|
| academic | `gpa` | 40 | scale 0-5 |
| financial_need | `household_income_band` | 25 | `low` = 100%, `middle` = 60%, `high` = 20% |
| community_service | `service_hours` | 15 | scale 0-200 hours |
| essay | `essay_score` | 10 | scale 0-10 |
| interview | `interview_score` | 10 | scale 0-10 |

It also sets `awards` (40), `tie_breakers` (academic, then financial_need, then essay), and the fairness settings.

**`data/applicants.csv`** - 406 synthetic rows. First rows:

```
applicant_id,name,zone,school_type,gender,gpa,household_income_band,service_hours,essay_score,interview_score
A001,Yemi Danjuma,North East,Public,F,4.14,middle,12,3,3
A002,Tunde Adeyemi,North East,Private,F,4.12,high,45,9,6
A003,Ngozi Kalu,North East,Public,M,3.50,low,62,8,4
```

`zone`, `school_type` and `gender` are audit-only columns.

## Outputs (written to `output/`)

| File | What it contains |
|---|---|
| `ranking.csv` | Rank, total score, status and points per criterion for every scored applicant |
| `rejected_applicants.csv` | Every row that could not be scored, with its row number and the reason |
| `audit_trail.json` | The full scoring working for every applicant, plus input-file fingerprints |
| `fairness_report.txt` | Award rate by group, with a clear flag for groups that need a closer look |
| `explanations.txt` | Plain-English explanation for everyone awarded or tied at the cut-off |

Sample `ranking.csv` rows:

```
rank,applicant_id,name,total_score,status,academic,financial_need,community_service,essay,interview,note
1,A154,Obi Hassan,91.76,AWARDED,35.76,25.00,15.00,10.00,6.00,
2,A087,Rita Okafor,89.28,AWARDED,33.68,25.00,12.60,8.00,10.00,
3,A232,Ngozi Nwosu,88.47,AWARDED,35.12,25.00,13.35,5.00,10.00,
```

## Sample run (real output)

`python main.py rank` (excerpt):

```
Scholarship Ranking Audit Tool
Scholarship : Synthetic STEM Scholarship (40 awards)
Rows read   : 406 | scored: 401 | rejected: 5

Rejected rows (not ranked, listed in rejected_applicants.csv):
  row 402: Duplicate applicant_id 'A010' (first seen on row 10)
  row 403: gpa out of range 0-5: '6.2'
  row 404: Missing essay_score
  row 405: household_income_band has unknown value: 'unknown'
  row 406: service_hours is not a number: 'many'

Rank  ID     Name                      Score  Status
1     A154   Obi Hassan                91.76  AWARDED
2     A087   Rita Okafor               89.28  AWARDED
3     A232   Ngozi Nwosu               88.47  AWARDED
...
39    A207   Wale Ibrahim              79.16  AWARDED
40    A094   Musa Hassan               79.11  TIE_AT_CUTOFF
40    A401   Ifeoma Danjuma            79.11  TIE_AT_CUTOFF

COMMITTEE DECISION NEEDED: A094, A401 are tied at rank 40 (score 79.11) across the cut-off.

Fairness review:
  REVIEW  zone = North Central: award rate 7.7% (0.79 x the overall rate)
  REVIEW  zone = North East: award rate 1.7% (0.17 x the overall rate)
  REVIEW  zone = South East: award rate 6.9% (0.71 x the overall rate)
  REVIEW  school_type = Private: award rate 6.3% (0.65 x the overall rate)
  (A flag is a prompt for human review, not proof of bias.)

Files written to output/
```

Rows can be rejected for: a missing value, a number out of range, text where a number should be, a label that is
not in the criteria file, or a repeated `applicant_id` (the first is kept, later copies are rejected). Rejected rows
are **reported, never silently dropped or "fixed"**.

## Core functions and processing logic

```
criteria.json --> load_config ------------------------------+
                                                             v
applicants.csv --> read_rows (generator) --> parse_applicant --> score_applicant --> rank_applicants
                     one row at a time        check one row       points per          tie-breakers,
                                              or reject it        criterion           ranks, status
                                                                                           |
                       +----------------------+--------------------+----------------------+
                       v                      v                    v                      v
                 ranking.csv            audit_trail.json    fairness_checks      explain_applicant
```

| Function | Job |
|---|---|
| `load_config` | Reads and validates the scoring rules; raises a clear `InputError` if they are unusable |
| `read_rows` | **Generator** that yields one CSV row at a time |
| `parse_applicant` | Checks one row (required values, ranges, known labels). Returns an `Applicant` or raises `InvalidApplicantError` with the reason |
| `normalise` / `score_applicant` | Turns each value into a 0-1 share, multiplies by the weight, rounds to 2 decimals, and keeps every step |
| `rank_applicants` | Sorts by total then tie-breakers, groups identical applicants, assigns rank and status (`AWARDED`, `TIE_AT_CUTOFF`, `NOT_AWARDED`) |
| `fairness_checks` | Compares each group's award rate with the overall rate and flags large gaps |
| `build_audit_trail` | Assembles the JSON audit record with input fingerprints |
| `explain_applicant` | Builds the plain-English explanation from the stored scoring steps |

## Design decisions

- **No randomness.** Ties are never settled by a coin flip. `applicant_id` only fixes the *display order* of tied people; it never decides a winner.
- **A tie across the cut-off goes to people.** Silently picking one of two identical applicants would be an arbitrary decision nobody can audit.
- **Reject, don't repair.** A bad row is reported with a reason and left out of the ranking. Guessing a value (for example clamping a GPA of 6.2 to 5.0) would change a person's score without anyone knowing.
- **Audit-only attributes.** Zone, school type and gender are read separately from the scoring values and cannot affect a score.
- **Fairness check with false-alert controls.** A group is marked `REVIEW` when its award rate is below 80% of the overall rate (a rule of thumb in the spirit of the "four-fifths rule"). Groups that are too small, or that would expect fewer than 5 awards, are marked `TOO_SMALL` and not judged. Comparing with the overall rate (rather than the single best group) avoids false alarms: an earlier version compared with the best group and flagged five of six zones by chance alone.
- **A flag is a question, not a verdict.** The report says so, and the audit trail lets a person find the cause.
- **Standard library only.** Apart from `pytest`, `black` and `ruff` for development, the tool uses only Python's standard library (`csv`, `json`, `argparse`, `dataclasses`, `hashlib`, `itertools`).

## What the sample run shows

Fairness zone table from the run (a made-up dataset; see the note on synthetic data below):

```
zone
  Group           Applicants  Awarded  Pending    Rate  Vs all  Result
  North Central           78        6        0    7.7%    0.79  REVIEW
  North East              59        1        2    1.7%    0.17  REVIEW
  North West              69       15        0   21.7%    2.24  OK
  South East              72        5        0    6.9%    0.71  REVIEW
  South South             55        6        0   10.9%    1.12  OK
  South West              68        6        0    8.8%    0.91  OK
```

The audit trail explains the flags:

- **North East (0.17 of the overall rate).** In the synthetic data, North East applicants were given fewer
  community-service hours on purpose. They average **2.56** points on `community_service` against **7.63** for everyone else - so the criterion, not the applicants' other qualities, is what pulls their rate down. That is exactly the kind of finding a committee should discuss.
- **Private schools (0.65).** Private-school applicants average more `academic` points (**32.36** vs **29.26**) but far fewer `financial_need` points (**10.86** vs **17.83**), because their household incomes are higher. A need-based criterion produces this gap by design - a person decides whether that is acceptable.
- **North Central (0.79) and South East (0.71)** are close to the line. With only 40 awards, gaps like these can easily be chance, which is why the report treats flags as prompts for review only.

## Tests

`pytest` runs **67 tests** (about a third of a second):

| File | Covers |
|---|---|
| `test_scorer.py` | Points maths, mapping labels, full marks, audit-only attributes never change a score |
| `test_loader.py` | Every bad-criteria and bad-row case, duplicates, empty file, missing columns |
| `test_ranking.py` | Order, tie-breakers, shared ranks, cut-off ties, input-order independence |
| `test_fairness.py` | Flagging, small-group controls, empty input, wording of the report |
| `test_pipeline.py` | End-to-end on the sample data: counts, audit trail, fingerprints, identical repeat runs, shuffled input |
| `test_cli.py` | Commands, exit codes, clear error messages |

The tests were also checked by deliberately breaking the code in three ways (ignoring the tie-breakers, moving the cut-off by one place, letting zone leak into the score); each time the tests failed as they should.

## Optional AI feature: audit assistant (rule-based option)

*"AI audit assistant: summarizes which scholarship ranking criteria caused a candidate's score."*

I implemented the **rule-based** option. No AI model, API or key is used.

- **How it works:** `python main.py explain A401` (and `output/explanations.txt`) turns the stored scoring steps into a plain-English summary using fixed sentence templates: the points from each criterion, the biggest contribution, the most points lost, any tie handling, and which attributes were *not* used.
- **Sample output:**

```
Applicant A401 - Ifeoma Danjuma
Rank 40 of 401 | Total score 79.11 / 100 | Status: TIE_AT_CUTOFF

How the score was built:
  academic            gpa = 3.91 (range 0-5)                      78.2% x 40 = 31.28
  financial_need      household_income_band = low                100.0% x 25 = 25.00
  community_service   service_hours = 51 (range 0-200)            25.5% x 15 =  3.83
  essay               essay_score = 10 (range 0-10)              100.0% x 10 = 10.00
  interview           interview_score = 9 (range 0-10)            90.0% x 10 =  9.00

Biggest contribution : academic (31.28 points)
Most points lost     : community_service (11.17 of 15)
Tie handling         : Unresolved tie: identical total and tie-breaker points as A094
Decision needed      : tied at the cut-off - a committee must decide.
Not used in scoring  : zone, school_type, gender (only used in the fairness review)
```

- **Tested:** `test_pipeline.py` and `test_cli.py` check the explanation for a top-ranked, a tied, a rejected and an unknown applicant. The numbers come directly from the audit trail, so explanation and score cannot disagree.
- **What I verified myself:** that the explanation points add up to the total shown in `ranking.csv`, and that a tied applicant is told a committee must decide.
- **Why no API:** applicant data stays on the computer, results are repeatable (a text-generation API can word things differently each time), and no keys are needed. If an API option were added, proposed text would be saved separately from verified data and checked before export.
- **Limitations:** it explains the arithmetic only. It cannot judge the quality of an essay or interview, and the sentences are templates, not free-form writing.

## Data and privacy

All applicants are **synthetic**, generated by `tools/make_sample_data.py` with a fixed seed. No real learner data and no API keys are in this repository. The sample data includes a few deliberate features so every part of the tool has something to show: one applicant who ties exactly with the last awarded place, five typical spreadsheet mistakes, private-school applicants with somewhat higher GPAs and incomes, and North East applicants with fewer service hours. These are features of made-up data, **not findings about real schools or regions**.

## Limitations

- The weights and tie-breakers are example values; a real committee would set its own.
- The fairness check is a screening rule of thumb. It cannot prove or disprove bias and is less reliable with few awards.
- Essay and interview scores are assumed to come from human reviewers.
- One scholarship per run; CSV and JSON input only; command line only.

## Project structure

```
.
├── main.py                      # command-line interface (rank, explain)
├── src/
│   ├── models.py                # dataclasses and error types
│   ├── loader.py                # criteria.json and applicants.csv: reading and checking
│   ├── scorer.py                # points per criterion
│   ├── ranking.py               # tie-breakers, shared ranks, cut-off ties
│   ├── fairness.py              # group award-rate check
│   ├── audit.py                 # audit trail, output files, explanations
│   └── pipeline.py              # ties it all together
├── tests/                       # 67 tests
├── data/
│   ├── criteria.json
│   └── applicants.csv           # synthetic
├── output/                      # sample results from `python main.py rank`
├── tools/make_sample_data.py    # rebuilds the synthetic data
├── docs/                        # presentation PDF and demo script
├── Screenshots/
├── requirements.txt
└── README.md
```

## AI assistance disclosure

This project was built with AI assistance (Claude) for code, tests and documentation drafts. I reviewed the code, ran the tests, ran the tool on the sample data, and can explain how each part works.
