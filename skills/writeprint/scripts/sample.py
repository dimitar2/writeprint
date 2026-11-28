#!/usr/bin/env python3
"""Print a reading sample of the person's texts with their context, for the qualitative analysis.

  python3 sample.py --data data --channel jira --n 150 --out analysis/sample_jira.md [--threads 8]

The sample leans toward the latest two years (60%), covers short, medium and long texts, replies and
first messages, and adds a few whole threads where the person wrote several times (to see how they
argue, follow up and close a discussion). Holdout and excluded texts are never included.
"""
import argparse
import collections
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_common import read_jsonl  # noqa: E402


def fmt(m, ctx_len=400):
    head = f"### {m['created'][:10]} | {m['kind']} | {m['title'][:90]}"
    if m['prev']:
        prev = m['prev'][:ctx_len] + (' [...]' if len(m['prev']) > ctx_len else '')
        ctx = f"Context ({'you' if m['prev_author'] == 'me' else 'someone else'}): {prev}"
    else:
        ctx = 'Context: (first in thread)'
    return f"{head}\n{ctx}\n\n{m['display']}\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', required=True)
    ap.add_argument('--channel', required=True)
    ap.add_argument('--n', type=int, default=150)
    ap.add_argument('--threads', type=int, default=6)
    ap.add_argument('--seed', type=int, default=11)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    mine = [m for m in read_jsonl(os.path.join(a.data, 'mine.jsonl'))
            if m['channel'] == a.channel and not m['excluded'] and not m['holdout']]
    if not mine:
        sys.exit('no texts for channel ' + a.channel)
    last = max(m['created'][:7] for m in mine)
    cut = f'{int(last[:4]) - 2}-{last[5:7]}'
    recent = [m for m in mine if m['created'][:7] > cut]
    older = [m for m in mine if m['created'][:7] <= cut]
    want_recent = min(len(recent), round(a.n * 0.6))
    picked = []
    for pool, k in ((recent, want_recent), (older, a.n - want_recent)):
        bins = [[m for m in pool if m['words'] < 25], [m for m in pool if 25 <= m['words'] < 80],
                [m for m in pool if m['words'] >= 80]]
        shares = [0.35, 0.4, 0.25]
        for b, s in zip(bins, shares):
            picked += rnd.sample(b, min(len(b), round(k * s)))
    picked.sort(key=lambda m: m['created'])
    out = [f'# Reading sample - {a.channel}', '',
           f'{len(picked)} of {len(mine)} texts (60% from after {cut}). Your text is below each context line.', '']
    out += [fmt(m) for m in picked]

    by_thread = collections.defaultdict(list)
    for m in mine:
        by_thread[m['thread']].append(m)
    multi = [t for t, ms in by_thread.items() if len(ms) >= 3]
    rnd.shuffle(multi)
    if multi and a.threads:
        out += ['', '# Whole threads where you wrote 3+ times (your texts only, in order, with what came before)', '']
        for t in multi[:a.threads]:
            ms = sorted(by_thread[t], key=lambda m: m['created'])
            out.append(f"## {ms[0]['title'][:100]}")
            for m in ms:
                out.append(fmt(m, 250))
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out))
    print(f'{len(picked)} texts + {min(len(multi), a.threads)} threads -> {a.out}')


if __name__ == '__main__':
    main()
