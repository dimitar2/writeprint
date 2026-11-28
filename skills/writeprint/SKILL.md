---
name: writeprint
description: >
  This skill should be used when the user asks to "clone my writing style", "learn how I write",
  "make a skill that writes like me", "build my writeprint", "analyze my writing voice", "create my voice
  profile from my Jira comments / Slack messages / emails", or wants drafts that sound like their own
  writing in a specific tool. It runs the whole process for one or more channels: collect the person's
  own texts, cut off AI-era text, measure habits, build a personal word list, write a personal voice
  skill, and verify it with blind tests.
metadata:
  version: "0.1.0"
---

# Writeprint

Build a personal voice skill from the person's own past writing, then prove it with blind tests: the person
picks their own text out of pairs, and the drafts are good when they can no longer tell.

The output is a personal skill (`<name>-voice`) with a profile per channel, a word list of every word the person
has used, data-driven style checks, and a checker script. Drafts made with it use only words the person has
used before, unless a new word cannot be avoided.

## Ground rules (apply throughout)

- **Only the person's own writing.** Build a profile only for the signed-in person, from texts they wrote.
  Decline to profile anyone else (a colleague, a manager, a public figure): that would be impersonation.
- **Other people's texts are a baseline, never a source.** They are used to see what is distinctive and to give
  context in tests. Never quote them in the profile and never analyze whom the person mentions.
- **No AI-era text.** Ask when the person started writing with AI help. Everything from that date on is excluded
  from style and word list, so AI wording never becomes part of the voice.
- **The holdout stays sealed** until the blind tests are finished: not read for the analysis, not in the word list,
  never shown to the drafting agent.
- **Data stays private.** Work data lives in a working folder (`writeprint-data/`), never inside the plugin and
  never published. Secrets and contact details are scrubbed on import. Blind-test pages are delivered as files,
  not published pages.
- **Evidence over impressions.** Every rule in the profile is backed by counts or by 2+ examples. When the
  person's preference contradicts the data, show the numbers; the person decides.

## Scripts

All scripts are in this skill's `scripts/` folder (in Claude Code also at
`${CLAUDE_PLUGIN_ROOT}/skills/writeprint/scripts`). Python 3.9+. Install the optional packages first:
`pip install -r scripts/requirements.txt` (lemminflect for English word forms, simplemma for other languages;
add `--break-system-packages` where pip requires it). Run every script with `--help` for details.

Keep everything for one person in one working folder:

```
writeprint-data/
  raw/<channel>/      connector pages and exports, as collected
  corpus/<channel>.jsonl   imported texts (import_*.py)
  data/               prepared texts, baseline, summary (prepare.py)
  analysis/           analysis.md, stats.json, checks.json, samples (analyze.py, sample.py)
  tests/              blind-test rounds (blindtest.py)
  personal/<name>-voice/   the personal skill being built
  NOTES.md            decisions: channels, ids used for "me", cut-off, quote style, rounds, open questions
```

Work where the tools are: run the scripts in the cloud workspace (or the local shell in Claude Code); when the
person has a folder connected, save the finished personal skill and the test pages there.

## Workflow

Track the steps with a task list. Update `NOTES.md` after each step so a later session can continue.

### 1. Setup interview

Ask the questions in `references/setup-interview.md` with AskUserQuestion (channels, language, AI cut-off date,
how they quote others, readability goal, skill name, where to save, helper agent). Confirm who "me" is in each
source (Jira account id, Slack user id, email addresses).

### 2. Collect texts, per channel

Follow the guide for each channel: `references/collect-jira.md`, `references/collect-slack.md`,
`references/collect-email.md`, or `references/collect-other.md`. Prefer the person's own connectors; fall back to
exports they place in a connected folder or attach. Collect the person's texts with their context (the thread or
the message they replied to), plus other people's texts from the same places for the baseline. Aim for 300+ texts
per channel; 100 is the practical minimum for a profile and blind tests.

### 3. Import and prepare

```
python3 scripts/import_jira.py  --channel jira  --me <account id> --json raw/jira/*.json --xml raw/jira/*.xml --out corpus/jira.jsonl
python3 scripts/import_slack.py --channel slack --me <user id> --export raw/slack/export.zip --out corpus/slack.jsonl
python3 scripts/import_email.py --channel email --me <address> --graph raw/email/*.json --out corpus/email.jsonl
python3 scripts/import_generic.py --channel <name> --me <name> --table raw/<name>/texts.csv --out corpus/<name>.jsonl
python3 scripts/prepare.py --corpus corpus/*.jsonl --cutoff <YYYY-MM-DD> --italic-quotes <none|long|all> --out-dir data
```

Check the printed counts with the person: texts per channel and year, the holdout size, what was excluded. If an
importer reports "nothing matched --me", fix the id before going on. If the Jira importer lists issues with more
comments than the connector returned, ask for an XML export of those issues (see `collect-jira.md`).

### 4. Analyze

```
python3 scripts/analyze.py --data data --out analysis [--easier]
python3 scripts/sample.py --data data --channel <channel> --n 150 --out analysis/sample_<channel>.md
```

Read `analysis/analysis.md` and every sample file in full, then do the qualitative analysis described in
`references/analysis-guide.md`: text types and the order of moves in each, thought process, cadence (how
sentences follow one another), vocabulary, interpersonal habits, and change over the years (the latest years
weigh most). Tell the person the five to ten most distinctive findings in plain words before writing the profile.

### 5. Word list

```
python3 scripts/build_lexicon.py --data data --out personal/<name>-voice/lexicon.json [--core-channels <list>]
```

Use `--core-channels` when a channel should count for vocabulary only (for example, a second tool the person
writes in rarely or differently).

### 6. Write the personal skill

Create `personal/<name>-voice/` from `references/profile-template.md`: `SKILL.md` (shared rules plus one profile
section per channel), `check_words.py` (copied from `scripts/`), `lexicon.json`, and `checks.json` (copied from
`analysis/`). Run the checker on 3 drafts of your own to make sure it works:
`python3 personal/<name>-voice/check_words.py --draft d.txt --channel <channel>`.

### 7. Blind tests

Follow `references/blind-test.md`. In short: `blindtest.py pick` → fill the facts-only briefs → the
`writeprint-drafter` agent writes drafts from the briefs and the personal skill only → `blindtest.py page` →
send the page with SendUserFile → the person pastes the results → `blindtest.py score` → turn every note and miss
into a rule in section 0 of the profile, and mechanical ones into `checks.json` → next round. Stop when the person
finds their own text in about 60% of pairs or fewer (50% is chance), when the holdout is used up, or when the
person is satisfied.

### 8. Finish and deliver

After the last round, fold the holdout back in: rerun `analyze.py --include-holdout` and
`build_lexicon.py --with-holdout`, update the numbers in the profile, then deliver as described in
`references/delivery.md` (Cowork: save the folder to the person's computer and show a skill card; Claude Code:
install the folder as a personal skill). End with a short summary: texts used per channel, test score per round,
the top rules, and how to refresh later (the `writeprint-refresh` skill).

## Using the finished skill

The personal skill drafts in the person's voice, runs the checker on every draft, and shows a line
`New words: ...` only when at least one new word remains. When the person corrects a draft, offer to add the
correction to section 0, and approved new words to `approved` in `lexicon.json`.

## Additional resources

- `references/setup-interview.md` - the questions to ask and what each answer changes
- `references/collect-jira.md`, `collect-slack.md`, `collect-email.md`, `collect-other.md` - getting the texts
- `references/analysis-guide.md` - the qualitative analysis: what to look for and how to write it down
- `references/profile-template.md` - the personal skill's SKILL.md template
- `references/blind-test.md` - running rounds, writing briefs, turning notes into rules
- `references/delivery.md` - saving and installing the personal skill
- `references/readability.md` - EFLAW and LIX, and how the targets are set
