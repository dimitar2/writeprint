#!/usr/bin/env python3
"""Import any other texts into the Writeprint corpus (JSONL): Teams or chat exports, documents, notes, posts.

Inputs (any mix):
  --files   .txt / .md / .html files or folders. Each file is one text written by you; the file's modified
            time is used as its date unless --date-from-name finds YYYY-MM-DD in the file name.
  --table   .csv or .jsonl with one text per row. Columns (case-insensitive, first match wins):
            text|body|message|content, date|created|timestamp|time, author|from|user|sender,
            thread|conversation|channel, title|subject. Rows whose author matches --me are yours;
            without an author column every row is yours.

Example:
  python3 import_generic.py --channel teams --me "Jane Doe" --table raw/teams/chat.csv --out corpus/teams.jsonl
"""
import argparse
import csv
import glob
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_common import write_jsonl, short_hash, normalize  # noqa: E402
from html2md import html2md  # noqa: E402


def pick(row, names):
    low = {k.lower().strip(): v for k, v in row.items() if k}
    for n in names:
        if n in low and low[n] not in (None, ''):
            return low[n]
    return ''


def iso(s):
    if not s:
        return ''
    s = str(s).strip()
    if re.fullmatch(r'\d{9,11}(\.\d+)?', s):
        return datetime.fromtimestamp(float(s), tz=timezone.utc).isoformat()
    for fmt in (None, '%d/%m/%Y %H:%M', '%m/%d/%Y %H:%M', '%d.%m.%Y %H:%M', '%d/%m/%Y', '%m/%d/%Y', '%d.%m.%Y'):
        try:
            d = datetime.fromisoformat(s.replace('Z', '+00:00')) if fmt is None else datetime.strptime(s, fmt)
            if d.tzinfo is None:
                d = d.replace(tzinfo=timezone.utc)
            return d.isoformat()
        except ValueError:
            continue
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--channel', required=True)
    ap.add_argument('--me', action='append', default=[])
    ap.add_argument('--files', nargs='*', default=[])
    ap.add_argument('--table', nargs='*', default=[])
    ap.add_argument('--kind', default='text')
    ap.add_argument('--date-from-name', action='store_true')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    me = {m.lower() for m in a.me}
    rows = []
    paths = []
    for p in a.files:
        if os.path.isdir(p):
            for d, _, fs in os.walk(p):
                paths += [os.path.join(d, f) for f in fs if f.lower().endswith(('.txt', '.md', '.html', '.htm'))]
        else:
            paths += glob.glob(p) or [p]
    for f in sorted(paths):
        with open(f, encoding='utf-8', errors='replace') as fh:
            t = fh.read()
        if f.lower().endswith(('.html', '.htm')):
            t = html2md(t)
        m = re.search(r'(\d{4}-\d{2}-\d{2})', os.path.basename(f)) if a.date_from_name else None
        created = iso(m.group(1)) if m else datetime.fromtimestamp(os.path.getmtime(f), tz=timezone.utc).isoformat()
        rows.append({'id': f'{a.channel}:{os.path.basename(f)}', 'source': 'generic', 'channel': a.channel,
                     'kind': a.kind, 'author': 'me', 'author_id': '', 'created': created,
                     'thread': f'{a.channel}:{os.path.basename(f)}', 'title': os.path.splitext(os.path.basename(f))[0],
                     'text': normalize(t).strip(), 'auto': False})
    for p in a.table:
        for f in glob.glob(p) or [p]:
            if f.lower().endswith('.csv'):
                with open(f, encoding='utf-8-sig', newline='') as fh:
                    data = list(csv.DictReader(fh))
            else:
                with open(f, encoding='utf-8') as fh:
                    data = [json.loads(l) for l in fh if l.strip()]
            has_author = any(pick(r, ['author', 'from', 'user', 'sender', 'user_name', 'username']) for r in data[:50])
            for i, r in enumerate(data):
                text = pick(r, ['text', 'body', 'message', 'content'])
                au = str(pick(r, ['author', 'from', 'user', 'sender', 'user_name', 'username']))
                mine = (au.lower() in me) if has_author else True
                if has_author and not mine and me and any(x in au.lower() for x in me):
                    mine = True
                thread = str(pick(r, ['thread', 'conversation', 'conversation_id', 'channel']) or f'{a.channel}:main')
                rows.append({'id': f'{a.channel}:{os.path.basename(f)}:{i}', 'source': 'generic', 'channel': a.channel,
                             'kind': a.kind, 'author': 'me' if mine else 'other',
                             'author_id': '' if mine else short_hash(au), 'created': iso(pick(r, ['date', 'created', 'timestamp', 'time', 'sent'])),
                             'thread': thread, 'title': str(pick(r, ['title', 'subject', 'channel']) or ''),
                             'text': normalize(str(text)).strip(), 'auto': False})
    rows = sorted((r for r in rows if r['text']), key=lambda r: (r['thread'], r['created']))
    write_jsonl(a.out, rows)
    mine = sum(r['author'] == 'me' for r in rows)
    print(f'{len(rows)} texts ({mine} by you, {len(rows) - mine} by others) -> {a.out}')


if __name__ == '__main__':
    main()
