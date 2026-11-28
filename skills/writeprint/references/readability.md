# Readability: EFLAW and LIX

Both scores go down as text gets easier. They count only words and sentences, so they work on short work
messages, where syllable-based formulas (Flesch) swing wildly on a single long word or product name.

## EFLAW (English)

McAlpine EFLAW = (words + words of 3 letters or fewer) / sentences.

| Score | Meaning |
|---|---|
| 20 or less | very easy |
| 21-25 | quite easy |
| 26-29 | a little difficult |
| 30 or more | hard to read |

It rewards short sentences and penalizes filler made of small words ("of the", "it is", "in a", "to be").
Designed for readers of English as a second language, which suits international teams.

## LIX (other languages)

LIX = words / sentences + 100 x (words longer than 6 letters) / words.

| Score | Meaning |
|---|---|
| under 30 | very easy |
| 30-39 | easy |
| 40-49 | medium |
| 50-59 | difficult |
| 60 or more | very difficult |

Works for any language written with spaces between words. Compare a person only with themselves and with others
in the same language: typical values differ by language (German and Finnish run higher than English).

## How the scripts count

- Each line and each list item is its own sentence, so lists do not inflate the score.
- Numbers, versions and dates (`9.34.03110`, `2026-03-01`) count as one ordinary word.
- Code, quotes from others, links and mentions are left out before scoring.
- Texts under 15 words are not scored.

## Targets

`analyze.py` stores the person's median, 75th and 90th percentile per channel. The checker warns at the 90th
percentile (harder than 9 in 10 of their own texts), or at the easy boundary (EFLAW 26, LIX 40) with `--easier`. A warning means:
shorten the longest sentence or cut filler, not rewrite the voice.
