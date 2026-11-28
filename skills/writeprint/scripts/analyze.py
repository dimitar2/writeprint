#!/usr/bin/env python3
"""Measure the person's writing habits per channel and turn the clear ones into automatic checks.

  python3 analyze.py --data data --out analysis [--recent-months 24] [--easier]

Reads data/mine.jsonl and data/baseline.jsonl (from prepare.py). Holdout and excluded texts are never used.
Writes, per run:
  analysis/analysis.md   human-readable report (read it before writing the profile)
  analysis/stats.json    all numbers
  analysis/checks.json   rules for check_words.py, derived from the data (edit or extend by hand;
                         rules added after blind tests go into "custom")

Numbers come from the latest --recent-months before the cut-off when there are at least 150 texts there,
otherwise from all years. --easier sets the readability warning to the "easy" boundary instead of the
person's own 90th percentile (for people who want to write a bit more plainly than they used to).
"""
import argparse
import collections
import json
import math
import os
import re
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_common import (read_jsonl, words, sentences, readability, GREETINGS, SIGNOFFS)  # noqa: E402

EN_CONTRACTIONS = [("don't", "do not"), ("doesn't", "does not"), ("didn't", "did not"), ("isn't", "is not"),
                   ("aren't", "are not"), ("wasn't", "was not"), ("weren't", "were not"), ("can't", "cannot"),
                   ("couldn't", "could not"), ("won't", "will not"), ("wouldn't", "would not"),
                   ("shouldn't", "should not"), ("haven't", "have not"), ("hasn't", "has not"), ("it's", "it is"),
                   ("i'm", "i am"), ("i've", "i have"), ("i'll", "i will"), ("i'd", "i would"), ("we're", "we are"),
                   ("we've", "we have"), ("we'll", "we will"), ("you're", "you are"), ("you'll", "you will"),
                   ("that's", "that is"), ("there's", "there is"), ("let's", "let us"), ("what's", "what is")]
EN_FUNCTION = ("also still just already only actually though so even then now yet as since because which that this "
               "it there we i you our us my me please could would should might may can will must however but "
               "although thus therefore indeed perhaps probably likely seems unfortunately simply instead otherwise "
               "anyway rather quite very really basically currently additionally furthermore moreover overall "
               "essentially specifically definitely certainly obviously clearly hopefully ok okay thanks").split()
EN_HEDGES = ['probably', 'maybe', 'perhaps', 'possibly', 'likely', 'might', 'seems', 'seem', 'i think', 'i suppose',
             'i believe', 'i guess', 'i assume', 'apparently', 'not sure', 'as far as i know', 'if i remember correctly']
EN_ASSISTANT = ["hope this helps", "i hope this", "feel free to", "don't hesitate", "do not hesitate", "happy to help",
                "great question", "let me know if you have any questions", "i'd be happy to", "i would be happy to",
                "thanks for reaching out", "thank you for reaching out", "please note that", "it's worth noting",
                "it is worth noting", "in summary", "to summarize", "in conclusion", "i understand your concern",
                "rest assured", "at the end of the day", "moving forward", "going forward", "circle back",
                "touch base", "deep dive", "just to clarify", "i wanted to follow up", "hope you're doing well",
                "hope you are doing well", "hope you are well", "hope this finds you well", "best regards",
                "kind regards", "cheers"]
EMOJI = re.compile('[\U0001F300-\U0001FAFF\u2600-\u27BF\U0001F000-\U0001F2FF]' + r'|(?<![\w:]):[a-z][a-z0-9_+\-]{1,30}:(?![\w:])')


def pct(xs, q):
    if not xs:
        return 0
    xs = sorted(xs)
    k = (len(xs) - 1) * q
    f, c = math.floor(k), math.ceil(k)
    return xs[f] if f == c else xs[f] + (xs[c] - xs[f]) * (k - f)


def dist(xs):
    if not xs:
        return {}
    return {'n': len(xs), 'median': round(st.median(xs), 1), 'mean': round(st.mean(xs), 1),
            'p10': round(pct(xs, .1), 1), 'p25': round(pct(xs, .25), 1), 'p75': round(pct(xs, .75), 1),
            'p90': round(pct(xs, .9), 1), 'p95': round(pct(xs, .95), 1)}


def norm_tokens(text):
    out = []
    for w in words(text):
        out.append(w.lower())
    return out


def ngrams(tokens, n):
    return [' '.join(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


def log_odds(mine_counts, base_counts, prior_strength=500.0):
    """Log-odds ratio with an informative Dirichlet prior (Monroe et al. 2008). Returns {term: z}."""
    n1, n2 = sum(mine_counts.values()), sum(base_counts.values())
    if not n1 or not n2:
        return {}
    allc = collections.Counter(mine_counts) + collections.Counter(base_counts)
    tot = sum(allc.values())
    a0 = prior_strength
    out = {}
    for w, c in allc.items():
        a = a0 * c / tot
        y, x = mine_counts.get(w, 0), base_counts.get(w, 0)
        d = math.log((y + a) / (n1 + a0 - y - a)) - math.log((x + a) / (n2 + a0 - x - a))
        out[w] = d / math.sqrt(1 / (y + a) + 1 / (x + a))
    return out


def channel_stats(texts, base, lang, years):
    """texts: list of dicts from mine.jsonl (own_md, lex, created). base: list of baseline lex strings."""
    en = lang.startswith('en')
    R = {}
    lex = [t['lex'] for t in texts]
    md = [t['own_md'] for t in texts]
    wc = [len(words(x)) for x in lex]
    R['texts'] = len(texts)
    R['words_total'] = sum(wc)
    R['words_per_text'] = dist(wc)
    S = [s for x in lex for s in sentences(x)]
    SL = [len(words(s)) for s in S]
    R['sentence_words'] = dist(SL)
    R['sentence_words']['pct_le6'] = round(100 * sum(x <= 6 for x in SL) / max(1, len(SL)), 1)
    R['sentence_words']['pct_ge25'] = round(100 * sum(x >= 25 for x in SL) / max(1, len(SL)), 1)
    R['sentences_per_text'] = dist([len(sentences(x)) for x in lex])
    per_text_median = [st.median([len(words(s)) for s in sentences(x)]) for x in lex if len(sentences(x)) >= 4]
    R['per_text_median_sentence'] = dist(per_text_median)
    BS = [s for x in base for s in sentences(x)]
    R['baseline'] = {'texts': len(base), 'words_per_text_median': st.median([len(words(x)) for x in base]) if base else None,
                     'sentence_words_median': st.median([len(words(s)) for s in BS]) if BS else None}
    rd = [readability(x, lang) for x in lex]
    rd = [r for r in rd if r]
    R['readability'] = {'metric': rd[0][0] if rd else ('EFLAW' if en else 'LIX'), **dist([r[1] for r in rd])}
    if base:
        brd = [readability(x, lang) for x in base]
        brd = [r[1] for r in brd if r]
        R['readability']['baseline_median'] = round(st.median(brd), 1) if brd else None

    # structure
    def share(pred, xs=md):
        return round(100 * sum(1 for x in xs if pred(x)) / max(1, len(xs)), 1)
    R['structure_pct_of_texts'] = {
        'bullets': share(lambda x: re.search(r'(?m)^\s*[*\-•]\s+\S', x) is not None),
        'numbered_list': share(lambda x: re.search(r'(?m)^\s*\d+[.)]\s+\S', x) is not None),
        'bold': share(lambda x: '**' in x),
        'headings': share(lambda x: re.search(r'(?m)^#{1,6}\s', x) is not None),
        'code': share(lambda x: '[CODEBLOCK]' in x or '`' in x),
        'quotes_others': share(lambda x: '[QUOTE]' in x or '[ITALIC_QUOTE]' in x),
        'multi_paragraph': share(lambda x: '\n\n' in x.strip()),
        'single_line': share(lambda x: '\n' not in x.strip()),
        'starts_with_mention': share(lambda x: x.lstrip().startswith('@MENTION')),
        'has_mention': share(lambda x: '@MENTION' in x),
        'ends_with_question': share(lambda x: x.rstrip().endswith('?')),
        'last_char_no_period': share(lambda x: bool(x.rstrip()) and x.rstrip()[-1].isalnum()),
    }

    # openers and closers
    def first_words(x, n):
        x = re.sub(r'^(\s*@MENTION[\s,:]*)+', '', x.strip())
        ws = words(x)
        return ' '.join(ws[:n]) if ws else ''
    R['text_openers'] = collections.Counter(first_words(x, 2) for x in lex if first_words(x, 2)).most_common(30)
    R['text_openers_1'] = collections.Counter(first_words(x, 1) for x in lex if first_words(x, 1)).most_common(20)
    so = collections.Counter(' '.join(words(s)[:2]) for s in S if len(words(s)) >= 2)
    R['sentence_openers'] = so.most_common(40)
    lasts = collections.Counter()
    for x in lex:
        ss = sentences(x)
        if ss:
            lasts[' '.join(words(ss[-1])[-3:]).lower()] += 1
    R['text_closers_last3'] = lasts.most_common(25)
    gre = [x for x in lex if GREETINGS.match(re.sub(r'^(\s*@MENTION[\s,:]*)+', '', x))]
    R['greeting_pct'] = round(100 * len(gre) / max(1, len(lex)), 1)
    R['greetings'] = collections.Counter(' '.join(words(x)[:1]) for x in gre).most_common(8)
    sig = [x for x in lex if any(SIGNOFFS.match(l) for l in x.strip().split('\n')[-3:])]
    R['signoff_pct'] = round(100 * len(sig) / max(1, len(lex)), 1)
    R['signoffs'] = collections.Counter(next(l.strip() for l in x.strip().split('\n')[-3:] if SIGNOFFS.match(l))
                                        for x in sig).most_common(8)

    # punctuation per 1000 words, you vs baseline
    def punct(xs):
        j = '\n'.join(xs)
        n = max(1, sum(len(words(x)) for x in xs))
        ns = max(1, sum(len(sentences(x)) for x in xs))
        k = 1000 / n
        return {'comma_per_sentence': round(j.count(',') / ns, 2), 'colon': round(j.count(':') * k, 2),
                'semicolon': round(j.count(';') * k, 2), 'parenthesis': round(j.count('(') * k, 2),
                'question': round(j.count('?') * k, 2), 'exclamation': round(j.count('!') * k, 2),
                'spaced_hyphen': round(j.count(' - ') * k, 2), 'em_dash': round(j.count('—') * k, 2),
                'en_dash': round(j.count('–') * k, 2),
                'ellipsis': round((j.count('...') + j.count('…')) * k, 2),
                'double_quote': round(j.count('"') * k, 2), 'arrow': round((j.count('->') + j.count('→')) * k, 2),
                'emoji': round(len(EMOJI.findall(j)) * k, 2), 'slash': round(len(re.findall(r'\w/\w', j)) * k, 2),
                'all_caps_word': round(len(re.findall(r'\b[A-Z]{4,}\b', j)) * k, 2)}
    R['punctuation_per_1k_words'] = {'you': punct(lex), 'others': punct(base) if base else {}}
    R['punctuation_counts'] = {'em_dash': sum(x.count('—') for x in lex), 'semicolon': sum(x.count(';') for x in lex),
                               'exclamation': sum(x.count('!') for x in lex), 'emoji': sum(len(EMOJI.findall(x)) for x in lex),
                               'ellipsis': sum(x.count('...') + x.count('…') for x in lex)}
    exc = collections.Counter()
    for x in lex:
        for m in re.finditer(r"([^\W\d_][\w']*(?:\s+[^\W\d_][\w']*)?)!", x):
            exc[m.group(1).lower()] += 1
    R['exclamation_contexts'] = exc.most_common(10)
    caps = [s for s in S if re.match(r'^[^\W\d_]', s)]
    R['sentences_starting_lowercase_pct'] = round(100 * sum(1 for s in caps if s[0].islower()) / max(1, len(caps)), 1)

    low = '\n'.join(lex).lower()
    if en:
        R['contractions'] = {c: [len(re.findall(r"\b" + re.escape(c) + r"\b", low)),
                                 len(re.findall(r"\b" + re.escape(f) + r"\b", low))] for c, f in EN_CONTRACTIONS}
        R['contractions']['can not (two words)'] = [0, len(re.findall(r'\bcan not\b', low))]
        R['lowercase_i_pct'] = round(100 * len(re.findall(r'(?<![\w\'])i(?![\w\'])', '\n'.join(lex))) /
                                     max(1, len(re.findall(r'(?<![\w\'])[iI](?![\w\'])', '\n'.join(lex)))), 1)
        R['hedges_per_1k_words'] = {h: round(1000 * len(re.findall(r'\b' + re.escape(h) + r'\b', low)) / max(1, R['words_total']), 2)
                                    for h in EN_HEDGES}
        R['assistant_phrases_used'] = {p: len(re.findall(r'\b' + re.escape(p) + r'\b', low)) for p in EN_ASSISTANT}
        R['politeness_pct_of_texts'] = {
            'please': round(100 * sum(1 for x in lex if re.search(r'(?i)\bplease\b', x)) / max(1, len(lex)), 1),
            'thanks': round(100 * sum(1 for x in lex if re.search(r'(?i)\b(thanks|thank you)\b', x)) / max(1, len(lex)), 1),
            'sorry': round(100 * sum(1 for x in lex if re.search(r'(?i)\b(sorry|apolog)', x)) / max(1, len(lex)), 1)}

    # function words / frequent words vs baseline
    mt = collections.Counter(w for x in lex for w in norm_tokens(x))
    bt = collections.Counter(w for x in base for w in norm_tokens(x))
    nm, nb = max(1, sum(mt.values())), max(1, sum(bt.values()))
    fw = EN_FUNCTION if en else [w for w, _ in (mt + bt).most_common(80)]
    R['function_words_per_1k'] = {w: [round(1000 * mt[w] / nm, 2), round(1000 * bt[w] / nb, 2) if base else None] for w in fw}

    # phrases: document frequency in your texts, log-odds against the baseline
    def doc_ngrams(xs, n):
        c = collections.Counter()
        for x in xs:
            toks = [re.sub(r'\d', '0', w) for w in norm_tokens(x)]
            c.update(set(ngrams(toks, n)))
        return c
    capital = collections.Counter()
    lower = collections.Counter()
    for x in base + lex:
        for w in words(x):
            (capital if w[0].isupper() else lower)[w.lower()] += 1
    names = {w for w, c in capital.items() if c >= 3 and c >= 4 * lower.get(w, 0)}

    def has_name(g):
        return any(t in names for t in g.split())
    phr = {}
    for n in (1, 2, 3):
        mc, bc = doc_ngrams(lex, n), doc_ngrams(base, n) if base else collections.Counter()
        min_df = max(4, len(lex) // 200)
        if bc:
            z = log_odds(mc, bc)
            fav = [(g, round(z[g], 1), mc[g], bc[g]) for g in sorted(z, key=z.get, reverse=True)
                   if mc[g] >= min_df][:40]
            avoid = [(g, round(z[g], 1), mc[g], bc[g]) for g in sorted(z, key=z.get)
                     if mc[g] <= 1 and bc[g] >= max(8, len(base) // 300) and not has_name(g)][:30]
        else:
            fav = [(g, None, c, None) for g, c in mc.most_common(40) if c >= min_df]
            avoid = []
        phr[n] = {'favored': fav, 'avoided': avoid}
    R['phrases'] = phr

    # drift by year
    drift = {}
    for y in years:
        xs = [t['lex'] for t in texts if t['year'] == y]
        if len(xs) < 15:
            continue
        sl = [len(words(s)) for x in xs for s in sentences(x)]
        rr = [r[1] for r in (readability(x, lang) for x in xs) if r]
        d = {'texts': len(xs), 'words_per_text_median': st.median([len(words(x)) for x in xs]),
             'sentence_median': st.median(sl) if sl else None,
             'pct_sentences_ge25': round(100 * sum(v >= 25 for v in sl) / max(1, len(sl)), 1),
             'readability_median': round(st.median(rr), 1) if rr else None,
             'bullets_pct': round(100 * sum(1 for t in texts if t['year'] == y and re.search(r'(?m)^\s*[*\-]\s+\S', t['own_md'])) / len(xs), 1)}
        if en:
            lw = '\n'.join(xs).lower()
            c = sum(len(re.findall(r"\b" + re.escape(a) + r"\b", lw)) for a, _ in EN_CONTRACTIONS)
            f = sum(len(re.findall(r"\b" + re.escape(b) + r"\b", lw)) for _, b in EN_CONTRACTIONS)
            d['contracted_share_pct'] = round(100 * c / max(1, c + f), 1)
        drift[y] = d
    R['drift_by_year'] = drift
    return R


def make_checks(R, lang, easier):
    """Turn clear habits into rules for check_words.py."""
    en = lang.startswith('en')
    C = {'readability': {}, 'sentence': {}, 'rules': [], 'expect': {}}
    rd = R['readability']
    if rd.get('n'):
        if rd['metric'] == 'EFLAW':
            warn = 26 if easier else max(22, round(rd['p90']))
        else:
            warn = 40 if easier else max(35, round(rd['p90']))
        C['readability'] = {'metric': rd['metric'], 'your_median': rd['median'], 'your_p75': rd['p75'],
                            'your_p90': rd['p90'], 'warn_at': warn}
    sw = R['sentence_words']
    if sw.get('n'):
        C['sentence'] = {'your_median': sw['median'], 'long_warn': max(25, round(sw['p95'])),
                         'choppy_median_below': max(5, round(R['per_text_median_sentence'].get('p10', 6) or 6))}
    you = R['punctuation_per_1k_words']['you']
    cnt = R['punctuation_counts']
    words_total = max(1, R['words_total'])
    alt = "a spaced hyphen ' - '" if you.get('spaced_hyphen', 0) > 1 else 'a comma or a new sentence'
    rules = C['rules']
    if cnt['em_dash'] <= words_total / 20000:
        rules.append({'pattern': '[—–]', 'message': f'em/en dash - you never use it; use {alt}', 'why': f"{cnt['em_dash']} in {words_total} words"})
    if cnt['semicolon'] <= words_total / 5000:
        rules.append({'pattern': ';', 'message': 'semicolon - you almost never use one; split the sentence', 'why': f"{cnt['semicolon']} in {words_total} words"})
    if cnt['exclamation'] <= words_total / 3000:
        allowed = [c for c, n in R.get('exclamation_contexts', []) if n >= 2]
        rules.append({'pattern': '!', 'message': 'exclamation mark - you rarely use them' + (f" (only after: {', '.join(allowed)})" if allowed else ''),
                      'allow_after': allowed, 'why': f"{cnt['exclamation']} in {words_total} words"})
    if cnt['emoji'] == 0:
        rules.append({'pattern': EMOJI.pattern, 'message': 'emoji - you never use them here'})
    if cnt['ellipsis'] <= words_total / 10000:
        rules.append({'pattern': r'\.\.\.|…', 'message': 'ellipsis - you almost never use it'})
    stc = R['structure_pct_of_texts']
    if stc['bullets'] < 1.5:
        rules.append({'pattern': r'(?m)^\s*[*\-•]\s+\S', 'message': 'bullet list - you do not use bullets here; write sentences'})
    if stc['numbered_list'] < 1:
        rules.append({'pattern': r'(?m)^\s*\d+[.)]\s+\S', 'message': 'numbered list - you do not use them here'})
    if stc['bold'] < 1:
        rules.append({'pattern': r'\*\*[^*\n]+\*\*', 'message': 'bold text - you do not use bold here'})
    if stc['headings'] < 1:
        rules.append({'pattern': r'(?m)^#{1,6}\s', 'message': 'heading - you do not use headings here'})
    if R['greeting_pct'] < 5:
        rules.append({'pattern': GREETINGS.pattern, 'flags': 'i', 'target': 'start', 'message': f"greeting - you open with one in {R['greeting_pct']}% of texts here"})
    elif R['greeting_pct'] >= 70:
        C['expect']['greeting'] = {'share_pct': R['greeting_pct'], 'usual': [g for g, _ in R['greetings'][:3]]}
    if R['signoff_pct'] < 5:
        rules.append({'pattern': SIGNOFFS.pattern, 'flags': 'im', 'message': f"sign-off line - you end with one in {R['signoff_pct']}% of texts here"})
    elif R['signoff_pct'] >= 70:
        C['expect']['signoff'] = {'share_pct': R['signoff_pct'], 'usual': [g for g, _ in R['signoffs'][:3]]}
    if en:
        avoid, prefer = {}, {}
        tot_c = sum(v[0] for k, v in R['contractions'].items() if "'" in k)
        tot_f = sum(v[1] for k, v in R['contractions'].items() if "'" in k)
        for c, f in EN_CONTRACTIONS:
            nc, nf = R['contractions'][c]
            if nc + nf >= 6:
                if nf >= 2 * max(1, nc):
                    avoid[c] = f
                elif nc >= 2 * max(1, nf):
                    prefer[f] = c
            elif tot_c + tot_f >= 30:
                if tot_f >= 4 * max(1, tot_c):
                    avoid[c] = f
                elif tot_c >= 4 * max(1, tot_f):
                    prefer[f] = c
        C['contractions'] = {'avoid': avoid, 'prefer': prefer,
                             'your_contracted_share_pct': round(100 * tot_c / max(1, tot_c + tot_f), 1)}
        never = [p for p, n in R['assistant_phrases_used'].items() if n == 0]
        C['never_phrases'] = never
        hedge_rate = sum(R['hedges_per_1k_words'].values())
        C['hedges_per_1k_words'] = round(hedge_rate, 2)
    return C


def report(ch, lang, R, C, period):
    L = [f'# Writeprint analysis - {ch}', '',
         f"Language: {lang}. Period used: {period}. Texts: {R['texts']}, words: {R['words_total']}. "
         f"Baseline (other people, same channel): {R['baseline']['texts']} texts.", '']
    def row(name, d, keys=('median', 'p25', 'p75', 'p90')):
        return f"| {name} | " + ' | '.join(str(d.get(k, '')) for k in keys) + ' |'
    L += ['## Length and cadence', '', '| measure | median | p25 | p75 | p90 |', '|---|---|---|---|---|',
          row('words per text', R['words_per_text']), row('sentences per text', R['sentences_per_text']),
          row('words per sentence', R['sentence_words']), row('readability (' + R['readability']['metric'] + ')', R['readability']), '',
          f"Short sentences (6 words or fewer): {R['sentence_words'].get('pct_le6')}%. Long (25+): {R['sentence_words'].get('pct_ge25')}%. "
          f"Others: median {R['baseline']['words_per_text_median']} words per text, {R['baseline']['sentence_words_median']} per sentence; "
          f"readability median {R['readability'].get('baseline_median')}.", '']
    L += ['## Structure (% of texts)', '', ', '.join(f'{k} {v}' for k, v in R['structure_pct_of_texts'].items()), '']
    L += ['## How texts start and end', '',
          'Text openers (first two words after any mention): ' + '; '.join(f'{g} ({n})' for g, n in R['text_openers'][:25]), '',
          'Sentence openers: ' + '; '.join(f'{g} ({n})' for g, n in R['sentence_openers'][:30]), '',
          'Last three words: ' + '; '.join(f'{g} ({n})' for g, n in R['text_closers_last3'][:20]), '',
          f"Greeting in {R['greeting_pct']}% of texts {R['greetings'][:5]}; sign-off in {R['signoff_pct']}% {R['signoffs'][:5]}.", '']
    you, oth = R['punctuation_per_1k_words']['you'], R['punctuation_per_1k_words']['others']
    L += ['## Punctuation per 1,000 words (you / others)', '',
          ', '.join(f"{k} {v}/{oth.get(k, '-')}" for k, v in you.items()), '',
          f"Exclamation contexts: {R['exclamation_contexts']}. Sentences starting lowercase: {R['sentences_starting_lowercase_pct']}%.", '']
    if 'contractions' in R:
        L += ['## Contractions (contracted / full)', '',
              ', '.join(f'{k} {v[0]}/{v[1]}' for k, v in R['contractions'].items() if sum(v)), '',
              'Hedges per 1,000 words: ' + ', '.join(f'{k} {v}' for k, v in R['hedges_per_1k_words'].items() if v), '',
              f"Politeness (% of texts): {R['politeness_pct_of_texts']}", '',
              'Assistant-style phrases you DO use: ' + (', '.join(f'{k} ({v})' for k, v in R['assistant_phrases_used'].items() if v) or 'none'), '']
    fw = R['function_words_per_1k']
    if any(v[1] for v in fw.values()):
        ratio = sorted(((w, v[0], v[1], (v[0] + .2) / (v[1] + .2)) for w, v in fw.items() if v[1] is not None), key=lambda x: -x[3])
        L += ['## Small words you use more / less than others (per 1,000 words: you / others)', '',
              'More: ' + ', '.join(f'{w} {a}/{b}' for w, a, b, r in ratio[:15] if r > 1.3), '',
              'Less: ' + ', '.join(f'{w} {a}/{b}' for w, a, b, r in ratio[::-1][:15] if r < 0.77), '']
    for n, name in ((1, 'Words'), (2, 'Two-word phrases'), (3, 'Three-word phrases')):
        p = R['phrases'][n]
        L += [f'## {name}', '', 'Yours (texts using it / others): ' + '; '.join(f'{g} ({m}/{b})' if b is not None else f'{g} ({m})' for g, z, m, b in p['favored'][:35]), '']
        if p['avoided']:
            L += ['Common for others, (almost) never yours: ' + '; '.join(f'{g} ({m}/{b})' for g, z, m, b in p['avoided'][:25]), '']
    if R['drift_by_year']:
        keys = list(next(iter(R['drift_by_year'].values())).keys())
        L += ['## Change over the years', '', '| year | ' + ' | '.join(keys) + ' |', '|---' * (len(keys) + 1) + '|']
        for y, d in R['drift_by_year'].items():
            L.append(f'| {y} | ' + ' | '.join(str(d.get(k)) for k in keys) + ' |')
        L.append('')
    L += ['## Automatic checks created', '']
    if C.get('readability'):
        L.append(f"- Readability: warn at {C['readability']['metric']} {C['readability']['warn_at']} or above (your median {C['readability']['your_median']}).")
    if C.get('sentence'):
        L.append(f"- Sentences: warn above {C['sentence']['long_warn']} words; choppy when a text's median is below {C['sentence']['choppy_median_below']}.")
    for r in C['rules']:
        L.append(f"- {r['message']}" + (f" ({r['why']})" if r.get('why') else ''))
    if C.get('contractions'):
        if C['contractions']['avoid']:
            L.append('- Write in full: ' + ', '.join(f"{v} (not {k})" for k, v in C['contractions']['avoid'].items()))
        if C['contractions']['prefer']:
            L.append('- Contract: ' + ', '.join(f"{v} (not {k})" for k, v in C['contractions']['prefer'].items()))
    for k, v in C.get('expect', {}).items():
        L.append(f"- Expected {k}: in {v['share_pct']}% of texts, usually {v['usual']}")
    return '\n'.join(L) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--recent-months', type=int, default=24)
    ap.add_argument('--easier', action='store_true')
    ap.add_argument('--include-holdout', action='store_true', help='only after the blind tests are finished')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    summ = json.load(open(os.path.join(a.data, 'summary.json'), encoding='utf-8'))
    mine = [m for m in read_jsonl(os.path.join(a.data, 'mine.jsonl')) if not m['excluded'] and (a.include_holdout or not m['holdout'])]
    base = list(read_jsonl(os.path.join(a.data, 'baseline.jsonl')))
    stats, checks = {}, {'version': 1, 'channels': {}, 'custom': []}
    old = os.path.join(a.out, 'checks.json')
    prev = json.load(open(old, encoding='utf-8')) if os.path.exists(old) else {}
    checks['custom'] = prev.get('custom', [])          # rules added by hand after blind tests survive
    if prev.get('enable'):
        checks['enable'] = prev['enable']
    reports = []
    for ch, lang in summ['languages'].items():
        texts = [m for m in mine if m['channel'] == ch]
        if not texts:
            continue
        last = max(m['created'][:7] for m in texts)
        ly, lm = int(last[:4]), int(last[5:7])
        start_idx = ly * 12 + lm - a.recent_months
        start = f'{start_idx // 12:04d}-{start_idx % 12 + 1:02d}'
        recent = [m for m in texts if m['created'][:7] > start]
        use, period = (recent, f'{start} to {last} (latest {a.recent_months} months)') if len(recent) >= 150 else (texts, 'all years')
        b = [x['lex'] for x in base if x['channel'] == ch and (use is texts or x['created'][:7] > start)]
        years = sorted({m['year'] for m in texts})
        R = channel_stats(use, b, lang, [])
        R['drift_by_year'] = channel_stats(texts, [], lang, years)['drift_by_year']
        R['period'] = period
        C = make_checks(R, lang, a.easier)
        C['lang'] = lang
        if prev.get('channels', {}).get(ch, {}).get('enable'):
            C['enable'] = prev['channels'][ch]['enable']
        stats[ch] = R
        checks['channels'][ch] = C
        reports.append(report(ch, lang, R, C, period))
        print(f"{ch}: {R['texts']} texts ({period}); {R['readability']['metric']} median {R['readability'].get('median')}; "
              f"{len(C['rules'])} rules")
    with open(os.path.join(a.out, 'stats.json'), 'w', encoding='utf-8') as f:
        json.dump(stats, f, ensure_ascii=False, indent=1)
    with open(os.path.join(a.out, 'checks.json'), 'w', encoding='utf-8') as f:
        json.dump(checks, f, ensure_ascii=False, indent=1)
    with open(os.path.join(a.out, 'analysis.md'), 'w', encoding='utf-8') as f:
        f.write('\n\n'.join(reports))
    print('->', os.path.join(a.out, 'analysis.md'), os.path.join(a.out, 'checks.json'))


if __name__ == '__main__':
    main()
