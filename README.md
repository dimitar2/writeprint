# Writeprint — Individual Writing Cloner

**Clone your own writing voice into a personal skill for Claude, and prove it with blind tests.**

Writeprint reads what you wrote in Jira, Slack, email or any other tool, measures how you write (vocabulary,
cadence, the order you put things in, punctuation, how you ask and push back), and turns it into a personal
skill, `<your-name>-voice`. Drafts made with that skill use only words you have used before, follow your habits per
tool, and are checked by a script before you see them.

Then it tests itself: you get pairs of texts, one yours and one drafted blind by a separate agent from a few facts,
and you pick the one you wrote. Your notes on what gave a draft away become rules. The profile is done when you can
no longer tell.

Works for any person, any language (English gets word forms and EFLAW; other languages use lemmas and LIX), and
several channels per person.

## What you get

```
<name>-voice/
  SKILL.md        your profile: personal rules, shared habits, one section per channel
  check_words.py  checks a draft: new words, words you never use, readability, style habits
  lexicon.json    every word (and word form) you have used, plus words to avoid
  checks.json     rules measured from your texts, plus rules from your blind-test notes
```

Example checker output for a draft that does not sound like you:

```
NEW: delved, seamless
WATCH: delved, seamless
NAMES?: (none)
SEEN (allowed, rarer): (none)
READABILITY: EFLAW 18.2 - very easy (warn at 25, your usual 19.5; lower is easier)
STYLE: em/en dash - you never use it; use a spaced hyphen ' - '; greeting - you open with one in 0.5% of texts here; 'feel free to' - you never write this
```

## How it works

1. **Setup** - which tools, which language, when you started writing with AI help (everything after that date is
   ignored, so AI phrasing never becomes "your" style), how you quote others.
2. **Collect** - your texts and their context, through your own connectors (Atlassian, Slack, Microsoft 365) or
   exports (Jira XML, Slack export, .eml / .msg / .mbox, CSV). Other people's texts serve only as a comparison
   baseline.
3. **Prepare** - clean up quotes, code, links and signatures; remove secrets and contact details; set aside a sealed
   holdout for the blind tests.
4. **Analyze** - numbers per channel (length, sentence length, readability, structure, openers, punctuation,
   contractions, favorite and avoided phrases, change over the years) and a close reading of samples and whole
   threads (text types, the order of moves, how sentences follow one another, how you handle certainty).
5. **Word list** - every word you used, with all its forms; words that people around you use but you never do;
   words AI overuses that you never use.
6. **Personal skill** - written from a template, with the checker.
7. **Blind tests** - rounds of pairs until you find your own text in about half of them.
8. **Deliver** - saved to your computer and installed as a skill.

Later, `writeprint-refresh` adds new texts or a new channel without starting over.

## Install

**Claude Code**

```
/plugin marketplace add dimitar2/writeprint
/plugin install writeprint@writeprint
```

**Cowork (Claude desktop app)** - add the plugin from this repository, or upload the packaged `.plugin` file from
the releases page.

Python 3.9+ is needed for the scripts. Optional packages (the scripts work without them, with simpler word
matching):

```
pip install -r skills/writeprint/scripts/requirements.txt
```

Then ask: *"Clone my writing style from my Jira comments and Slack messages."*

## Contents

| Path | What it is |
|---|---|
| `skills/writeprint/` | The main skill: the whole process, with reference guides and scripts |
| `skills/writeprint/scripts/` | Importers (Jira, Slack, email, generic), prepare, analyze, sample, word list, checker, blind tests |
| `skills/writeprint-refresh/` | Add new texts or a new channel to an existing personal skill |
| `agents/writeprint-drafter.md` | The helper agent that drafts blind-test texts from facts only, never seeing your originals |
| `tests/` | Synthetic fixtures (fictional people) and an end-to-end test: `python3 tests/run_tests.py` |

## Privacy

- Writeprint builds a profile only of the person using it, from their own texts. It declines to profile anyone else.
- Your texts and the working data stay in a folder you choose. Nothing is published; blind-test pages are local
  files. Do not commit `writeprint-data/` or your personal skill to a public repository.
- Secrets (passwords, tokens, keys, connection strings) and email addresses and phone numbers are removed on import.
- Colleagues' texts are used only as an anonymous comparison baseline and as context in tests; the profile never
  quotes them or records who you talk to.

## Readability

English uses McAlpine **EFLAW** = (words + words of 3 letters or fewer) / sentences: 20 or less is very easy, 21-25
quite easy, 26-29 a little difficult, 30+ hard. Other languages use **LIX** = words / sentences + 100 x long words
(over 6 letters) / words. Both count words and sentences only, so they stay stable on short work messages. The
checker warns when a draft is harder than your own usual level (or than "easy", if you choose to aim a bit easier).

## Supported sources

| Channel | Connector (yours) | Export files |
|---|---|---|
| Jira | Atlassian connector (issues, comments) | Jira XML export |
| Slack | Slack connector (your messages, threads) | Workspace export .zip |
| Email | Microsoft 365 / Outlook connector (Sent Items) | .eml, .msg, .mbox, Microsoft Graph JSON |
| Anything else | - | .txt / .md / .html files, CSV or JSON lines |

## License

MIT - see [LICENSE](LICENSE).

## Credits and Attribution

This project is based on MYNAH, originally created and published by Percona Lab.
The original project is licensed under the MIT License.
This version includes independent modifications, improvements, and additional functionality.
The original copyright notice and MIT License are retained. All original work remains attributed to its respective author(s).

Authors:
- Claude (Anthropic) – AI-assisted code generation and development
- dimitar2 – Project direction, review, and integration
