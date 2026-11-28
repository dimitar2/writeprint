#!/usr/bin/env python3
"""Import Slack messages into the Writeprint corpus (JSONL).

Inputs (any mix):
  --export  a Slack workspace export: the .zip or its unpacked folder (users.json, channels.json,
            <channel>/<date>.json). Exports from the Slack admin page or from a personal data export.
  --json    message files saved from a Slack connector or the Slack API. Accepted shapes:
            a list of messages, {"messages": [...]}, or JSON lines. Each message needs text plus a user
            (user / user_id / author / user_name) and a time (ts / date / created). Optional: channel,
            thread_ts. Use this shape when copying results from a connector.

The person is identified with --me (Slack user id like U01ABCD, display name, real name or email).

Example:
  python3 import_slack.py --channel slack --me U01ABCD --export raw/slack/export.zip --out corpus/slack.jsonl
"""
import argparse
import glob
import html
import io
import json
import os
import re
import sys
import zipfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_common import write_jsonl, short_hash, normalize  # noqa: E402

AUTO_SUBTYPES = {'bot_message', 'channel_join', 'channel_leave', 'channel_topic', 'channel_purpose', 'channel_name',
                 'pinned_item', 'unpinned_item', 'group_join', 'group_leave', 'tombstone', 'huddle_thread',
                 'reminder_add', 'slackbot_response', 'channel_archive', 'bot_add', 'bot_remove'}


def mrkdwn_to_md(text, users):
    t = text or ''

    def user(m):
        uid, label = m.group(1), m.group(2)
        name = label or users.get(uid, {}).get('name') or uid
        return '@[%s]' % name
    t = re.sub(r'<@([UW][A-Z0-9]+)(?:\|([^>]+))?>', user, t)
    t = re.sub(r'<#C[A-Z0-9]+\|([^>]*)>', r'#\1', t)
    t = re.sub(r'<!(here|channel|everyone)(?:\|[^>]*)?>', r'@\1', t)
    t = re.sub(r'<!subteam\^[A-Z0-9]+\|?([^>]*)>', r'@\1', t)
    t = re.sub(r'<!date\^\d+\^[^|>]*\|([^>]*)>', r'\1', t)
    t = re.sub(r'<((?:https?|mailto):[^|>]+)\|([^>]+)>', lambda m: m.group(2) if m.group(1).startswith('mailto:') else '[%s](%s)' % (m.group(2), m.group(1)), t)
    t = re.sub(r'<((?:https?):[^>]+)>', r'\1', t)
    t = html.unescape(t)
    # *bold* -> **bold**, ~strike~ -> ~~strike~~ (outside code)
    parts = re.split(r'(```.*?```|`[^`\n]*`)', t, flags=re.S)
    for i in range(0, len(parts), 2):
        p = parts[i]
        p = re.sub(r'(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])', r'**\1**', p)
        p = re.sub(r'(?<![\w~])~(?!\s)([^~\n]+?)(?<!\s)~(?![\w~])', r'~~\1~~', p)
        p = re.sub(r'(?m)^\s*[•◦▪]\s+', '* ', p)
        parts[i] = p
    t = ''.join(parts)
    t = re.sub(r'(?m)^(>+)(?=\S)', r'\1 ', t)
    return normalize(t).strip()


def ts_iso(ts):
    if ts is None:
        return ''
    try:
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat()
    except (TypeError, ValueError):
        s = str(ts)
        try:
            d = datetime.fromisoformat(s.replace('Z', '+00:00'))
            if d.tzinfo is None:
                d = d.replace(tzinfo=timezone.utc)
            return d.isoformat()
        except ValueError:
            return s


class Source:
    """Reads files from a folder or a zip with the same API."""

    def __init__(self, path):
        self.zip = zipfile.ZipFile(path) if zipfile.is_zipfile(path) else None
        self.root = path

    def names(self):
        if self.zip:
            return [n for n in self.zip.namelist() if not n.endswith('/')]
        out = []
        for d, _, fs in os.walk(self.root):
            for f in fs:
                out.append(os.path.relpath(os.path.join(d, f), self.root).replace(os.sep, '/'))
        return out

    def load(self, name):
        if self.zip:
            with self.zip.open(name) as f:
                return json.load(io.TextIOWrapper(f, encoding='utf-8'))
        with open(os.path.join(self.root, name), encoding='utf-8') as f:
            return json.load(f)


def user_table(src):
    users = {}
    for n in src.names():
        base = n.split('/')[-1]
        if base in ('users.json', 'org_users.json') and n.count('/') <= 1:
            for u in src.load(n):
                prof = u.get('profile') or {}
                users[u['id']] = {'name': prof.get('display_name') or u.get('real_name') or u.get('name') or u['id'],
                                  'keys': {str(x).lower() for x in (u.get('id'), u.get('name'), u.get('real_name'),
                                                                     prof.get('display_name'), prof.get('real_name'),
                                                                     prof.get('email')) if x},
                                  'bot': bool(u.get('is_bot')) or u.get('id') == 'USLACKBOT'}
    return users


def channel_names(src):
    names = {}
    for n in src.names():
        base = n.split('/')[-1]
        if base in ('channels.json', 'groups.json', 'mpims.json', 'dms.json') and n.count('/') <= 1:
            for c in src.load(n):
                names[c.get('name') or c.get('id')] = 'DM' if base in ('dms.json', 'mpims.json') else '#' + (c.get('name') or c.get('id'))
    return names


def msg_row(m, chan_label, chan_key, users, me, channel):
    uid = m.get('user') or m.get('user_id') or m.get('author') or m.get('user_name') or m.get('username') or ''
    keys = set(users.get(uid, {}).get('keys', set())) | {str(uid).lower()}
    for k in ('user_name', 'username', 'author', 'real_name'):
        if m.get(k):
            keys.add(str(m[k]).lower())
    prof = m.get('user_profile') or {}
    keys |= {str(prof.get(k)).lower() for k in ('display_name', 'real_name', 'name') if prof.get(k)}
    mine = bool(keys & me)
    ts = m.get('ts') or m.get('date') or m.get('created') or m.get('timestamp')
    thread_ts = m.get('thread_ts')
    auto = (m.get('subtype') in AUTO_SUBTYPES or bool(m.get('bot_id')) or users.get(uid, {}).get('bot', False))
    text = m.get('text') or ''
    if not text and m.get('blocks'):
        text = ' '.join(b.get('text', {}).get('text', '') for b in m['blocks'] if isinstance(b.get('text'), dict))
    return {'id': f'slack:{chan_key}:{ts}', 'source': 'slack', 'channel': channel, 'kind': 'message',
            'author': 'me' if mine else 'other', 'author_id': '' if mine else short_hash(uid or sorted(keys)),
            'created': ts_iso(ts), 'thread': f'{chan_key}:{thread_ts}' if thread_ts else f'{chan_key}:main',
            'title': chan_label, 'text': mrkdwn_to_md(text, users), 'auto': auto,
            'edited': bool(m.get('edited'))}


def from_export(path, me, channel, only):
    src = Source(path)
    users = user_table(src)
    labels = channel_names(src)
    rows = []
    for n in src.names():
        parts = n.split('/')
        if len(parts) < 2 or not re.match(r'\d{4}-\d{2}-\d{2}\.json$', parts[-1]):
            continue
        ch = parts[-2]
        if only and ch not in only and labels.get(ch, '').lstrip('#') not in only:
            continue
        for m in src.load(n):
            if m.get('type') != 'message':
                continue
            rows.append(msg_row(m, labels.get(ch, '#' + ch), ch, users, me, channel))
    return rows


def from_json(path, me, channel):
    with open(path, encoding='utf-8') as f:
        raw = f.read()
    try:
        d = json.loads(raw)
        msgs = d.get('messages') if isinstance(d, dict) else d
        if isinstance(msgs, dict):
            msgs = msgs.get('matches') or []
    except json.JSONDecodeError:
        msgs = [json.loads(l) for l in raw.splitlines() if l.strip()]
    rows = []
    for m in msgs or []:
        ch = m.get('channel')
        if isinstance(ch, dict):
            ch_key, label = ch.get('id') or ch.get('name'), '#' + (ch.get('name') or ch.get('id') or '')
        else:
            ch_key, label = ch or 'unknown', ('#' + ch) if ch else '#unknown'
        rows.append(msg_row(m, label, ch_key, {}, me, channel))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--channel', default='slack')
    ap.add_argument('--me', action='append', required=True)
    ap.add_argument('--export', nargs='*', default=[])
    ap.add_argument('--json', nargs='*', default=[])
    ap.add_argument('--only', default='', help='comma-separated Slack channel names to keep (default: all)')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    me = {m.lower() for m in a.me}
    only = {x.strip().lstrip('#') for x in a.only.split(',') if x.strip()}
    rows = {}
    for p in a.export:
        for r in from_export(p, me, a.channel, only):
            rows[r['id']] = r
    for p in a.json:
        for f in glob.glob(p) or [p]:
            for r in from_json(f, me, a.channel):
                rows[r['id']] = r
    out = sorted((r for r in rows.values() if r['text'].strip()), key=lambda r: (r['thread'], r['created']))
    write_jsonl(a.out, out)
    mine = sum(r['author'] == 'me' for r in out)
    print(f'{len(out)} messages ({mine} by you, {len(out) - mine} by others) -> {a.out}')
    if mine == 0:
        print('WARNING: nothing matched --me. Check the Slack user id or name.')


if __name__ == '__main__':
    main()
