# Project State

**The single source of truth for where this project stands.** If this file and
anyone's memory disagree, this file wins.

- **Last updated:** 2027-01-01
- **Branch:** `claude/build-sgaa-app-01D4Ve5ACzbQiBeJk4yqcvfZ`
- **Status:** Phases 1 and 2 are built. The app is ready to trial with practice data on one
  computer. It is not ready for real decisions or for sharing on a network.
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

## Not verified yet

1. **Claude with a real key.** Tests use a stand-in for Anthropic's server. Try a few
   goals with a real key before a large run.
2. **Agreement with people.** Needs about 150 anonymised goals and two HR partners.
   Until then, treat scores as a first look. The same goes for the line-of-sight labels,
   which HR raters have not checked either.

---

## Known limitations

1. **One person at a time.** Uploads live in memory in `backend/api/routes.py`. A
   second person's upload replaces the first. There are no logins.
2. **Large files run in one go.** There is no queue, so the browser tab must stay open.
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

Not started. Each needs the owner's go-ahead.

- **Phase 3:** coaching prompts, manager and frontline versions, quarterly recheck,
  logins, separate workspaces, background runs, and removing the ranked employee list.
