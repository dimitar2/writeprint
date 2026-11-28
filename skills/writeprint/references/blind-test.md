# Blind tests

A round shows the person pairs of texts: one they wrote (from the sealed holdout) and one written by an agent from
a facts-only brief using the personal skill. They click the one they wrote and note what gave the draft away. The
notes become rules. The goal is about 50% (they cannot tell); 60% or less over 20+ pairs is a good result.

## Round size

- Round 1: 10-12 pairs across all channels (`--n 12`).
- Later rounds: 5-8 pairs, after the profile was updated with the previous notes.
- The default holdout is 18 texts per channel; once used, a text never returns to a test.
- Stop when the target is reached, the holdout is used up, or the person is satisfied.

## 1. Pick

`python3 scripts/blindtest.py pick --data data --dir tests --round <r> --n <n>`

`items.json` holds the originals: read it yourself to write the briefs, but never pass it, `data/`, `corpus/` or
`raw/` to the drafting agent.

## 2. Write the briefs

Fill each entry in `tests/round<r>/briefs.json`:
- `facts`: what the text must say, as short neutral notes - the content, not the wording. Keep numbers, versions,
  names of things and the decision. Leave out the person's phrasing, order of sentences, openers, distinctive
  words, punctuation and formatting. Bad: "Opens with 'Fixed in 4.2' then explains". Good: "fix is in version 4.2;
  cause was a timeout in the export; the other client needs an update too".
- `addressee`: who the text is for and whether it mentions them (for example "replies to @<Name>").
- `quotes`: anything the original quotes from someone else, copied as is (quotes are not the person's words).
- Keep `length_hint` as generated.
Never put the original text in a brief.

## 3. Drafts

With the helper agent (agreed in setup): launch `writeprint-drafter` with
- the personal skill folder (`personal/<name>-voice/`),
- the briefs file (`tests/round<r>/briefs.json`),
- the output file (`tests/round<r>/drafts.json`).
It returns only when the drafts are written and checked.

Without the agent: write the drafts in this conversation from the briefs and the personal skill only, and tell the
person the round is weaker because this conversation has seen the originals.

## 4. Page

`python3 scripts/blindtest.py page --dir tests --round <r>`

Send `tests/round<r>/blind_test.html` with SendUserFile (it opens in the side panel; in Claude Code give the path
to open in a browser). Do not publish it as a web page: it holds the person's texts and colleagues' messages.
Ask the person to paste the copied results into the chat. Never reveal the key before they answer.

## 5. Score and learn

Save the pasted text to `tests/round<r>/results.txt`, then
`python3 scripts/blindtest.py score --dir tests --round <r> --results tests/round<r>/results.txt`.

Report the score plainly (found own / answered, and all rounds so far). Then, for every pair:
1. Put the original and the draft side by side (yourself, not in the chat unless the person wants it).
2. Name the concrete differences: order of moves, opener, length, a word, a link between sentences, formatting,
   politeness, certainty.
3. Turn the person's note and the differences into rules:
   - Section 0 of the personal skill: one bullet per rule, in the person's terms, with do / don't and a short
     example, tagged with the round.
   - `checks.json` > `custom` for anything mechanical: `{"pattern": "(?i)\\bhandful\\b", "message": "'handful' - not
     your word", "source": "round 1"}`. Optional built-in checks can be switched on with
     `"enable": ["repeated_connectors", "double_hedge", "mixed_bullet_case", "inline_numbering"]` at the top level
     of `checks.json` or inside a channel.
4. When the person picked the draft and their note criticizes their own original, show them what they actually
   wrote and how often (from the data). Their decision wins; record it either way. People often prefer a cleaner
   version of their own style - that is fine, as long as it is a choice.
5. Check every new rule against the data: a rule that would flag 20% of the person's own texts is too broad.
   Run the checker on a few of their own texts after adding mechanical rules.

Summarize what changed in the profile (3-6 bullets), then offer the next round.

## After the last round

Rerun `analyze.py --include-holdout` and `build_lexicon.py --with-holdout`, copy the new `lexicon.json` and the
regenerated `checks.json` channel sections into the personal skill (keep `custom` and `enable`), and update the
numbers in the profile.
