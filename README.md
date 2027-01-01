# Strategic Goal Alignment Analyzer (SGAA)

SGAA shows whether people's goals serve your strategy, and gives managers the right
questions to ask when they do not. It quotes the exact words behind every link it finds.
If it finds no link, it says so.

Scores describe how goals are written, not how people perform. Use them to start a
conversation, never for ratings, pay or promotion.

> **This repository is public.** Never put real goals, scorecards or strategy decks in this
> folder or on this page. You upload them in the app, which keeps them on your laptop.

**User guide**

1. [Install and open the app](#1-install-and-open-the-app)
2. [Try it in 20 minutes](#2-try-it-in-20-minutes)
3. [Run your own goals](#3-run-your-own-goals)
4. [Read the results](#4-read-the-results)
5. [Act on what you find](#5-act-on-what-you-find)
6. [Follow the yearly rhythm](#6-follow-the-yearly-rhythm)
7. [Who does what](#7-who-does-what)
8. [Check that you can trust it](#8-check-that-you-can-trust-it)
9. [When something goes wrong](#9-when-something-goes-wrong)

**Reference:** [How scoring works](#how-scoring-works) ·
[Sharing it with others](#sharing-it-with-others) · [For developers](#for-developers)

In sections 2 to 5, words in **bold** are exactly what you see on screen.

---

## 1. Install and open the app

The app runs only on your laptop. Your files, goals and results stay on it.

**First time**

1. **Get Python,** the free program that runs the app. Open the Microsoft Store, search for
   "Python Install Manager" and install it. You can also get it from
   [python.org](https://www.python.org/downloads/). On a work laptop, ask IT first.
2. **Get the app.** At the top of this page, choose **Code**, then **Download ZIP**.
   Right-click the downloaded file, choose **Extract All**, and keep the folder somewhere
   easy to find.
3. **Start it.** Open the folder and double-click **Start SGAA**. If Windows warns you about
   the file, choose **More info**, then **Run anyway**.

The first start downloads about 130 MB and takes a few minutes. Your browser then opens the
app. There is no password, because your Windows login already protects it.

**Every other day:** double-click **Start SGAA**. It takes seconds and works offline, unless
you choose Claude to read the goals.

**To stop the app:** close the black window. Your work is saved.

**To update the app:** download the ZIP again and use the new folder. Your work is kept, because
it is stored separately, in `AppData\Local\SGAA` under your Windows user folder. To back it up,
stop the app and copy the `data` folder from there to an encrypted place.

---

## 2. Try it in 20 minutes

Learn the app on a made-up company before you use your own goals.

1. Choose **Built-in checker**, then **Continue**.
2. On the strategy page, choose **Download filled-in example**. Upload that same file, then
   choose **Next: Upload Goals**.
3. Do the same on the goals page, then choose **Start Analysis**.
4. Check the KPIs the app read, then choose **View Alignment Dashboard →**.

Open the goals example in Excel beside the app. Its "Worked example" tab says what is
strong or weak about each goal. Then find these five things:

| Find this | Where | What it teaches |
|---|---|---|
| E006 copied the sales director's goal | **Line of Sight**, then **Copied down** | A goal can score well and still be wrong for the person |
| Nobody owns Workplace accidents | **Line of Sight**, KPI P2 | One vague goal touches it, and no one answers for it |
| E002 has not confirmed shared work with E004 | **Line of Sight**, **Shared work** | Shared goals need both people to agree |
| "Redesign the staff newsletter" links to nothing | **Team Reviews**, people with **No manager recorded** | A busy task can have a date and still not matter |
| E006's second goal scores 0 for alignment but reaches the strategy | **People**, E006 | The link is real, but the goal does not say it |

![The dashboard for the made-up company](docs/images/dashboard.png)

---

## 3. Run your own goals

Good results depend mostly on these two files. Allow more time for them than for the app.

### Prepare the strategy

On the strategy page, choose **Download blank template**. It gives the best results.

You can also upload a PDF, Word or PowerPoint file. The built-in checker finds KPIs in three
places: a list under a heading such as "Strategic priorities", a list under each scorecard heading
(Financial, Customer, Internal Process, Learning & Growth), or a table with a KPI column and a
target or perspective column. It can miss KPIs inside paragraphs or pictures. Put whose strategy it
is in the title, such as "Sales Department Strategy 2027".

- **List 5 to 15 KPIs or priorities, one per row.** A long list makes every goal look linked
  to something.
- **Write KPIs, not slogans.** "Product return rate" works. "Be world class" matches nothing.
- **Fill in the Keywords column.** A goal that repeats the KPI's own name links without help.
  List the other words your people use, such as "returns,
  faulty items, damaged items". This improves the built-in checker more than anything else.
- **Fill in the "About" tab.** It tells the app whether this is the strategy of the whole
  organisation, a department or a team. Compare a team's goals with its own strategy.

### Prepare the goals

Use the goals template, or an export from your HR system. The SAP SuccessFactors layout
works as it is. So does a leadership-team sheet with an "Owner" column, and "Shared with" and
"Depends on" columns. If the app cannot tell whose goals they are, it stops and says which heading
to change.

- **Use codes, not names,** such as E001, until your data protection team agrees otherwise.
- **Fill in the Manager column** if you can. Team Reviews and manager access depend on it.
- **Give each goal its own row,** and keep the wording as the person wrote it. If a name is written
  only on a person's first row, the rows below count as theirs, and the upload page says so.
- **Leave the other green columns blank at first.** The app fills in much of them for you
  later (see [Connect the goals](#connect-the-goals)).
- **Fill in the Department column.** It gives you the picture of which teams serve which KPI.
- **Keep it to 500 people per file.** For more, choose "Workspaces" at the top and make one for
  each division.

### Choose who reads the goals

| | Built-in checker | Claude |
|---|---|---|
| Best for | Learning the app, sensitive goals, strategies with good keywords | Goals in varied wording or several languages |
| Cost | Free | Charged by Anthropic per use. Try a small file first |
| Leaves your computer | Nothing | Strategy and goal text, including the "It moves because" reasons. Names stay unless a goal mentions one. Job title and department go only for coaching questions |
| Weakness | English only. Misses links worded very differently | Needs a key from console.anthropic.com, and approval to send goals out |

Claude Opus 5.6 also needs an Anthropic account that allows 30 days of data retention. Stay
with one reader all year. Switching changes the results even when no goal has changed.

### Run it

Upload both files and choose **Start Analysis**. You can close the page while it runs. If it
stops, choose **Continue**: nobody already read is read or charged for again.

**Check the KPI list before you look at any score.** The first page shows every KPI the app
found. If one is missing or wrong, fix the file, choose **Strategy** at the top, remove the
old file, upload the new one and run again. Your goals stay loaded, so you need not upload
them again.

---

## 4. Read the results

Read from the whole group down to one person, in this order:

1. **Is anyone missing?** A yellow box at the top lists people the app could not read.
2. **Goals by link to the strategy.** How many goals would move a KPI (a direct link), sit in the
   same area (a partial link), or have no link. If more than half have no link, suspect the file before the people: add
   keywords and run again.
3. **Goals behind each KPI.** Which KPIs carry the most goals, and which have none. Choose
   a bar to see the goals themselves.
4. **Which teams serve which KPI.** Where the effort comes from. Choose a cell to see
   that team's goals. An empty cell matters only if that team should be helping.
5. **Line of Sight.** Who owns each KPI, and where the chain breaks.
6. **People.** Open one person to see the quoted words behind each link.

**Read the quotes, not just the number.** If a quote does not convince you, trust your own
judgement over the app's.

---

## 5. Act on what you find

| You see | It means | Do this |
|---|---|---|
| **No link found** | Nothing in the wording connects to a KPI | Ask which KPI it helps. If none, ask whether it is worth doing |
| **Partial link** | Right area, no result | Ask "What should change because of this work?" |
| **Copied down** | It repeats the goal above | Ask "What is your own part in this?" |
| **Drifted** | It names a goal above, but the words do not show how it helps | Ask them to finish: "If I achieve this, the goal above moves because..." |
| **Unlinked** | It connects to nothing above | Agree what it supports, or drop it |
| **No owner** | People contribute, but nobody answers for the KPI | Name one owner |
| **Several owners** | Nobody is clearly responsible | Agree on one |
| **In nobody's goals** | No goal touches this KPI | Name an owner, or note that it belongs to another group |
| **Not confirmed** | Only one person listed the shared work | Have both people talk, then list each other |
| **Needs a guardrail** | Chasing this target could harm something else | Agree what must not get worse |

### Connect the goals

An export from an HR system rarely says which goal supports which. To add that:

1. Open **Line of Sight** and choose **Download the goals to complete**. IDs and likely KPIs
   are already filled in.
2. Complete the green columns from the top of the organisation down. Each KPI needs one
   person marked Own.
3. Choose **Upload the completed file** and run it again.

These columns never change a score.

### Hold the conversations

Open **Team Reviews**. Each manager sees their people's goals and what to ask. For each goal:

1. Ask the questions and listen.
2. Choose **Keep**, **Change** or **Drop**.
3. If it changes, let the employee write the new wording in **In your own words**, then
   choose **Check my wording**. The app never writes the goal, because people act more on
   goals they wrote themselves.

![A manager's review of one person's goals](docs/images/team-review.png)

### Give frontline teams a card

For teams without a desk, choose **Make a team card** in a team's review. Agree up to three
goals with the team, in their language. Then choose **Print or save as PDF** for the
noticeboard or for phones. Fill in one box each week and talk about it for five minutes.
Leave out names.

### Save, then recheck

Open **Quarterly Check** and choose **Save check** when the reviews are done. Then choose
**Download the next goals file**: dropped goals are gone and agreed wording is in place. Next
quarter, update that file, choose **Upload updated goals**, and run it. The page shows what
changed, which KPIs gained or lost an owner, and what was agreed but not done.

---

## 6. Follow the yearly rhythm

| When | Do this | Who |
|---|---|---|
| Before goal setting | Agree the KPI list and keywords. Run last year's goals to find gaps | HR lead, strategy owner |
| Goals in draft | Run the drafts. Fix KPIs with no owner first, then connect the goals | HR lead, leadership team |
| Before sign-off | Review each person's goals and agree changes | Managers |
| At sign-off | Save the check. Make the team cards | HR lead, supervisors |
| Every week | Fill in the card together for five minutes | Frontline teams |
| Every quarter | Review, save the check, update the goals file, run again | Managers, then HR lead |
| Year end | Look at what moved over the year, and improve the KPI list for the next one | HR lead, leadership team |

**Start before goals are signed off.** That is when people are still willing to change them.

**Start small.** Run one department of 30 to 50 people through one quarter before a wider
rollout.

---

## 7. Who does what

On your laptop, you do the work in the app and everyone else works from what you show or send
them.

| Person | What they do | What you give them |
|---|---|---|
| You (HR lead) | Prepare the files, run the app, save the checks | The app |
| Leadership team | Agree the KPIs, and name an owner for each | The results page on screen, or the PDF report |
| Managers | Review goals with their people | Sit together at **Team Reviews**, or send their part of the Excel report |
| Frontline supervisors | Agree and update the team card | The printed card |
| HR raters | Check the app's judgement | The rating sheet, without names |

The PDF report opens with the same key figures and charts as the results page, ready to present.

The Excel and PDF reports contain names or codes, so send each person only what they may see.

**What to tell employees.** Before you use their goals, tell them what the app reads, that it
checks wording and not performance, who can see the results, and how to question them.

---

## 8. Check that you can trust it

Nobody has yet compared the app with experienced people. Do this once with your own goals
before you act on the scores:

1. Run about 150 real goals, without names.
2. On the dashboard, choose "Check it with two HR raters" and download the rating sheet.
3. Two HR partners each fill it in alone. Allow half a day. At least 50 goals must be rated
   by both.
4. Upload both sheets.

| Result | What to do |
|---|---|
| The app agrees with your raters | Use it for this strategy. Repeat when the strategy or the reader changes |
| The raters disagree with each other | Agree what counts as a link, then rate again |
| Do not rely on the scores yet | Look at the goals listed, add keywords, and run again |

---

## 9. When something goes wrong

| What you see | What to do |
|---|---|
| "SGAA needs Python" | Install the Python Install Manager (step 1 of [Install](#1-install-and-open-the-app)), then double-click Start SGAA again. |
| "The download did not finish" | Check your internet connection and try again. On a work laptop, ask IT whether Python may download packages from pypi.org. |
| The black window closes or shows an error | Double-click Start SGAA again. If it comes back, send a photo of the window to whoever supports the app. |
| The page says to double-click Start SGAA | The app was stopped, or you opened an old link. Start it again. |
| "No KPIs or priorities were found in the strategy" | Use the strategy template, or upload a document that lists them. |
| Most goals show "No link found" | Add keywords and run again. Some goals really have no link. |
| Some people are missing from the results | Their goal cells are empty, or the text is not in English and you used the built-in checker. |
| An analysis stopped halfway | Choose "Continue". |
| "An analysis is running in this workspace" | Wait for it, or stop it on the progress page. |
| The app asks again who reads the goals | This is normal after you close or reload the page. The app never saves your Anthropic key. |
| "Anthropic rejected this API key" | Check the key at console.anthropic.com, or use the built-in checker. |
| "The model ... is no longer available" | Set `SGAA_MODEL` to a current model (see [Settings](#settings)). Your key is probably fine. |

---

# Reference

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

**Line of sight, for each goal**

| Label | Meaning |
|---|---|
| Translated | Its own words, or its owner's reason, show how it moves what is above |
| Copied down | It repeats the goal above, with no target of its own |
| Drifted | It names something above, but does not show how it moves it |
| Unlinked | It connects to nothing |
| Not checked | The text could not be read |

A goal reaches the strategy only when every step above it is Translated. An owner's reason is
taken at their word, so check that you agree. These labels never change a score.

**The HR check** passes when the raters agree with each other (a kappa of 0.61 or more) and
the app agrees with them about as well (within 0.10).

---

## Sharing it with others

You do not need this on your laptop. If managers should open the app themselves one day, your IT
team can run it on a company server with Docker, which is free there:

```bash
docker compose -f deployment/docker/docker-compose.yml up -d --build
```

That version asks people to sign in. The first person to open it becomes the administrator and
adds the others. Editors see everything in a workspace. Managers see only the people who name
them in the Manager column, so two managers who share a name need codes. IT also needs to:

1. **Create the first account before opening it to anyone.**
2. **Put HTTPS in front of it.** Without it, passwords and goals cross the network
   unprotected. Point an HTTPS server on the same machine at `http://127.0.0.1:80` and have
   it send `X-Forwarded-Proto: https`.
3. **Keep the data on an encrypted disk, and back it up.** Goals and results are stored as
   plain text in the `sgaa-data` volume. Adding `-v` to `docker compose down` deletes them.
4. **Run one copy of the backend.** Two copies would not see each other's changes.

If the administrator forgets their password, this prints a temporary one:

```bash
docker compose -f deployment/docker/docker-compose.yml exec backend python reset_password.py "NAME"
```

**Before using real employee goals**, get a legal and data-protection review. The app now
keeps named people's goals and what was agreed about them. Decide who may see them, how
long to keep them, and how employees are told. Goal scoring of identifiable employees may
count as high-risk under the EU AI Act, so ask counsel before using it in EU countries.

There is no single sign-on, and no log of who looked at what.

---

## For developers

PROJECT_STATE.md says where the project stands, and DECISIONS.md says why it is built this way.

### Run it for development

Requires **Python 3.11+** and **Node.js 18+**.

**Terminal 1 — backend:**

```bash
cd Performance-Management
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r backend/requirements-dev.txt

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

### Settings

The app runs without any settings. To change one, copy the example file, edit it,
and start the app again:

```bash
cp .env.example .env
```

| Variable | Default | Purpose |
|---|---|---|
| `USE_MOCK` | `true` | `true` lets people without a key use the built-in checker. `false` requires a key. |
| `SGAA_MODEL` | not set | Adds another Claude model to the Setup screen and makes it the first choice. Use it when a newer Opus comes out. |
| `SGAA_DATA` | `data` folder | Where goals and results are saved when developing. The laptop version always uses `AppData\Local\SGAA`. |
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

### Run the checks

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
tests/test_laptop.py                   the double-click version, started for real
tests/test_access.py                   logins, separate workspaces, background runs
tests/test_reviews.py                  team reviews, team card, quarterly check
tests/test_cascade.py                  line of sight: cases with known answers
tests/test_frontend_contract.py        screens, server and this guide agree
tests/test_templates.py                the download templates, filled in and uploaded
tests/test_benchmark.py                the check against two HR raters
tests/test_alignment_analyzer.py       results format, coverage, batches
tests/test_recommendations.py          coaching questions and group summary
tests/test_strategy_synthesizer.py     reading strategies, company or department
tests/test_goals_table_processor.py    reading HR tables, seniority
tests/test_untidy_sheets.py            merged cells, shared names, odd CSVs, damaged files
tests/test_other_goal_sheets.py        goals sheets made for other tools
tests/test_document_processor.py       PDF, Word, PowerPoint and Excel files
tests/test_ordinary_files.py           strategies and goals laid out the way people write them
tests/test_excel_export.py             Excel and PDF reports
tests/test_pdf_charts.py               the PDF's charts match the results page
tests/test_no_private_files.py         no goals or strategy files in this public repository
tests/test_api_routes.py               the whole journey, upload to export
```

### API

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

### Project structure

```
Start SGAA.bat             starts the laptop version on Windows
start.py                   sets up its parts, then runs backend/laptop.py
tools/build_screens.py     rebuilds backend/screens; run it after changing frontend
backend/
  laptop.py                the whole app as one program, for one person
  screens/                 the built screens the laptop version serves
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

### Keeping real files out of this repository

This repository is public. Git ignores spreadsheets, PDFs, Word and PowerPoint files, and
a test fails if one gets in. Neither can stop a file added through the GitHub website, so
never upload one there. Keep real files outside this folder.

## License

Internal project. All rights reserved.
