#!/usr/bin/env python3
"""Import emails into the Writeprint corpus (JSONL).

Inputs (any mix):
  --eml    .eml files or folders with .eml files (Outlook: drag messages to a folder; Thunderbird; Apple Mail)
  --mbox   .mbox files (Google Takeout, Thunderbird)
  --msg    Outlook .msg files or folders (needs: pip install extract-msg)
  --graph  JSON saved from Microsoft 365 / Outlook (Microsoft Graph "messages": {"value": [...]}, a list of
           messages, or JSON lines). Uses uniqueBody when present, which already excludes the quoted history.

The person is identified with --me (email address; repeat for aliases). Their own emails are cut down to the
text they wrote: quoted replies, forwarded messages and repeated signature blocks are removed.

Example:
  python3 import_email.py --channel email --me me@company.com --graph raw/email/sent_*.json --out corpus/email.jsonl
"""
import argparse
import collections
import email
import email.policy
import glob
import json
import mailbox
import os
import re
import sys
from datetime import timezone
from email.utils import parsedate_to_datetime, getaddresses

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_common import write_jsonl, short_hash, normalize, SIGNOFFS  # noqa: E402
from html2md import html2md  # noqa: E402

REPLY_HEADER = re.compile(
    r'(?im)^\s*(?:\*\*)?(?:on\s.{0,200}?\swrote:|am\s.{0,200}?\sschrieb.{0,40}:|le\s.{0,200}?\sa\s[ée]crit\s?:|'
    r'el\s.{0,200}?\sescribi[óo]:|il\s.{0,200}?\sha\sscritto:|на\s.{0,200}?\sнаписа:|'
    r'-{2,}\s*(?:original message|ursprüngliche nachricht|message d\'origine|mensaje original|forwarded message|'
    r'оригинално съобщение|препратено съобщение)\s*-{2,}|begin forwarded message:)')
OUTLOOK_FROM = re.compile(r'(?im)^\s*(?:\*\*)?(from|von|de|от|da|van)\s*:(?:\*\*)?\s+\S')
OUTLOOK_NEXT = re.compile(r'(?im)^\s*(?:\*\*)?(sent|date|gesendet|datum|envoy[ée]|enviado|изпратено|дата|inviato|verzonden|to|an|à|para|до|subject|betreff|objet|asunto|относно)\s*:')
AUTO_SUBJECT = re.compile(r'(?i)^(automatic reply|auto(matic)?[- ]?reply|out of (the )?office|accepted|declined|tentative|'
                          r'undeliverable|delivery status notification|read:|abwesenheit|автоматичен отговор)\b')
NOREPLY = re.compile(r'(?i)(no-?reply|do-?not-?reply|notifications?@|mailer-daemon|postmaster@)')


def cut_history(text):
    """Keep only the newest part of a message: drop quoted history and forwarded content."""
    lines = text.split('\n')
    cut = len(lines)
    m = REPLY_HEADER.search(text)
    if m:
        cut = min(cut, text[:m.start()].count('\n'))
    for i, l in enumerate(lines[:cut]):
        if OUTLOOK_FROM.match(l) and any(OUTLOOK_NEXT.match(x) for x in lines[i + 1:i + 5]):
            cut = i
            while cut > 0 and re.match(r'^\s*(_{5,}|-{3,}|\*{3,})?\s*$', lines[cut - 1]):
                cut -= 1
            break
    lines = lines[:cut]
    while lines and (lines[-1].lstrip().startswith('>') or not lines[-1].strip()):   # trailing quoted block
        lines.pop()
    for i, l in enumerate(lines):                       # standard signature delimiter
        if l.rstrip() == '--' or l.rstrip() == '-- ':
            lines = lines[:i]
            break
    return '\n'.join(lines).strip()


def body_of(msg):
    """(text, is_html) of an email.message.Message, preferring HTML for structure."""
    html_part, text_part = None, None
    for part in (msg.walk() if msg.is_multipart() else [msg]):
        if part.get_content_maintype() == 'multipart' or part.get_filename():
            continue
        ct = part.get_content_type()
        try:
            payload = part.get_content()
        except Exception:
            raw = part.get_payload(decode=True) or b''
            payload = raw.decode(part.get_content_charset() or 'utf-8', 'replace')
        if ct == 'text/html' and html_part is None:
            html_part = payload
        elif ct == 'text/plain' and text_part is None:
            text_part = payload
    if html_part:
        return html2md(html_part)
    return text_part or ''


def addr_keys(field):
    out = set()
    for name, addr in getaddresses([field or '']):
        if addr:
            out.add(addr.lower())
        if name:
            out.add(name.lower())
    return out


def row_from_message(msg, me, channel, src_id):
    frm = msg.get('From', '')
    keys = addr_keys(frm)
    mine = bool(keys & me)
    subj = normalize(str(msg.get('Subject', '') or ''))
    try:
        created = parsedate_to_datetime(msg.get('Date')).astimezone(timezone.utc).isoformat()
    except Exception:
        created = ''
    refs = (msg.get('References') or '').split()
    root = refs[0] if refs else (msg.get('In-Reply-To') or msg.get('Message-ID') or src_id)
    auto = bool(AUTO_SUBJECT.match(subj) or NOREPLY.search(frm) or msg.get('Auto-Submitted', 'no') != 'no'
                or msg.get('List-Unsubscribe') or msg.get('Precedence', '').lower() in ('bulk', 'list', 'junk'))
    text = normalize(body_of(msg))
    return {'id': 'email:' + (msg.get('Message-ID') or src_id).strip('<>'), 'source': 'email', 'channel': channel,
            'kind': 'email', 'author': 'me' if mine else 'other',
            'author_id': '' if mine else short_hash(sorted(a for a in keys if '@' in a) or sorted(keys)),
            'created': created, 'thread': 'email:' + root.strip('<>'), 'title': subj,
            'text': text, 'auto': auto, 'is_forward': bool(re.match(r'(?i)^(fw|fwd|wg|tr)\s*:', subj))}


def from_graph(path, me, channel):
    with open(path, encoding='utf-8') as f:
        raw = f.read()
    try:
        d = json.loads(raw)
        msgs = d.get('value') or d.get('messages') or [] if isinstance(d, dict) else d
    except json.JSONDecodeError:
        msgs = [json.loads(l) for l in raw.splitlines() if l.strip()]
    rows = []
    for m in msgs:
        if m.get('isDraft'):
            continue
        frm = (m.get('from') or m.get('sender') or {}).get('emailAddress') or {}
        keys = {x.lower() for x in (frm.get('address'), frm.get('name')) if x}
        if isinstance(m.get('from'), str):
            keys |= addr_keys(m['from'])
        mine = bool(keys & me)
        body = m.get('uniqueBody') or m.get('body') or {}
        if isinstance(body, str):
            content, ctype = body, 'text'
        else:
            content, ctype = body.get('content') or '', (body.get('contentType') or 'text').lower()
        if not content:
            content, ctype = m.get('bodyPreview') or '', 'text'
        text = html2md(content) if ctype == 'html' or re.search(r'</(p|div|span)>', content) else content
        subj = normalize(m.get('subject') or '')
        created = m.get('sentDateTime') or m.get('receivedDateTime') or m.get('createdDateTime') or ''
        frm_addr = frm.get('address') or ''
        auto = bool(AUTO_SUBJECT.match(subj) or NOREPLY.search(frm_addr) or
                    (m.get('inferenceClassification') == 'other' and not mine))
        rows.append({'id': 'email:' + (m.get('internetMessageId') or m.get('id') or '').strip('<>'),
                     'source': 'email', 'channel': channel, 'kind': 'email', 'author': 'me' if mine else 'other',
                     'author_id': '' if mine else short_hash(sorted(keys)), 'created': created,
                     'thread': 'email:' + (m.get('conversationId') or re.sub(r'(?i)^((re|fw|fwd|aw|wg|tr)\s*:\s*)+', '', subj)),
                     'title': subj, 'text': normalize(text), 'auto': auto,
                     'unique_body': bool(m.get('uniqueBody')),
                     'is_forward': bool(re.match(r'(?i)^(fw|fwd|wg|tr)\s*:', subj))})
    return rows


def from_msg_file(path, me, channel):
    try:
        import extract_msg
    except ImportError:
        sys.exit('Reading .msg files needs: pip install extract-msg  (or save the emails as .eml instead)')
    m = extract_msg.Message(path)
    frm = m.sender or ''
    keys = addr_keys(frm)
    mine = bool(keys & me)
    text = html2md(m.htmlBody.decode('utf-8', 'replace') if isinstance(m.htmlBody, bytes) else m.htmlBody) if m.htmlBody else (m.body or '')
    subj = normalize(m.subject or '')
    try:
        created = m.date.astimezone(timezone.utc).isoformat() if hasattr(m.date, 'astimezone') else parsedate_to_datetime(m.date).isoformat()
    except Exception:
        created = ''
    return {'id': 'email:' + (m.messageId or os.path.basename(path)).strip('<>'), 'source': 'email', 'channel': channel,
            'kind': 'email', 'author': 'me' if mine else 'other', 'author_id': '' if mine else short_hash(sorted(keys)),
            'created': created, 'thread': 'email:' + re.sub(r'(?i)^((re|fw|fwd|aw|wg|tr)\s*:\s*)+', '', subj),
            'title': subj, 'text': normalize(text), 'auto': bool(AUTO_SUBJECT.match(subj)),
            'is_forward': bool(re.match(r'(?i)^(fw|fwd|wg|tr)\s*:', subj))}


def strip_signatures(rows, min_share=0.2, min_count=5):
    """Find lines repeated at the end of many of the person's emails (signature block) and remove them.
    Short sign-off phrases ("Best regards," / "Thanks,") are kept because they are part of the style."""
    mine = [r for r in rows if r['author'] == 'me']
    tail = collections.Counter()
    for r in mine:
        ls = [l.strip() for l in r['text'].split('\n') if l.strip()]
        tail.update({re.sub(r'\s+', ' ', l.lower()) for l in ls[-10:]})
    sig = {l for l, c in tail.items() if c >= min_count and c >= min_share * max(1, len(mine))
           and not SIGNOFFS.match(l) and len(l) < 120}
    for r in mine:
        ls = r['text'].split('\n')
        while ls and (not ls[-1].strip() or re.sub(r'\s+', ' ', ls[-1].strip().lower()) in sig or
                      re.match(r'^\s*!\[\]\([^)]*\)\s*$', ls[-1])):
            ls.pop()
        r['text'] = '\n'.join(ls).strip()
    return sorted(sig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--channel', default='email')
    ap.add_argument('--me', action='append', required=True, help='your email address (repeat for aliases)')
    ap.add_argument('--eml', nargs='*', default=[])
    ap.add_argument('--mbox', nargs='*', default=[])
    ap.add_argument('--msg', nargs='*', default=[])
    ap.add_argument('--graph', nargs='*', default=[])
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    me = {m.lower() for m in a.me}
    rows = {}

    def files(patterns, ext):
        for p in patterns:
            if os.path.isdir(p):
                for d, _, fs in os.walk(p):
                    for f in fs:
                        if f.lower().endswith(ext):
                            yield os.path.join(d, f)
            else:
                yield from (glob.glob(p) or [p])

    for f in files(a.eml, '.eml'):
        with open(f, 'rb') as fh:
            msg = email.message_from_binary_file(fh, policy=email.policy.default)
        r = row_from_message(msg, me, a.channel, os.path.basename(f))
        rows[r['id']] = r
    for f in files(a.mbox, '.mbox'):
        for i, msg in enumerate(mailbox.mbox(f, factory=lambda fp: email.message_from_binary_file(fp, policy=email.policy.default))):
            r = row_from_message(msg, me, a.channel, f'{os.path.basename(f)}:{i}')
            rows[r['id']] = r
    for f in files(a.msg, '.msg'):
        r = from_msg_file(f, me, a.channel)
        rows[r['id']] = r
    for f in files(a.graph, '.json'):
        for r in from_graph(f, me, a.channel):
            rows[r['id']] = r
    out = list(rows.values())
    for r in out:
        if r['author'] == 'me' and not r.get('unique_body'):
            r['text'] = cut_history(r['text'])
        elif r['author'] == 'other':
            r['text'] = cut_history(r['text'])
    sig = strip_signatures(out)
    out = sorted((r for r in out if r['text'].strip()), key=lambda r: (r['thread'], r['created']))
    write_jsonl(a.out, out)
    mine = sum(r['author'] == 'me' for r in out)
    print(f'{len(out)} emails ({mine} by you, {len(out) - mine} by others) -> {a.out}')
    if sig:
        print('Signature lines removed from the end of your emails: ' + ' | '.join(sig[:12]))
    if mine == 0:
        print('WARNING: nothing matched --me. Check the email address. Tip: include the Sent Items folder.')


if __name__ == '__main__':
    main()
