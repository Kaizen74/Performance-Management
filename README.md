# Strategic Goal Alignment Analyzer (SGAA)

SGAA checks whether employee goals serve your strategy. It reads your strategy or
scorecard, looks for the KPI or priority each goal supports, and shows the exact
words behind every link. If it finds no link, it says so.

Scores describe how goals are written, not how people perform. They are there to
start a conversation between manager and employee. Do not use them for ratings,
pay or promotion.

> **Before you upload real goals:** this repository is public. Keep real goals,
> scorecards and strategy decks out of it. The `/private/` folder is ignored by git.

---

## What it does

| Step | What happens |
|---|---|
| **1. Setup** | Choose who reads the goals: Claude Opus or Claude Sonnet (needs an Anthropic API key), or the built-in checker (free, no key). |
| **2. Strategy** | Upload PDF, Word, PowerPoint or Excel. The app lists the KPIs and priorities it finds and adds none of its own. |
| **3. Goals** | Upload a CSV or Excel export from your HR system. The SAP SuccessFactors layout works as it is. |
| **4. Results** | See a dashboard, a page per employee with the evidence for each goal, and the KPIs nobody has picked up. **Line of Sight** follows each goal up to the strategy. |
| **5. Talk** | Managers get questions to ask and record what was agreed. Frontline teams get a one-page goal card. |
| **6. Recheck** | Each quarter, keep, change or drop each goal and see what moved. |
| **7. Export** | Download an Excel workbook and a PDF report. |

Before you rely on the scores, compare the app with two HR raters (see below).

### Templates

Each upload screen has two downloads: a blank Excel template, and the same template
filled in for a made-up company. Upload the filled-in pair as it is to try the app.

| Template | You fill in | Required |
|---|---|---|
| Strategy | One KPI or priority per row, with its perspective, target, weight and keywords. An "About" tab says whether it is for the whole organisation, a department or a team. | KPI or priority |
| Goals | One goal per row, with the employee's name or code, job title, department, seniority and weight. The green columns record how goals connect and are optional. | Name or code, and goal |

Keep the tab names and column headings. The app ignores the help and example tabs.
Keywords are the other words your people use for a KPI. They help the built-in
checker most.

You can still upload a strategy as PDF, Word or PowerPoint, and goals straight from
your HR system. Up to five strategy files are read together.

### Line of sight: how goals connect

This page shows whether the strategy reaches people's goals, one step at a time. It
never changes a score. Files without the green columns still work; the page then uses
only the KPI links found in the wording.

| Optional column | What to put in it |
|---|---|
| Goal ID | A short code for the goal, such as 101 |
| Manager | The manager's name or code |
| Supports | The ID of the one goal or KPI directly above |
| Own, Contribute or Monitor | The person's part. Each KPI needs one owner |
| Works with | People who share the goal. It counts only when both list each other |
| It moves because | "If I achieve this, the goal above moves because..." |
| Guardrail | What must not get worse while chasing the target |

You do not have to start from nothing. After an analysis, choose **Line of Sight**, then
**Download the goals to complete**. The file holds the same goals with IDs and likely
KPIs filled in. Complete the green columns and upload it from the same page.

Each goal gets one label for its step up:

| Label | Meaning |
|---|---|
| Translated | Its own words, or its owner's reason, show how it moves what is above |
| Copied down | It repeats the goal above, with no target of its own |
| Drifted | It names something above, but does not show how it moves it |
| Unlinked | It connects to nothing |
| Not checked | The text could not be read |

A goal reaches the strategy only when every step above it is Translated. The page also
lists KPIs with no owner or several, shared work only one side has confirmed, risky
targets with no guardrail, and mistakes in the file such as an ID nobody uses. An owner's
reason is taken at their word, so the page asks the reader to check it.

### Coaching, not writing

The app asks questions and never writes a goal. People act more on goals they wrote
themselves. Open a person's page and choose **Questions to talk about**. They can type
their own wording there and check it against the same rules. If Claude answers with a
statement, or a figure nobody gave, the app drops it.

People are listed by name, never ranked, and no score appears beside a name in the list,
the team review or the PDF. Scores are on each person's own page and in the Excel
workbook.

### Team reviews and the team card

**Team Reviews** shows a manager their people's goals, what to ask about each, and three
choices: keep, change or drop. The Manager column of the goals file decides who is in
which team.

**Team card** is for teams without a desk. The supervisor agrees up to three shared goals
with the team, in any language, and prints one A4 page with a box for each week's result.
Saving it as a PDF puts it on phones. It names nobody.

### Quarterly check

1. Managers record keep, change or drop for each goal.
2. Save the check. This keeps the goals, links and decisions.
3. Download the next goals file. Dropped goals are gone and agreed wording is in place.
4. Next quarter, upload the updated file. The page shows which goals changed, which KPIs
   gained or lost an owner, and what was agreed but not done.

Movement counts goals and KPIs, not people's points. Joiners and leavers are counted
apart. If you upload a new file without saving, decisions already made are saved for you.

### Who sees what

| Role | Sees |
|---|---|
| Administrator | Accounts and workspaces. Goals only in workspaces they also belong to. |
| Editor | Everything in their workspace |
| Manager | Only the people who name them in the Manager column: reviews and the team card, without scores |

A workspace holds one group's strategy, goals and results, and nothing is shared between
workspaces. The first person to open the app creates the administrator account, then adds
others under **People and workspaces**. Use codes instead of names if two managers share
a name, or each would see the other's team.

### Company, department or team strategy

The app uses your answer in the strategy template's "About" tab. For other documents it
works it out from the title and headings. The results are labelled to match.

---

## How scoring works

Claude or the built-in checker only reports evidence. Fixed rules in
`backend/scoring/rubric.py` turn that evidence into scores, so the same evidence
always gives the same score.

**Alignment, for each goal**

| Link | Points | Meaning |
|---|---|---|
| Direct | 100 | Achieving the goal would itself move a named KPI or priority |
| Partial | 50 | Same area, but the goal does not say how it moves the measure |
| No link found | 0 | No KPI or priority matches |

A link counts only if its quotes appear word for word in both the goal and the
strategy. The app throws away any that do not, even when they come from Claude.

**Goal quality, for each goal:** 25 points each for being specific, having a target,
having a date, and stating a result rather than an activity.

**Coherence, for each goal**

|  | Linked to the strategy | No link found |
|---|---|---|
| **States a result** | Strategic Driver (100) | Rogue Project (25) |
| **Describes an activity** | Busy Work Trap (50) | Distraction (0) |

A person's scores are the average of their goals, weighted if every goal has a
weight. Name, job title and seniority never affect a score. Whether a goal is
achievable and right for the role is left to the manager.

### Claude or the built-in checker?

| | Claude | Built-in checker |
|---|---|---|
| Cost | Charged by Anthropic per use | Free |
| Reads | Meaning, in any language | English words and common synonyms |
| Main weakness | Needs a key and internet access | Misses links that are worded very differently |
| What leaves your computer | Strategy and goal text, including the "It moves because" reasons. Names are not sent unless a goal contains one. Job title and department are sent only for coaching questions. | Nothing |

### Checking it against people

Neither option has been checked against human raters yet. Until it has, treat
scores as a first look.

1. Analyse about 150 real goals, then open **Check it with two HR raters**.
2. Download the rating sheet and send it to two HR partners. It has no names and no scores.
3. Upload both finished sheets. At least 50 goals must be rated by both people.

The app passes if the raters agree with each other (a kappa of 0.61 or more) and
the app agrees with them about as well (within 0.10). Otherwise it tells you not
to rely on the scores and lists where it went wrong.

---

## Quick start

### Option A — Docker (recommended)

Requires Docker with Docker Compose 2.24 or later.

```bash
git clone https://github.com/Kaizen74/Performance-Management.git
cd Performance-Management
docker compose -f deployment/docker/docker-compose.yml up --build
```

Then open **http://localhost** in your browser and create the first account.

The app opens only on the computer that runs it. To share it, read
[Deployment notes](#deployment-notes) first. The backend API is on http://localhost:8000 (interactive docs at
http://localhost:8000/docs).

To stop:

```bash
docker compose -f deployment/docker/docker-compose.yml down
```

Accounts, goals and results are kept for next time. Adding `-v` to that command deletes
them for good.

### Option B — Local development

Requires **Python 3.11+** and **Node.js 18+**.

**Terminal 1 — backend:**

```bash
cd Performance-Management
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r backend/requirements.txt

cd backend
uvicorn main:app --reload --port 8000
```

**Terminal 2 — frontend:**

```bash
cd Performance-Management/frontend
npm install
npm run dev
```

Open **http://localhost:3000**. Vite proxies `/api` to the backend on port 8000,
so no CORS configuration is needed in development.

---

## Configuration

The app runs without any settings. To change one, copy the example file, edit it,
and start the app again:

```bash
cp .env.example .env
```

| Variable | Default | Purpose |
|---|---|---|
| `USE_MOCK` | `true` | `true` lets people without a key use the built-in checker. `false` requires a key. |
| `SGAA_MODEL` | not set | Adds another Claude model to the Setup screen and makes it the first choice. Use it when a newer Opus comes out. |
| `SGAA_DATA` | `data` folder | Where accounts, goals and results are saved when you run without Docker. |
| `SGAA_GRADES` | not set | Your own grade names, used only to filter results by seniority. `.env.example` shows the format. |

Docker reads `.env` by itself. For local development, set the variable in the
backend terminal before starting, for example `export USE_MOCK=false`.

**API keys.** You enter the key on the Setup screen. The browser keeps it in memory
until you close or refresh the tab. It passes through the app's server to Anthropic
and is not saved in either place.

### Limits

| Limit | Value |
|---|---|
| Strategy documents per analysis | 5 |
| Employees per analysis | 500 |
| People read at the same time, per analysis | 5 |
| Analyses running at the same time | 3, and others wait |
| Signed in without using a password again | 12 hours |
| Supported strategy formats | PDF, DOCX, PPTX, XLSX |
| Supported goals-table formats | CSV, XLSX, XLS |

---

## Verifying the build

One command runs everything — backend tests, frontend type check, production build:

```bash
./run_checks.sh            # full gate
./run_checks.sh backend    # backend tests only (no Node required)
```

You want to see `ALL CHECKS PASSED ✅`. The tests need no API key and make no calls
to Anthropic.

The first step is the **scoring control tests** (`tests/test_scoring_controls.py`).
Like control samples in a lab, they are cases where the right answer is known: the
same goals against an unrelated strategy must score zero, busy work must score low,
and made-up quotes must be rejected. If one fails, do not use the scores.

```
tests/test_scoring_controls.py         known answers the scoring must get right
tests/test_claude_client.py            the Claude path, against a stand-in server
tests/test_access.py                   logins, separate workspaces, background runs
tests/test_reviews.py                  team reviews, team card, quarterly check
tests/test_cascade.py                  line of sight: cases with known answers
tests/test_frontend_contract.py        screens and server agree on fields, words and addresses
tests/test_templates.py                the download templates, filled in and uploaded
tests/test_benchmark.py                the check against two HR raters
tests/test_alignment_analyzer.py       results format, coverage, batches
tests/test_recommendations.py          coaching questions and group summary
tests/test_strategy_synthesizer.py     reading strategies, company or department
tests/test_goals_table_processor.py    reading HR tables, seniority
tests/test_document_processor.py       PDF, Word, PowerPoint and Excel files
tests/test_excel_export.py             Excel and PDF reports
tests/test_no_private_files.py         no goals or strategy files in this public repository
tests/test_api_routes.py               the whole journey, upload to export
```

---

## API reference

Base URL `/api`. Interactive documentation is served at `/docs`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` `POST` `DELETE` | `/session` | Who is signed in; sign in; sign out |
| `POST` | `/session/setup` · `/session/password` | Create the first account; change your password |
| `GET` `POST` `PUT` `DELETE` | `/accounts` · `/workspaces` | Administrators manage people and workspaces |
| `GET` | `/workspace` | Everything saved in the workspace |
| `GET` | `/models` · `/templates/{strategy or goals}` | Models on offer; templates, with `?example=true` for the filled-in one |
| `POST` | `/test-connection` | Check an API key and model |
| `POST` | `/upload/strategy` · `/upload/goals-table` | Upload files |
| `DELETE` | `/documents/{id}` | Remove a document |
| `POST` `GET` `DELETE` | `/analyze` | Start or continue a background analysis; see how far it is; stop it |
| `POST` | `/analyze/strategy` · `/analyze/goals` | The same two steps, waiting for the answer |
| `POST` | `/coaching/{document_id}` | Questions for one person |
| `POST` | `/recommendations/portfolio` | Summary for the whole group |
| `GET` | `/cascade` · `/cascade/workbook` | Line of sight; the goals ready to complete |
| `GET` | `/teams` · `/team` | Teams and one team's review |
| `PUT` `POST` | `/team/decision` · `/team/wording` | Record a decision; check someone's own wording |
| `GET` `PUT` | `/team/card` | The team goal card |
| `GET` `POST` `DELETE` | `/checks` | Saved checks |
| `GET` | `/movement` · `/goals/next` | What moved since a check; the next goals file |
| `GET` `POST` | `/benchmark/sheet` · `/benchmark/compare` | The check against two HR raters |
| `POST` | `/export/excel` · `/export/pdf` | Generate reports |
| `POST` | `/reset` | Empty the workspace |

Every route except the session routes needs a sign-in. With more than one workspace, name
it in an `X-Workspace` header.

---

## Project structure

```
backend/
  main.py                  FastAPI app and CORS
  api/routes.py            all HTTP endpoints
  processors/              PDF / DOCX / PPTX / XLSX / goals-table extraction
  scoring/                 evidence checks, scoring rules, line of sight, built-in checker, HR check
  analyzers/               Claude calls, strategy reading, analysis, coaching
  review/                  team reviews, team card, movement between checks
  store/                   accounts, workspaces and everything saved on disk
  reset_password.py        a way back in for a locked-out administrator
  exports/                 Excel and PDF report engines
frontend/
  src/components/          UI panels, dashboard, scorecards, charts
  src/contexts/            shared analysis state
  src/lib/seniority.ts     canonical seniority buckets (shared contract)
deployment/
  docker/                  Dockerfiles and compose file
  nginx/                   production frontend server config
tests/                     test suite, no API key needed
run_checks.sh              one-command quality gate
```

---

## Keeping real files out of this repository

This repository is public. Git ignores spreadsheets, PDFs, Word and PowerPoint files, and
a test fails if one gets in. Neither can stop a file added through the GitHub website, so
never upload one there. Keep real files outside this folder.

---

## Deployment notes

**On one computer** it is ready to trial as it is.

**To share it with others**, your IT team needs to:

1. **Create the first account before opening it to anyone.** Whoever gets there first
   becomes the administrator.
2. **Put HTTPS in front of it.** Without it, passwords and goals cross the network
   unprotected. Point an HTTPS server on the same machine at `http://127.0.0.1:80` and have
   it send `X-Forwarded-Proto: https`.
3. **Keep the data on an encrypted disk, and back it up.** Goals and results are stored as
   plain text. Passwords are scrambled, and Anthropic keys are never stored. In Docker the
   data is in the `sgaa-data` volume; otherwise it is in the `data` folder.
4. **Run one copy of the backend.** Two copies would not see each other's changes.

**Before using real employee goals**, get a legal and data-protection review. The app now
keeps named people's goals and what was agreed about them. Decide who may see them, how
long to keep them, and how employees are told. Goal scoring of identifiable employees may
count as high-risk under the EU AI Act, so ask counsel before using it in EU countries.

There is no single sign-on, and no log of who looked at what.

---

## Troubleshooting

| What you see | What to do |
|---|---|
| "Anthropic rejected this API key" | Check the key at console.anthropic.com. You can carry on with the built-in checker. |
| "The model ... is no longer available" | Set `SGAA_MODEL` to a current model in `.env` and restart. Your key is probably fine. |
| "No KPIs or priorities were found in the strategy" | Upload a document that lists them, or use the strategy template. |
| "The app server did not respond" | The backend is not running. Check `docker compose -f deployment/docker/docker-compose.yml logs backend`. |
| "... could not be analysed and are missing from these results" | Their goal cells are empty, or the text is not English and you used the built-in checker. |
| The administrator forgot their password | On the computer that runs the app: `docker compose -f deployment/docker/docker-compose.yml exec backend python reset_password.py NAME`. It prints a temporary password. |
| A manager sees "Nobody in the goals file names ..." | Their name under **People and workspaces** must match the Manager column. |
| "An analysis is running in this workspace" | Wait for it, or stop it on the progress page. Files cannot change under a run. |
| An analysis stopped halfway | Press **Continue**. People already read are kept and are not charged for again. |
| Many goals show "No link found" | Add keywords to the scorecard, or use Claude. Some goals really have no link. |
| Scores changed after switching reader | Claude and the built-in checker find different links. Compare like with like. |
| Docker says port 80 or 8000 is in use | Another program is using it. Stop that program and start again. |

---

## License

Internal project. All rights reserved.
