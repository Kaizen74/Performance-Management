# Project State

**The single source of truth for where this project stands.** If this file and
anyone's memory disagree, this file wins.

- **Last updated:** 2027-01-01
- **Branch:** `claude/build-sgaa-app-01D4Ve5ACzbQiBeJk4yqcvfZ`
- **Status:** Phases 1, 2 and 3 are built. The app is ready to trial with practice data. Before
  real goals or sharing on a network, see "Deployment notes" in the README.
- **Checks:** run `./run_checks.sh`. All steps were green at the last update.

---

## What the app does today

You upload your strategy or scorecard and a spreadsheet of employee goals. For each
goal the app names the KPI or priority it supports and quotes the words that show it,
or says "No link found". Fixed rules turn that into scores. You can export everything
to Excel and PDF, and compare the app with two HR raters. The Line of Sight page follows
each goal up to the strategy and shows who owns each KPI.

See [README.md](README.md) for how to run it and how scoring works.

---

## How to resume

```bash
git checkout claude/build-sgaa-app-01D4Ve5ACzbQiBeJk4yqcvfZ
./run_checks.sh
```

You want `ALL CHECKS PASSED ✅`. If anything is red, fix that before starting
new work — never build on a broken base.

---

## Phase 1: get it running safely, and replace the scoring

| Area | What changed |
|---|---|
| **Scoring** | Rebuilt. The old scores hardly depended on the strategy: the same goals scored the same against a bakery's strategy. Every link now needs quoted proof. |
| **Control tests** | `tests/test_scoring_controls.py` holds cases with known answers. Every release must pass them. |
| **HR check** | New screen: download a blind rating sheet, upload two finished ones, see whether the app can be relied on. |
| **Claude** | The two models the app used were retired, so every key failed. It now uses a current model, and the model is a setting. |
| **No-key mode** | The documentation promised it, but the Setup screen blocked it. It now works. |
| **Model choice** | The Setup screen offers the latest Claude Opus and Sonnet. |
| **Templates** | Blank and filled-in Excel templates to download on both upload screens. |
| **Company data** | All company-specific names, grades and sample data removed from the app. Older commits still contain some. |
| **Invented figures** | Removed: predicted score gains, fixed group statistics, random sample scores, filler objectives. |
| **API key** | Was saved in the browser, although the README said it was not. Now kept in memory only, and old copies are deleted. |
| **Docker** | The backend container could not start. Both containers now run, and the whole journey was tested inside them. They open only on the computer that runs them. |

---

## Phase 2: how goals connect

| Area | What changed |
|---|---|
| **Cascade** | Seven optional template columns record the goal or KPI above, the person's part, partners, the reason and a guardrail. Old files still work. |
| **Translation check** | Every step up is labelled Translated, Copied down, Drifted or Unlinked, with the reason. |
| **Owners and partners** | KPIs with no owner or several are listed. Shared work counts only when both sides confirm it. |
| **Round trip** | The app returns the analysed goals with IDs and likely KPIs filled in, ready to complete and upload. |
| **Reports** | Three new Excel sheets and a PDF section. |
| **Alignment of screens and server** | `tests/test_frontend_contract.py` fails if either side changes alone. |
| **Fixed on the way** | Codes lost leading zeros. The PDF showed suggestions for the first five people only. |

---

## Phase 3: practical, and ready for more people

| Area | What changed |
|---|---|
| **Coaching** | Questions replace app-written wording. People write their own and check it. |
| **Team reviews** | Managers see what to ask and record keep, change or drop. No scores. |
| **Team card** | One printed A4 page of shared goals for frontline teams, in any language. |
| **Quarterly check** | Save a check, carry decisions into the next file, and see what moved. |
| **Access** | Logins, separate workspaces, and a manager role limited to their own team. |
| **Volume** | Analyses run in the background. They can be stopped, continued and survive a restart. |
| **Fairness** | The ranked list and the bands for people are gone. |

---

## Laptop version

The owner uses the app alone, on one laptop. `Start SGAA.bat` starts it without Docker or a
password. The results page now leads with pictures of which KPIs have goals and which teams
they come from.

---

## Charts in the PDF report

The report now opens like the results page: how many goals would move a KPI, the goals behind each
KPI, and which teams they come from. Numbers are printed beside every bar, so it also works in
black and white. `tests/test_pdf_charts.py` fails if the screen and the report part ways.

---

## Full mock test, and what it fixed

The whole app was tested as a user would use it: every file type, the guide's steps, both readers,
stopping and continuing, the HR-rater check, 1,000 people, three screen sizes, the laptop version
and the Docker version.

| Found | Now |
|---|---|
| Without an API key, Word, PowerPoint and PDF strategies with scorecard headings or tables gave no KPIs, or untidy ones | Read correctly |
| A Word document's title was lost, so a department's strategy could pass as the company's | Title is read |
| Old `.xls` goals files could not be opened | They open |
| A goals file with no goals column was accepted | Refused, with what to fix |
| A double start at the same moment could crash one copy | One copy opens |
| The results page named the model chosen now, not the one that read the goals | Names the right one |

---

## Second full mock test, and what it fixed

Every journey passed again. Untidy files of the kind people really make did not:

| Found | Now |
|---|---|
| Goals below a name written once, or merged, were lost | Kept, with a note on the upload page |
| Two people with one name became one person | Told apart by their IDs |
| An unquoted comma in a CSV shifted the columns, and a goal became a person | Refused, with the row number |
| CSVs with semicolons, tabs or Unicode were misread or refused | Read |
| Title rows above the headings stopped the upload | Skipped |
| Weights shown as 60% in Excel appeared as 0.6% | 60% |
| Text starting with "=" ran as a formula in the Excel report | Stays text |
| A broken PowerPoint file was read as text, and other errors were technical | Refused in plain words |
| Two workspaces could share a name | Refused |

---

## Not verified yet

1. **The start file on a real Windows laptop.** Its parts are checked to exist for Windows, and
   the same program is tested on Linux.
2. **Claude with a real key.** Tests use a stand-in for Anthropic's server. Try a few
   goals with a real key before a large run.
3. **Agreement with people.** Needs about 150 anonymised goals and two HR partners.
   Until then, treat scores as a first look. The same goes for the line-of-sight labels,
   which HR raters have not checked either.
4. **How long Claude takes for a large group.** The background run was tested with the
   built-in checker. Claude will be much slower.
5. **Real managers and frontline teams.** Nobody has tried the review page or the card yet.

---

## Known limitations

1. **No single sign-on and no access log.** Accounts live in the app, and it does not record
   who looked at what.
2. **One copy of the backend.** Running two would mix up their data.
3. **The built-in checker matches words.** English only. It misses links that are
   worded differently, and keywords in the scorecard help it most.
4. **PDF reports use a Latin font.** Names or goals in scripts such as Chinese do not
   print correctly in the PDF. Excel is fine.
5. **No frontend unit tests.** The screens are covered by type checking, the contract
   test, a production build and a scripted browser walk-through.
6. **"Copied down" goes by words and numbers.** A goal that changes only the place, in an
   otherwise identical long sentence, can still be called a copy.

---

## Next

Every approved phase is built. The next steps are for people rather than code:

- Have two HR partners rate about 150 anonymised goals.
- Try a small group with a real Claude key.
- Let two or three managers and one frontline team try their pages, and say what to change.
- Get the legal and data-protection review before real goals go in.
