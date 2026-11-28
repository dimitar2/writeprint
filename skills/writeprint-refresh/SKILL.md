---
name: writeprint-refresh
description: >
  This skill should be used when the user asks to "refresh my writeprint", "update my writing style",
  "update my word list", "add Slack (or email, Jira, another tool) to my voice", "add new texts to my
  style profile", or "re-run the analysis" for a personal voice skill that was built with the writeprint
  skill. It adds new texts or a new channel, rebuilds the word list and checks, and updates the personal
  skill without starting over.
metadata:
  version: "0.1.0"
---

# Writeprint refresh

Update an existing personal voice skill (`<name>-voice`) built with the `writeprint` skill. The scripts and the
reference guides are in the `writeprint` skill's folder (`../writeprint/scripts`, `../writeprint/references`; in
Claude Code also `${CLAUDE_PLUGIN_ROOT}/skills/writeprint/`). The ground rules of `writeprint` apply unchanged:
only the person's own writing, no AI-era text, private data, evidence over impressions.

## 1. Find the existing work

Ask where the `writeprint-data/` folder and the `<name>-voice/` skill folder are (usually side by side in a
connected folder). Read `writeprint-data/NOTES.md` for the channels, the ids used for "me", the cut-off date, the
quote style and the test history. If the working data is missing, explain that the analysis must be rebuilt from
the sources, and run the `writeprint` workflow with the decisions in NOTES.md and the existing profile as a
starting point.

## 2. Decide what changes

Ask (AskUserQuestion) which of these the person wants:
- **New texts in existing channels**: only texts dated before the cut-off can be added. If the person says some
  newer texts were written without AI help, they may move the cut-off; record that in NOTES.md. Otherwise new texts
  after the cut-off can only be used for the word list if the person confirms each source is their own unassisted
  writing.
- **A new channel**: run the setup questions for that channel only (language, quoting, ids), then collect it.
- **Rules only**: corrections collected while using the skill. Skip to step 5.

## 3. Collect and import

Follow the collect guide for each channel. Import into `corpus/<channel>.jsonl` (re-importing a whole channel is
fine; ids deduplicate). Then prepare again, keeping the existing holdout:

`python3 <scripts>/prepare.py --corpus corpus/*.jsonl --cutoff <cut-off> --italic-quotes <as before> --keep-holdout data/summary.json --out-dir data`

A new channel gets a fresh holdout; existing channels keep theirs, so used test texts never come back.

## 4. Re-measure

1. Copy `analysis/checks.json` to `analysis/checks_before.json`, then run `analyze.py` (with `--include-holdout`
   if the tests for those channels are finished; keep `--easier` if it was used). `custom` and `enable` survive.
2. Compare: for existing channels, list what moved (length, readability, contractions, new rules, dropped rules).
   Report only real changes, in plain words.
3. For a new channel: sample it (`sample.py`), do the qualitative analysis (`references/analysis-guide.md`) and
   write its profile section from the template.
4. Rebuild the word list: `build_lexicon.py` (`--with-holdout` when tests are finished). Keep the `approved` list
   from the old `lexicon.json`: copy it into the new file.

## 5. Update the personal skill

- Update the numbers, text types and vocabulary in the changed channel sections; add new sections for new channels.
- Add collected corrections to section 0, each with an example.
- Copy the new `lexicon.json` and `checks.json` into the skill folder, and the latest `check_words.py` from the
  scripts folder.
- For a new channel, offer a short blind test (5-8 pairs, `references/blind-test.md`).
- Deliver as in `references/delivery.md`. In Cowork, propose `edits` to the saved skill (read its current SKILL.md
  first) rather than a new skill.

## 6. Record

Add a dated entry to NOTES.md: what was added (texts per channel and period), what changed in the profile, new
test scores.
