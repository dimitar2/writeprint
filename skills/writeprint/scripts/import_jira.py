#!/usr/bin/env python3
"""Import Jira issues and comments into the Writeprint corpus (JSONL).

Inputs (any mix, several files allowed):
  --json  pages saved from the Atlassian connector (searchJiraIssuesUsingJql, view "full"), or Jira REST
          /rest/api/3/search results ({"issues": [...]}), or a plain list of issues. Comment bodies may be
          markdown (connector), Atlassian Document Format (REST v3) or HTML (renderedFields).
  --xml   Jira XML exports (Issue search -> Export -> XML). These hold every comment of each issue, so use
          them for long threads that the connector cuts off.

The person is identified with --me (account id, user name, display name or email; repeat for several).

Example:
  python3 import_jira.py --channel jira --me 5a73...ecbf --json raw/jira/*.json --xml raw/jira/export.xml \
      --skip-types Test --out corpus/jira.jsonl
"""
import argparse
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_common import write_jsonl, short_hash, normalize  # noqa: E402
from html2md import html2md  # noqa: E402

CONNECTOR_MENTION = re.compile(r'<custom data-type="mention"[^>]*>@?([^<]*)</custom>')
OTHER_CUSTOM = re.compile(r'<custom[^>]*>(.*?)</custom>', re.S)
WIKI_MENTION = re.compile(r'\[~(?:accountid:)?([^\]]+)\]')


def iso(s):
    if not s:
        return ''
    s = s.strip()
    for fmt in ('%Y-%m-%dT%H:%M:%S.%f%z', '%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S.%fZ', '%Y-%m-%d %H:%M:%S'):
        try:
            d = datetime.strptime(s, fmt)
            if d.tzinfo is None:
                d = d.replace(tzinfo=timezone.utc)
            return d.isoformat()
        except ValueError:
            pass
    try:
        return parsedate_to_datetime(s).isoformat()
    except Exception:
        return s


# ----------------------------------------------------------------------------- Atlassian Document Format

def adf2md(node, depth=0):
    if node is None:
        return ''
    if isinstance(node, list):
        return ''.join(adf2md(n, depth) for n in node)
    t = node.get('type')
    c = node.get('content') or []
    if t == 'text':
        s = node.get('text', '')
        for m in node.get('marks') or []:
            mt = m.get('type')
            if mt == 'strong':
                s = '**' + s + '**'
            elif mt == 'em':
                s = '_' + s + '_'
            elif mt == 'code':
                s = '`' + s + '`'
            elif mt == 'strike':
                s = '~~' + s + '~~'
            elif mt == 'link':
                s = '[%s](%s)' % (s, (m.get('attrs') or {}).get('href', ''))
        return s
    if t == 'mention':
        return '@[%s]' % ((node.get('attrs') or {}).get('text', '') or '').lstrip('@')
    if t == 'hardBreak':
        return '\n'
    if t in ('paragraph',):
        return adf2md(c, depth) + '\n\n'
    if t == 'heading':
        return '### ' + adf2md(c, depth) + '\n\n'
    if t == 'blockquote':
        inner = adf2md(c, depth).strip()
        return '\n'.join('> ' + l if l.strip() else '>' for l in inner.split('\n')) + '\n\n'
    if t == 'codeBlock':
        return '```\n' + adf2md(c, depth) + '\n```\n\n'
    if t in ('bulletList', 'orderedList'):
        out = ''
        for i, li in enumerate(c, 1):
            mark = '* ' if t == 'bulletList' else f'{i}. '
            txt = adf2md(li.get('content') or [], depth + 1).strip().replace('\n\n', '\n')
            out += '    ' * depth + mark + txt + '\n'
        return out + '\n'
    if t in ('mediaSingle', 'mediaGroup', 'media'):
        return '![]()'
    if t == 'rule':
        return '\n---\n\n'
    if t == 'emoji':
        return (node.get('attrs') or {}).get('text', '')
    if t == 'inlineCard':
        return (node.get('attrs') or {}).get('url', '')
    if t == 'table':
        rows = []
        for r in c:
            cells = [adf2md(cell.get('content') or []).strip().replace('\n', ' ') for cell in r.get('content') or []]
            rows.append('| ' + ' | '.join(cells) + ' |')
        return '\n'.join(rows) + '\n\n'
    return adf2md(c, depth)


def body_to_md(body):
    if body is None:
        return ''
    if isinstance(body, dict):
        return adf2md(body).strip()
    s = str(body)
    if '<custom' in s:
        s = CONNECTOR_MENTION.sub(lambda m: '@[%s]' % m.group(1).strip(), s)
        s = OTHER_CUSTOM.sub(lambda m: m.group(1), s)
    elif re.search(r'</(p|div|span|a|br)>|<br\s*/?>', s):
        s = html2md(s)
    s = WIKI_MENTION.sub(lambda m: '@[%s]' % m.group(1), s)
    return normalize(s).strip()


# ----------------------------------------------------------------------------- readers

def person_keys(p):
    if not p:
        return set()
    if isinstance(p, str):
        return {p.lower()}
    return {str(p.get(k)).lower() for k in ('accountId', 'name', 'key', 'displayName', 'emailAddress') if p.get(k)}


def is_app(p):
    return isinstance(p, dict) and (p.get('accountType') == 'app' or
                                    re.search(r'(?i)\b(automation|jira|bot)\b', p.get('displayName') or '') is not None)


def from_json_issue(n, me, channel, skip_types, include_issues):
    f = n.get('fields') or {}
    key = n.get('key') or n.get('id')
    itype = (f.get('issuetype') or {}).get('name') or ''
    if itype.lower() in skip_types:
        return []
    title = f.get('summary') or ''
    rows = []
    rep = f.get('reporter') or f.get('creator')
    desc = f.get('description')
    rendered = (n.get('renderedFields') or {}).get('description')
    if include_issues and (desc or rendered):
        mine = bool(person_keys(rep) & me)
        rows.append({'id': f'jira:{key}:issue', 'source': 'jira', 'channel': channel, 'kind': 'issue',
                     'author': 'me' if mine else 'other',
                     'author_id': '' if mine else short_hash(sorted(person_keys(rep)) or 'unknown'),
                     'created': iso(f.get('created')), 'thread': key, 'title': title, 'issue_type': itype,
                     'text': body_to_md(desc if desc else rendered), 'auto': is_app(rep)})
    comments = (f.get('comment') or {}).get('comments') or []
    rcomments = ((n.get('renderedFields') or {}).get('comment') or {}).get('comments') or []
    rmap = {c.get('id'): c.get('body') for c in rcomments}
    for c in comments:
        au = c.get('author') or {}
        mine = bool(person_keys(au) & me)
        body = c.get('body')
        if body is None or (isinstance(body, str) and not body.strip()):
            body = rmap.get(c.get('id'))
        rows.append({'id': f"jira:{key}:c:{c.get('id')}", 'source': 'jira', 'channel': channel, 'kind': 'comment',
                     'author': 'me' if mine else 'other',
                     'author_id': '' if mine else short_hash(sorted(person_keys(au)) or 'unknown'),
                     'created': iso(c.get('created')), 'thread': key, 'title': title, 'issue_type': itype,
                     'text': body_to_md(body), 'auto': is_app(au),
                     'edited_by_other': bool(c.get('updateAuthor')) and not (person_keys(c.get('updateAuthor')) & person_keys(au))})
    truncated = (f.get('comment') or {}).get('total', len(comments)) > len(comments)
    if truncated:
        rows.append({'_truncated': key})
    return rows


def iter_json_issues(d):
    if isinstance(d, list):
        yield from d
    elif isinstance(d, dict):
        if isinstance(d.get('issues'), dict):
            yield from d['issues'].get('nodes') or []
        elif isinstance(d.get('issues'), list):
            yield from d['issues']
        elif d.get('key') and d.get('fields'):
            yield d


def from_xml(path, me, channel, skip_types, include_issues):
    rows = []
    root = ET.parse(path).getroot()
    for item in root.iter('item'):
        key = item.findtext('key') or ''
        itype = item.findtext('type') or ''
        if itype.lower() in skip_types:
            continue
        title = item.findtext('summary') or item.findtext('title') or ''
        rep = item.find('reporter')
        rep_keys = set()
        if rep is not None:
            rep_keys = {x.lower() for x in (rep.get('accountid'), rep.get('username'), (rep.text or '').strip()) if x}
        desc = item.findtext('description') or ''
        if include_issues and desc.strip():
            mine = bool(rep_keys & me)
            rows.append({'id': f'jira:{key}:issue', 'source': 'jira', 'channel': channel, 'kind': 'issue',
                         'author': 'me' if mine else 'other', 'author_id': '' if mine else short_hash(sorted(rep_keys)),
                         'created': iso(item.findtext('created')), 'thread': key, 'title': title, 'issue_type': itype,
                         'text': normalize(html2md(desc)), 'auto': False})
        cs = item.find('comments')
        for c in (cs.findall('comment') if cs is not None else []):
            au = (c.get('author') or '').lower()
            mine = au in me
            rows.append({'id': f"jira:{key}:c:{c.get('id')}", 'source': 'jira', 'channel': channel, 'kind': 'comment',
                         'author': 'me' if mine else 'other', 'author_id': '' if mine else short_hash(au),
                         'created': iso(c.get('created')), 'thread': key, 'title': title, 'issue_type': itype,
                         'text': normalize(html2md(c.text or '')), 'auto': False})
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--channel', default='jira')
    ap.add_argument('--me', action='append', required=True, help='account id, user name, display name or email')
    ap.add_argument('--json', nargs='*', default=[])
    ap.add_argument('--xml', nargs='*', default=[])
    ap.add_argument('--skip-types', default='Test', help='comma-separated issue types to skip (default: Test)')
    ap.add_argument('--no-issues', action='store_true', help='comments only, skip issue descriptions')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    me = {m.lower() for m in a.me}
    skip = {t.strip().lower() for t in a.skip_types.split(',') if t.strip()}
    rows, truncated = {}, []

    def add(rs):
        for r in rs:
            if '_truncated' in r:
                truncated.append(r['_truncated'])
                continue
            if not r['text'].strip():
                continue
            rows[r['id']] = r          # later files win: XML exports complete truncated threads

    files = [f for p in a.json for f in (glob.glob(p) or [p])]
    for f in files:
        with open(f, encoding='utf-8') as fh:
            d = json.load(fh)
        for n in iter_json_issues(d):
            add(from_json_issue(n, me, a.channel, skip, not a.no_issues))
    xml_keys = set()
    for p in a.xml:
        for f in glob.glob(p) or [p]:
            rs = from_xml(f, me, a.channel, skip, not a.no_issues)
            xml_keys |= {r['thread'] for r in rs}
            add(rs)
    out = sorted(rows.values(), key=lambda r: (r['thread'], r['created']))
    write_jsonl(a.out, out)
    mine = sum(r['author'] == 'me' for r in out)
    covered = {r['thread'] for r in out if r['id'].startswith('jira:') and r['kind'] == 'comment'}
    print(f'{len(out)} texts ({mine} by you, {len(out) - mine} by others) from {len(covered)} issues -> {a.out}')
    if mine == 0:
        print('WARNING: nothing matched --me. Check the account id / name.')
    tr = sorted(set(truncated) - xml_keys)
    if tr:
        print(f'NOTE: {len(tr)} issues have more comments than the connector returned. '
              'Export them as XML for complete threads: key in (' + ', '.join(tr[:200]) + ')')


if __name__ == '__main__':
    main()
