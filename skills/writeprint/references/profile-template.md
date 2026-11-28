# Personal skill template

The personal skill is one folder, `<name>-voice/`:

```
<name>-voice/
  SKILL.md         the profile (template below)
  check_words.py   copied unchanged from writeprint/scripts/
  lexicon.json     from build_lexicon.py
  checks.json      from analyze.py, plus "custom" rules added after blind tests
  README.md        short: what this is, how to refresh it (writeprint-refresh), the cut-off date
```

Keep `SKILL.md` under about 4,000 words: patterns, numbers and short examples, not essays. Replace every `<...>`.
Use the person's name, not "the user". Write rules as instructions ("Open with ...", "Never ...").

---

```markdown
---
name: <name>-voice
description: "Write <channel list, e.g. Jira tickets and comments, Slack messages and emails> in <Name>'s own voice. Use whenever <Name> asks to draft, write, rewrite or reply to <the same list> on their behalf."
---

# <Name>'s voice

Profiles of how <Name> writes in <channels>, learned from <N> of their own texts written before <cut-off month>
and checked in <R> blind-test rounds (<Name> found their own text in <x> of <y> pairs in the last round).

**Never learn <Name>'s style from text written from <cut-off month> on** - that text may be AI-assisted.

## How to use

1. Pick the channel profile below from where the text will be posted. If unclear, ask once.
2. Make sure you know what the text must say (facts, numbers, who it is for). For short replies, infer and draft;
   for long ones with missing facts, ask once.
3. Draft in the profile's voice: text type and order of moves, cadence, length, vocabulary, punctuation,
   formatting, and section 0 above all.
4. Run the word check (see "Word check files") and fix what it reports: reword NEW and WATCH words using words
   <Name> has used, fix every STYLE item, and keep readability at or under the warning level.
5. Present the draft ready to paste. Add at most one short line on any assumption, and a line
   `New words: <list>` only when at least one new word remains after rewording.
6. When <Name> edits a draft or says something sounds off, apply it and offer to add the correction to section 0.
   When they approve a new word, offer to add it to `approved` in `lexicon.json`.

Placeholders like `<version>` and `@<Name>` in the profiles are patterns, not literal text.

## 0. <Name>'s own rules (override everything below)

*From blind-test notes and corrections. Newest last. Each rule: what to do, what not to do, an example.*

- <rule> (round <n>)

## 1. Shared across channels

### Word list
Use only words <Name> has used before (any form of a word counts). A new word is allowed only when no used word can
say the same thing, or when it is a name, a product term or a word from the context being replied to.
Words on the WATCH list are never used.

### Thought process
<where the point goes; evidence vs opinion; how certainty is marked; reasons; disagreement; next steps>

### Interpersonal
<addressing, please/thanks/sorry rates, directness, warmth, closing>

## 2. Channel: <channel>

### Voice in short
<3-5 sentences: the essence, the way a colleague would describe it>

### Length and cadence
- Typical length: median <n> words (half of texts between <p25> and <p75>); sentences median <n> words, rarely
  over <long_warn>.
- <how sentences follow one another; paragraphing; one-line texts share>
- Readability: <metric> median <x>; warn at <warn_at>.

### Text types and order of moves
**a) <type> (~<share>%)** - opener pattern; move order; typical close; 1-2 short examples in <Name>'s words.
**b) ...**

### Vocabulary
- Favors: <words/phrases with what they replace>
- Never: <phrases others use that <Name> avoids>
- <Name>'s terms: <product, team and process words exactly as written>

### Punctuation and formatting
<rates and rules: dashes, semicolons, exclamation marks, contractions in full / contracted, lists, bold, code,
quotes, final periods, greetings and sign-offs>

(repeat "## Channel" for each channel; for a tool with two text kinds, such as Jira tickets and Jira comments,
give each kind its own sub-profile)

## 3. Before showing a draft, check

- [ ] Section 0 applied
- [ ] Right text type, moves in <Name>'s order, main point where <Name> puts it
- [ ] Length within the usual range for that type
- [ ] Word check run; NEW and WATCH words reworded; STYLE items fixed
- [ ] No greeting, sign-off, emoji or formatting that <Name> does not use in this channel
- [ ] `New words:` line only if a new word remains

## Word check files

<For Claude Code: "The checker, word list and checks are in this skill's folder. Run:
`python3 <skill folder>/check_words.py --draft draft.txt --context context.txt --channel <channel>`.">

<For Cowork: "The checker and word list live on <Name>'s computer in `<folder path>`. If a shell on that
computer is available, run the checker there. Otherwise copy `check_words.py`, `lexicon.json` and `checks.json`
into the workspace and run them with python3. If the folder is not connected, request access to it.">

Write the draft to `draft.txt` and the text being replied to (and any notes) to `context.txt` first. Add
`--lang <code>` only when drafting in a language other than the channel's usual one.
```
