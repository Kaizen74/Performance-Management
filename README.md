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
| **4. Results** | See a dashboard, a page per employee with the evidence for each goal, suggested wording, and the KPIs nobody has picked up. **Line of Sight** follows each goal up to the strategy. |
| **5. Check** | Compare the app with two HR raters before you rely on it. |
| **6. Export** | Download an Excel workbook and a PDF report. |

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
| What leaves your computer | Strategy and goal text, including the "It moves because" reasons. Names are not sent unless a goal contains one. Job title and department are sent only for wording suggestions. | Nothing |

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

Then open **http://localhost** in your browser.

The app opens only on the computer that runs it, because it has no login yet.
The backend API is on http://localhost:8000 (interactive docs at
http://localhost:8000/docs).

To stop:

```bash
docker compose -f deployment/docker/docker-compose.yml down
```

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
| Parallel analysis workers | 5 |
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
tests/test_cascade.py                  line of sight: cases with known answers
tests/test_frontend_contract.py        screens and server agree on fields, words and addresses
tests/test_templates.py                the download templates, filled in and uploaded
tests/test_benchmark.py                the check against two HR raters
tests/test_alignment_analyzer.py       results format, coverage, batches
tests/test_recommendations.py          suggested wording and group summary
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
| `POST` | `/test-connection` | Check an API key and model, or that the built-in checker is allowed |
| `POST` | `/upload/goals-table` | Upload a CSV/Excel goals export |
| `POST` | `/upload/{document_type}` | Upload a `strategy` or `goals` document |
| `GET` | `/documents` | List uploaded documents |
| `GET` | `/documents/{id}` | Fetch one document |
| `DELETE` | `/documents/{id}` | Remove a document |
| `POST` | `/analyze/strategy` | Synthesize the strategic framework |
| `POST` | `/analyze/goals` | Score goals against the framework |
| `GET` | `/framework` | Fetch the current framework |
| `GET` | `/analyses` · `/analyses/{id}` | Fetch analysis results |
| `POST` | `/recommendations/{document_id}` | Suggested wording for one employee |
| `POST` · `GET` | `/recommendations/portfolio` | Portfolio-wide recommendations |
| `GET` | `/cascade` | How goals connect to each other and to the strategy |
| `GET` | `/cascade/workbook` | The analysed goals in the template, ready to complete |
| `GET` | `/models` | The Claude models on offer |
| `GET` | `/templates/{strategy or goals}` | Download a template; add `?example=true` for the filled-in one |
| `GET` | `/benchmark/sheet` | Blank rating sheet for HR raters |
| `POST` | `/benchmark/compare` | Compare two finished sheets with the app |
| `POST` | `/export/excel` · `/export/pdf` | Generate reports |
| `GET` | `/export/status` | Whether an export is available yet |
| `POST` | `/reset` | Clear all server-side state |

---

## Project structure

```
backend/
  main.py                  FastAPI app and CORS
  api/routes.py            all HTTP endpoints
  processors/              PDF / DOCX / PPTX / XLSX / goals-table extraction
  scoring/                 evidence checks, scoring rules, line of sight, built-in checker, HR check
  analyzers/               Claude calls, strategy reading, analysis, suggestions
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

**It is not ready to share on a network.** Three things are missing: logins, separate
workspaces, and a queue for large files. Anyone who can open the app sees the last
upload, and a second person's upload replaces the first. Use it on one computer,
with one person at a time, until those are built.

Uploads and results are kept in memory only. They are gone when the app stops.

If your IT team later puts it on a server, they also need HTTPS, their own address
in `allow_origins` in `backend/main.py`, and an AI-in-HR review. Goal scoring of
identifiable employees may count as high-risk under the EU AI Act, so ask legal
counsel before using it in EU countries.

---

## Troubleshooting

| What you see | What to do |
|---|---|
| "Anthropic rejected this API key" | Check the key at console.anthropic.com. You can carry on with the built-in checker. |
| "The model ... is no longer available" | Set `SGAA_MODEL` to a current model in `.env` and restart. Your key is probably fine. |
| "No KPIs or priorities were found in the strategy" | Upload a document that lists them, or use the strategy template. |
| "The app server did not respond" | The backend is not running. Check `docker compose -f deployment/docker/docker-compose.yml logs backend`. |
| "... could not be analysed and are missing from these results" | Their goal cells are empty, or the text is not English and you used the built-in checker. |
| Many goals show "No link found" | Add keywords to the scorecard, or use Claude. Some goals really have no link. |
| Scores changed after switching reader | Claude and the built-in checker find different links. Compare like with like. |
| Docker says port 80 or 8000 is in use | Another program is using it. Stop that program and start again. |

---

## License

Internal project. All rights reserved.
