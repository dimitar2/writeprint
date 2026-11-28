#!/usr/bin/env python3
"""Prepare the corpus for analysis: clean, cut off AI-era texts, scrub secrets, add context, set aside a holdout.

  python3 prepare.py --corpus corpus/*.jsonl --cutoff 2026-08-01 --out-dir data [--italic-quotes all]

Outputs in --out-dir:
  mine.jsonl      your texts: own_md (markdown with other people's text replaced by markers), lex (plain prose
                  for the word list), display (for blind tests), prev (the text you replied to), holdout flag,
                  excluded reason ("" when used)
  baseline.jsonl  other people's texts (prose only, before the cut-off) - used only as a comparison baseline
  summary.json    counts per channel and year, languages, holdout ids, secrets removed

Rules:
  * Texts dated on or after --cutoff are excluded everywhere (yours and others'). Use the date you started
    writing with AI help, so AI wording never becomes part of the style.
  * Automated texts (bots, auto-replies, notifications) are excluded.
  * The holdout (default 18 texts per channel, from the latest 24 months before the cut-off) is never shown to
    the analysis, the word list or the drafting agent until the blind tests are done.
"""
import argparse
import collections
import glob
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_common import (read_jsonl, write_jsonl, scrub, own_markdown, lexicon_text, plain_context,  # noqa: E402
                       display_text, words, guess_lang)


def month_index(iso):
    return int(iso[:4]) * 12 + int(iso[5:7]) - 1 if len(iso) >= 7 and iso[:4].isdigit() else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--corpus', nargs='+', required=True)
    ap.add_argument('--cutoff', default='', help='YYYY-MM-DD; texts from this date on are excluded (AI era)')
    ap.add_argument('--since', default='', help='YYYY-MM-DD; ignore texts older than this')
    ap.add_argument('--italic-quotes', choices=['none', 'long', 'all'], default='long',
                    help='none: italics are your own words; long: whole-line or 6+ word italics are quotes; '
                         'all: every italic span is a quote (dropped from the word list)')
    ap.add_argument('--quoted-strings', action='store_true', help='drop long "quoted strings" from the word list')
    ap.add_argument('--holdout', type=int, default=18, help='holdout texts per channel (default 18)')
    ap.add_argument('--holdout-months', type=int, default=24)
    ap.add_argument('--keep-holdout', default='', help='reuse the holdout ids from this summary.json')
    ap.add_argument('--lang', default='', help='language code for all channels, e.g. en, de, bg (default: guess)')
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--out-dir', required=True)
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)

    rows = []
    for p in a.corpus:
        for f in glob.glob(p) or [p]:
            rows += list(read_jsonl(f))
    seen_ids = set()
    rows = [r for r in rows if not (r['id'] in seen_ids or seen_ids.add(r['id']))]
    rows.sort(key=lambda r: (r['channel'], r['thread'], r['created']))

    secrets = 0
    by_thread = collections.defaultdict(list)
    for r in rows:
        r['text'], n = scrub(r['text'])
        secrets += n
        by_thread[(r['channel'], r['thread'])].append(r)

    mine, base = [], []
    dup = collections.Counter()
    for (ch, th), items in by_thread.items():
        items.sort(key=lambda r: r['created'])
        for i, r in enumerate(items):
            in_window = (not a.cutoff or r['created'][:10] < a.cutoff) and (not a.since or r['created'][:10] >= a.since)
            if r['author'] != 'me':
                if in_window and not r.get('auto'):
                    lx = lexicon_text(own_markdown(r['text'], 'long'), 'long')
                    if lx:
                        base.append({'id': r['id'], 'channel': ch, 'author_id': r.get('author_id', ''),
                                     'created': r['created'], 'lex': lx})
                continue
            prev = items[i - 1] if i > 0 else None
            own = own_markdown(r['text'], a.italic_quotes)
            lex = lexicon_text(own, a.italic_quotes, a.quoted_strings)
            excluded = ''
            if r.get('auto'):
                excluded = 'auto'
            elif a.cutoff and r['created'][:10] >= a.cutoff:
                excluded = 'ai_era'
            elif a.since and r['created'][:10] < a.since:
                excluded = 'too_old'
            elif not words(lex):
                excluded = 'no_own_words'
            key = (ch, lex.strip().lower())
            dup[key] += 1
            if not excluded and dup[key] > 2 and len(words(lex)) > 8:   # repeated long texts are templates
                excluded = 'duplicate'
            mine.append({'id': r['id'], 'channel': ch, 'kind': r.get('kind', ''), 'created': r['created'],
                         'year': r['created'][:4], 'thread': th, 'title': r.get('title', ''),
                         'issue_type': r.get('issue_type', ''),
                         'prev': plain_context(prev['text']) if prev else '',
                         'prev_author': prev['author'] if prev else '',
                         'position': i, 'own_md': own, 'lex': lex, 'display': display_text(r['text']),
                         'words': len(words(lex)), 'edited_by_other': bool(r.get('edited_by_other')),
                         'holdout': False, 'excluded': excluded})

    langs = {}
    for ch in sorted({m['channel'] for m in mine}):
        langs[ch] = a.lang or guess_lang([m['lex'] for m in mine if m['channel'] == ch and not m['excluded']])

    rnd = random.Random(a.seed)
    holdout_ids = {}
    keep = {}
    if a.keep_holdout and os.path.exists(a.keep_holdout):
        keep = json.load(open(a.keep_holdout, encoding='utf-8')).get('holdout', {})
    for ch in sorted({m['channel'] for m in mine}):
        used = [m for m in mine if m['channel'] == ch and not m['excluded']]
        if ch in keep:
            ids = set(keep[ch])
        else:
            last = max((month_index(m['created']) for m in used), default=0)
            cand = [m for m in used if last - month_index(m['created']) < a.holdout_months and 12 <= m['words'] <= 220
                    and not m['edited_by_other'] and (m['prev'] or m['title'])]
            n = min(a.holdout, max(0, len(used) // 10))
            bins = [[m for m in cand if m['words'] < 40], [m for m in cand if 40 <= m['words'] < 100],
                    [m for m in cand if m['words'] >= 100]]
            want = [round(n * 0.4), round(n * 0.4), n - round(n * 0.4) * 2]
            ids = set()
            for b, w in zip(bins, want):
                ids |= {m['id'] for m in rnd.sample(b, min(w, len(b)))}
            rest = [m for m in cand if m['id'] not in ids]
            ids |= {m['id'] for m in rnd.sample(rest, min(n - len(ids), len(rest)))}
        for m in used:
            m['holdout'] = m['id'] in ids
        holdout_ids[ch] = sorted(ids)

    write_jsonl(os.path.join(a.out_dir, 'mine.jsonl'), mine)
    write_jsonl(os.path.join(a.out_dir, 'baseline.jsonl'), base)
    summ = {'cutoff': a.cutoff, 'since': a.since, 'italic_quotes': a.italic_quotes, 'languages': langs,
            'secrets_removed': secrets, 'holdout': holdout_ids, 'channels': {}}
    for ch in sorted(langs):
        ms = [m for m in mine if m['channel'] == ch]
        used = [m for m in ms if not m['excluded'] and not m['holdout']]
        summ['channels'][ch] = {
            'yours_total': len(ms), 'used_for_style': len(used), 'holdout': len(holdout_ids.get(ch, [])),
            'excluded': dict(collections.Counter(m['excluded'] for m in ms if m['excluded'])),
            'by_year': dict(sorted(collections.Counter(m['year'] for m in used).items())),
            'by_kind': dict(collections.Counter(m['kind'] for m in used)),
            'words_total': sum(m['words'] for m in used),
            'baseline_texts': sum(1 for b in base if b['channel'] == ch),
            'baseline_people': len({b['author_id'] for b in base if b['channel'] == ch})}
    with open(os.path.join(a.out_dir, 'summary.json'), 'w', encoding='utf-8') as f:
        json.dump(summ, f, ensure_ascii=False, indent=1)
    for ch, s in summ['channels'].items():
        print(f"{ch} [{langs[ch]}]: {s['used_for_style']} texts for style ({s['words_total']} words), "
              f"{s['holdout']} held out, excluded {s['excluded'] or 'none'}; baseline {s['baseline_texts']} texts "
              f"from {s['baseline_people']} people; by year {s['by_year']}")
    print(f'secrets / contact details removed: {secrets}')


if __name__ == '__main__':
    main()
