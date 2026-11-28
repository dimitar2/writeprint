#!/usr/bin/env python3
"""Build the person's word list (lexicon.json) for check_words.py.

  python3 build_lexicon.py --data data --out personal/lexicon.json [--with-holdout] [--core-channels jira,slack]

Tiers (every inflected form of a used word counts as used):
  core      words used in 3+ of your texts (in the --core-channels, default: all channels)
  seen      words used only once or twice, or only in vocabulary-only channels
  watch     words other people in your channels use often (2+ people, 4+ texts) that you never use - a strong
            sign that a draft is not yours
  ai_never  words that AI assistants overuse and that you never used

Texts dated after the cut-off, automated texts and the holdout are not used (pass --with-holdout only after the
blind tests are finished).
"""
import argparse
import collections
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_common import read_jsonl, tokens, is_technical, lemmas, inflections, lemma_backend, words  # noqa: E402

AI_WORDS = {
    'en': ('delve delves delving tapestry leverage leveraging seamless seamlessly robust utilize utilizing utilization '
           'furthermore moreover additionally crucial comprehensive streamline facilitate foster pivotal intricate '
           'nuanced meticulous meticulously vibrant realm landscape embark elevate empower showcase underscore '
           'underscores notably holistic synergy paramount commendable invaluable myriad plethora bolster harness '
           'unlock garner endeavor endeavour testament beacon multifaceted noteworthy groundbreaking insightful '
           'captivating navigate navigating kindly assistance apologize genuinely honestly vital whereas ultimately '
           'consequently presently proactive glad thrilled delighted embrace journey unwavering profound '
           'transformative enhance enhancing optimize ensuring').split(),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--with-holdout', action='store_true')
    ap.add_argument('--core-channels', default='', help='comma-separated; others count as vocabulary only ("seen")')
    ap.add_argument('--core-min', type=int, default=3)
    ap.add_argument('--lang', default='', help='default: the language of the largest channel')
    a = ap.parse_args()
    summ = json.load(open(os.path.join(a.data, 'summary.json'), encoding='utf-8'))
    langs = summ['languages']
    sizes = {ch: s['used_for_style'] for ch, s in summ['channels'].items()}
    lang = a.lang or (langs[max(sizes, key=sizes.get)] if sizes else 'en')
    backend = lemma_backend(lang)
    core_ch = {c.strip() for c in a.core_channels.split(',') if c.strip()} or set(langs)

    mine = [m for m in read_jsonl(os.path.join(a.data, 'mine.jsonl'))
            if not m['excluded'] and (a.with_holdout or not m['holdout'])]
    df_core, df_all, forms = collections.Counter(), collections.Counter(), collections.Counter()
    for m in mine:
        keys = set()
        for t in tokens(m['lex']):
            if is_technical(t):
                continue
            forms[t.lower()] += 1
            keys |= lemmas(t, lang, backend)
        df_all.update(keys)
        if m['channel'] in core_ch:
            df_core.update(keys)

    core, seen = set(), set()
    for k in df_all:
        tgt = core if df_core[k] >= a.core_min else seen
        tgt |= inflections(k, lang) if backend == 'lemminflect' else {k}
    for f in forms:
        (core if (lemmas(f, lang, backend) & core) or f in core else seen).add(f)
    seen -= core
    used = core | seen

    # watch list: common for other people in the same channels, never used by the person
    base = list(read_jsonl(os.path.join(a.data, 'baseline.jsonl')))
    people, texts = collections.defaultdict(set), collections.Counter()
    capital, lower = collections.Counter(), collections.Counter()
    for b in base:
        for w in words(b['lex']):
            (capital if w[0].isupper() else lower)[w.lower()] += 1
        ks = set()
        for t in tokens(b['lex']):
            if is_technical(t) or len(t) < 3:
                continue
            ks.add(t.lower())
        for k in ks:
            people[k].add(b.get('author_id', ''))
            texts[k] += 1
    names = {w for w, c in capital.items() if c >= 2 * max(1, lower.get(w, 0))}
    watch = []
    for k, n in texts.most_common():
        if n < 4 or len(people[k]) < 2 or k in names or k in used:
            continue
        if lemmas(k, lang, backend) & used:
            continue
        watch.append(k)
        if len(watch) >= 400:
            break
    ai_never = sorted(w for w in AI_WORDS.get(lang[:2], ()) if w not in used and not (lemmas(w, lang, backend) & used))

    sources = {ch: s['used_for_style'] + (s['holdout'] if a.with_holdout else 0) for ch, s in summ['channels'].items()}
    out = {'version': 2, 'built': date.today().isoformat(), 'lang': lang, 'lemmatizer': backend,
           'cutoff': summ.get('cutoff', ''), 'sources': sources, 'core_channels': sorted(core_ch),
           'core': sorted(core), 'seen': sorted(seen), 'watch': sorted(watch), 'ai_never': ai_never,
           'approved': []}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{a.out}: {len(core)} core forms, {len(seen)} seen, {len(watch)} watch, {len(ai_never)} ai_never '
          f'(lemmatizer: {backend}; texts: {sum(sources.values())})')


if __name__ == '__main__':
    main()
