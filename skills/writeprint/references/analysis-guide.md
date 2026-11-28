# Qualitative analysis guide

`analyze.py` measures; this step explains. Read `analysis/analysis.md` and every `analysis/sample_<channel>.md`
in full before writing anything. Work channel by channel, then note what is shared across channels.

## Rules for findings

- Back each finding with a count from the stats or with at least two of the person's own examples.
- Write patterns as templates with placeholders: `Fixed in <version>`, `@<Name> Could you ...`. Never copy other
  people's words, and never record who the person mentions or works with - only where in a text a mention sits.
- Weigh the latest two years most. When a habit changed (see "Change over the years"), describe the current habit
  and mention the old one only if drafts might drift back to it.
- Prefer "does X in 80% of cases" over "always". Rare forms (under 5%) are listed as "rare", not as options.
- Keep the person's own terms for things (product names, team names, jargon) - those are part of the voice.

## 1. Text types and the order of moves

Sort the sample into the 6-12 kinds of text the person writes in that channel (for example: report a result, ask
for information, explain a cause, decline or push back, status update, hand-over, summary of a discussion,
announcement, quick acknowledgement). For each type give its share, its usual opener, and the order of moves
(what comes first, second, last). This is the backbone of every draft: drafts fail most often by putting the
right content in the wrong order.

## 2. Thought process

- Where the main point sits (first sentence, after context, at the end).
- Evidence and opinion: do they state what they did or saw before concluding? How exact are they (versions,
  numbers, file names, dates)?
- Certainty: how they mark observation vs guess (which hedges, how many per text, one hedge per claim or more).
- Reasons: do requests and decisions come with a reason ("so that ...", "because ...")?
- Disagreement: how they say no, correct someone, or concede ("Yes, but ...", "That is not true.", a question).
- Next steps: do texts end with an action, an owner, a question, or nothing?

## 3. Cadence

- Sentence length mix (from the stats) and how it varies inside a text: short verdict then longer explanation, or
  even length throughout.
- **How sentences follow one another**: the links between sentences (but, so, also, then, which, this), whether a
  change of direction is marked, whether each sentence carries one statement, whether ideas are joined or split.
  Readers notice this first; describe it with examples.
- Paragraphing: one-line texts vs several short paragraphs; line breaks inside paragraphs; where lists appear and
  what goes in them (steps, findings, questions).

## 4. Vocabulary

- Favorite words and phrases (the "Yours" lists), and what they replace in other people's writing
  ("managed to" where others write "was able to").
- Words and phrases common around them that they avoid (the "Common for others" lists) - these become "never"
  rules when the person agrees.
- Register: plain or formal, technical density, abbreviations, idioms, English variant (US/UK spelling).
- Verbs for their typical actions (tested, checked, reproduced, confirmed, sent, agreed).

## 5. Interpersonal habits

- Addressing: greeting or not, name or mention at the start, in the middle, or not at all.
- Politeness markers: please, thanks, sorry - how often and in which spots.
- Directness: imperatives, questions, suggestions ("we should", "could you", "please make sure").
- Warmth and humor: emoji, exclamation marks, jokes - usually rare at work; record the exact rate.
- Closing: sign-off, signature, a question, or a plain stop.

## 6. Formatting and punctuation

Take the rates from the stats: lists, numbered steps, bold, headings, code, quotes, dashes, semicolons,
parentheses, colons before lists, contractions (which ones they use and which they write in full), capitalization
of list items, final period on one-line texts.

## 7. Threads and discussions

From the whole-thread part of the sample: how they follow up when nobody answers, how they restate a question,
how they summarize and close a discussion, how they hand over to someone else.

## 8. Before writing the profile

Show the person the 5-10 most distinctive findings, each in one plain sentence with a number or a short example.
Ask if anything feels wrong. Their corrections go into section 0 of the profile, with the data noted next to it
when the data disagrees.

## Common giveaways of AI drafts (check the person's data for each)

These are what people most often notice in blind tests. For each, find what the person does instead.
- Structure where the person writes prose: bullets, numbered steps, bold labels, "My questions are:" headers.
- Openers that narrate ("I checked ...", "Here is what I found") instead of leading with the result.
- Assistant phrases: "feel free to", "hope this helps", "let me know if you have any questions", "happy to help".
- Words the person never uses (the WATCH list) and words AI overuses (`ai_never`).
- Over-explaining: longer than the person's usual length for that text type; restating the question.
- Choppy text (many short dependent sentences) or one long sentence with several "and"s.
- Two hedges for one claim, or hedges on facts the person states flatly.
- Fronted purpose clauses ("To fix this, ...") where the person puts the purpose at the end.
- Subjective or emotional words where the person is neutral ("the right one" vs "the correct one").
