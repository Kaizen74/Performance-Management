# Decisions

Every non-obvious choice, with the reason, newest first. The point is that a
future session (or a future you) can tell what was deliberate from what was
accidental.

---

## 2027-01-01 (second full mock test)

**A goal never vanishes or changes owner without a word.**
Each case ends in one of three ways: the goal is placed correctly, the upload page says what the
app assumed, or the upload stops and says what to fix. A name written once covers the rows below
it, with a note. A goal above every name, or a CSV row with a shifted column, stops the upload.

**People who share a name are told apart by their IDs.**
Only an ID for people counts. A plain "ID" column may number the rows, so it does not.

**Text from uploaded files stays text in the Excel report.**
A cell that starts with "=" used to become a live formula. Only the report's three averages are.

**Files over 500 people are refused at upload,** not after the analysis starts.

---

## 2027-01-01 (a KPI's own name)

**A goal that repeats a KPI's full name always links to that KPI.**
The built-in checker ignores everyday words such as "order", "open" and "new". A KPI made of them,
such as "Online orders", could therefore be named in full and still show "No link found". The whole
name now counts as evidence, and a stronger match elsewhere in the goal no longer hides it. Whether
the link is direct or partial still depends on the goal stating a result.

**A name that is one everyday word gives a partial link at most.**
A KPI called only "Quality" or "Growth" would otherwise claim goals that have little to do with it.

**The scoring version is 2.1.** The quarterly check says so when it compares with an older check.

---

## 2027-01-01 (goals sheets from other tools)

**If it is not clear whose goals they are, the upload stops.**
The app used to take the first heading containing a word such as "name". A sheet with "Owner" and
"Shared with (names)" therefore put goals under the wrong people without a warning. A wrong person
is worse than a refused file. Sheets with no name or ID column used to load with one "person" per
row; they are now refused too.

**A target in its own column joins a goal only when the goal has no number.**
Otherwise the goal would be marked down for lacking a target that the sheet does state.

---

## 2027-01-01 (charts in the PDF)

**The PDF draws the results page's charts itself, as shapes and text.**
No picture of the screen is taken, so the report stays sharp in print, can be searched, and needs
no new parts. The cost is the same counting in two languages, which a test holds together.

**Average alignment is gone from the PDF, as it already was from the screen.**
One average hid which KPIs have no goals. The reports also now say "Direct link" and "Partial
link", the words on screen, instead of "Would move a KPI" and "Same area only".

---

## 2027-01-01 (full mock test)

**Without an API key, perspective headings count only as a set.**
"Customer" or "People" alone can head any page. They mark a list of KPIs only when a document has
at least two such headings and one is a name scorecards use, such as Financial or Internal Process.

**A table in a document is read like a spreadsheet, and its rows are not counted twice.**
The words around it are still read, for the title, the vision and any other priorities. A line
that repeats a table row gives way to the row.

**A goals file with no goals column is refused.**
It used to be accepted and show everyone as having no goals, which looks like a finding.

**Only one copy of the laptop app can open the same data.**
Each copy keeps its own working memory, so two would save over each other. The first holds the
port and writes a note. The others wait for it and open it.

---

## 2027-01-01 (laptop version)

**The app is for one person on one laptop.**
The owner chose this. A double-click replaces Docker Desktop, which costs money in larger
companies. The server version stays for the day it is needed.

**No password on the laptop, but still a session.**
The Windows login protects it. The start program opens the browser with a one-time address
that signs the owner in. Without that, any website open in the browser could read the goals.

**The built screens are kept in the repository.**
Then the laptop needs only Python, not Node. A test fails if they fall behind the source.

**Exact versions of every part, and Python 3.11 to 3.14.**
One part does not support Python 3.15 yet. The start file fetches 3.13 by itself.

**The results page leads with one answer, then two pictures.**
How many goals would move a KPI, which KPIs have goals behind them, and which teams they come
from. The "Overall" band and average alignment score are gone: one figure hid both. Link
colours are the same everywhere, and each has a symbol and a word.

---

## 2027-01-01 (after Phase 3)

**The README is a user guide first.**
It follows the order people work in: install, try the example, run your own goals, act on
what you find, repeat. Scoring rules and developer notes come after. Bold words in the steps
are exactly what is on screen, and a test fails if a button is renamed without the guide.

---

## 2027-01-01 (Phase 3)

**The app asks and never writes goals.**
Suggested wording is gone from the screens, both reports and Claude's instructions. In the
experiment behind this, people acted less on goals written for them. Questions from Claude
are checked: anything that is not a question, or holds a figure nobody gave, is dropped.

**No ranking, and no bands for people.**
The list is in name order without scores. "Tier" counted people as high, moderate or low;
the same place now counts goals by their link. The Tier, Weighted Composite and Proposed
Adjustment columns are gone from Excel, and the tests that expected them were changed to
check that they stay out. Excel still holds each person's scores, as evidence.

**A manager's page shows no scores.**
It is for a conversation. A number beside a name would turn it into a verdict.

**The Manager column decides who sees whom.**
It is already in the goals file, so access stays right when teams change. The cost: a
manager's name must match, and two managers with one name must use codes.

**Administrators do not see goals by default.**
Running the app and reading people's goals are different jobs.

**One SQLite file, and no new software.**
It needs no database server, survives a restart, and is enough for an HR team. Goals are
stored as plain text, so the disk must be encrypted. Rejected for now: a separate database
server and company single sign-on, which need IT decisions.

**Runs carry on without the browser, and continue where they stopped.**
People already read are kept every ten, so nobody is paid for twice. Results on screen
stay until the new ones are complete, so a failed run loses nothing.

**Movement is counted in goals and KPIs.**
Showing a person gaining or losing points would be ranking by another name. Joiners and
leavers are left out of the comparison.

**The team card is printed by the browser.**
That way it works in any script. The PDF report's font covers only Latin letters.

---

## 2027-01-01 (after Phase 2)

**The repository stays public, so documents are blocked from it.**
The owner chose to keep it public. Git ignores every spreadsheet and document type except
four made-up test files, and a test fails if one is added anyway.

---

## 2027-01-01 (Phase 2)

**Line of sight never changes a score.**
Otherwise typing the right ID would raise someone's score. Scores rest on the goal's own
words. Only the advice changes: a goal with a clear path is no longer told "or drop it".

**Naming a parent is not proof.**
Each step up goes through the same quote check as a link to a KPI. If the words do not
show it, the owner can explain in "It moves because". The app accepts the reason only if
it refers to the goal above, and says it came from the owner.

**Shared work needs both sides.**
One-sided claims are listed as not confirmed. This stops people claiming partners who
have not agreed.

**A goal with its own target number is not a copy.**
The first version compared words only, so one changed number in a long goal was outvoted
by the shared words. Moving only the date still counts as a copy.

**The new columns are optional and share one template.**
A separate cascade file would have to be matched to the goals by hand. The app can hand
back an existing export with IDs and likely KPIs filled in.

**Goal IDs start at 101.**
G01 was easy to confuse with the G1, G2 that number each person's goals on the scorecard.

**Cells are read as typed.**
Employee codes such as 007 used to lose their zeros on upload.

**A test compares the screens with the server.**
It reads the screen code and checks every field, label and address against a real run.

---

## 2027-01-01 (before Phase 2)

**People choose the Claude model, and Opus comes first.**
The Setup screen offers the latest Opus and the latest Sonnet with their prices. One
choice is used for the whole run, so everyone's goals are read by the same model. The
list is fixed rather than "always the newest", because a new model can score
differently and the HR check would have to be repeated.

**Nothing in the app is specific to one company.**
Company values, business names, a department name and pay-grade bands had been built
into the code. They are gone. Department names are now read from the document itself,
and grade names come from the private `SGAA_GRADES` setting. Test data and examples
describe a made-up furniture retailer.

**Two templates, not one.**
A strategy changes yearly and goals change often, and usually different people fill
them in. Each has a worked example with comments, and a test checks that the app's
scores agree with those comments. Older layouts still work.

**Strategy files are read together.**
Each upload used to delete the one before, so only the last of five files counted.

---

## 2027-01-01 (Phase 1)

**The reader reports evidence, and fixed rules give the score.**
Claude and the built-in checker both return links, quotes and yes/no answers in the
same shape. `backend/scoring/rubric.py` does all the arithmetic. This replaces two
separate scorers that disagreed, and it means a score can always be explained.
Rejected: asking Claude for a score directly. It cannot be checked, and it drifts
when the model changes.

**No quote, no credit.**
`evidence.py` drops any link whose words are not really in the goal and in that KPI.
An AI reader can make a convincing case for a link that is not there.

**A direct link needs a stated result.**
"Hold 10 safety talks" is near a safety KPI but does not move it by itself, so it is
partial, however confident the reader is.

**Seniority, name and job title never affect a score, and every goal is read by the
same model.** Reverses the earlier choice of a stronger model for senior staff, which
held people to different standards. "Achievable" and "relevant" are left to the
manager, because the wording alone cannot show them.

**Unreadable goals are left out, not scored zero.**
Zero would say "bad goal" when the truth is "not assessed".

**The app adds nothing to the strategy.**
It used to fill empty perspectives with made-up objectives, and goals then scored
points against them.

**Predicted scores and invented figures are gone.**
Suggested wording leaves a blank wherever a number is unknown. Group summaries use
counted figures only.

**Control tests are a gate.**
The old scorer gave wrong answers to the same kinds of case. To check that they work, the new scorer was broken on
purpose in eight ways, and each break was caught. Never loosen one to make a build pass.

**The HR check uses weighted kappa, with a pass mark of 0.61.**
Plain percentage agreement looks high even for guesses. 0.61 is the usual line for
"substantial" agreement (Landis and Koch, 1977). The app must also come within 0.10 of
how well the two raters agree with each other. Fewer than 50 shared goals is never a pass.

**Several numbered goals in one cell are split.**
"1. ... 2. ... 3. ..." in one cell was scored as one goal, which hid weak ones. Rows
that have a KPI name keep their numbered list as one goal, so the SAP SuccessFactors
layout behaves as before.

**The radar chart became bars.**
It compared coverage with an "80%" benchmark that had no source, and averaged coverage
per person, so a well-covered strategy looked neglected. It now counts KPIs that appear
in at least one goal.

**Tests removed with the features they covered.**
- "Translation quality" scoring (11 tests). It produced fixed text and was part of the
  old scorer. The idea returns in Phase 2, done properly.
- Predicted gains, "SMART" rewrites, cited evidence, prioritising and coverage
  forecasts for recommendations. All rested on invented numbers.
- "Top performers" and "needs attention" lists. Never shown, and they ranked people.
- "Every perspective has objectives". It required the filler described above.

**pandoc comes from PyPI.**
`pypandoc_binary` carries its own copy, so Word files work the same in Docker and on
a laptop, with nothing extra to install.

**Containers listen on this computer only.**
The app has no login and shows the last upload to anyone who opens it.

---

## 2026-08-10

**Seniority is bucketed in one place, and "not stated" is its own group.**
The dashboard was treating missing seniority as "individual contributor" while
the Excel export dropped those people entirely — the same upload reported
different headcounts in different views. `frontend/src/lib/seniority.ts` is now
the single contract, and unknown seniority is reported honestly rather than
guessed. Rejected the alternative of defaulting unknowns to IC: it silently
overstates one group and hides missing HR data.

**The frontend trusts the backend's seniority values instead of re-deriving.**
The backend already emits exactly three canonical values. The frontend was
re-classifying them with 25+ fuzzy substring patterns (`gm`, `lead`, `head`),
which is fragile and duplicates logic. Fuzzy matching is kept only as a fallback
for free-text values from other sources.

**Python packaging patterns in `.gitignore` are anchored to the repo root.**
Unanchored `lib/` matches at any depth and was silently excluding
`frontend/src/lib/` — real source code would never have been committed.

**Docker health checks use stdlib `urllib`, not `requests`.**
`requests` was never in `requirements.txt`, so the health check could never
pass; because compose gates the frontend on `service_healthy`, the whole stack
failed to come up. Using the standard library removes the dependency entirely.

**`uuid` removed from `requirements.txt`.**
It is a Python standard-library module. The PyPI package of the same name is a
Python 2 backport that can shadow it and break installs.

**One font family, and tokens that describe reality.**
A "Clash Display" family was configured but never loaded or referenced, so every
`font-display` class silently fell back to the system stack. Removed rather than
loaded: a second webfont costs load time and the app is data-dense, where a
display face adds little. Brand colour tokens were rewritten to match the blue
the app actually uses.

**Status docs consolidated into `PROJECT_STATE.md`.**
`RESUME.md` claimed work was at "Milestone 2" long after everything shipped, and
`SESSION_NOTES.md` described a Node/Express backend that was never built. Three
overlapping, contradictory files is worse than one accurate one.

**Coherence and quadrant analysis is computed server-side for both paths.**
The Claude-powered path never returned `coherenceIndex` or per-goal quadrant
classification, so the app's headline features silently vanished whenever a real
API key was used. `AlignmentAnalyzer` now derives them when the client does not
supply them, keeping both paths schema-identical.

**Recommendation evidence cites frameworks, not invented statistics.**
The offline engine attributed specific made-up percentages to Harvard Business
Review and MIT Sloan. Replaced with principle-level grounding in real published
work (Locke & Latham, Doerr, Kaplan & Norton). A fabricated citation in an HR
deliverable is a credibility risk with no upside.

**Recommendations are treated as drafts the employee adapts.**
Goal-commitment research finds that goals written *for* someone undermine
ownership unless they adapt them. Every recommendation now says so explicitly.

---

## Earlier

**Goal document cap raised from 15 to 500.**
The tool is used for portfolio-level reviews across a whole department, not a
handful of files. Analysis runs 5 documents at a time to respect API rate limits.

**Mock/offline analyzer kept as a first-class path, not test scaffolding.**
It lets someone trial the entire workflow at zero cost and with no API key,
which is how most evaluations start.

**Model tier is chosen by employee seniority.** *(Reversed 2027-01-01.)*
Senior employees' goals get the stronger model; everyone else gets the faster,
cheaper one. Keeps portfolio-scale runs affordable without flattening quality
where it matters most.

**API keys are never persisted server-side.** *(The browser did save them until 2027-01-01.)*
Entered in the UI, held in browser memory, sent per request, discarded. Avoids
becoming a credential store.
