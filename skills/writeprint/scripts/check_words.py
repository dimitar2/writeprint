#!/usr/bin/env python3
"""Check a draft against the person's word list and writing habits (Writeprint).

  python3 check_words.py --draft draft.txt [--context ctx.txt ...] [--channel jira] [--lang en]
                         [--lexicon lexicon.json] [--checks checks.json]

--context: the text being replied to, the ticket or thread, the person's own notes. Words found there are topic
words and are always allowed.

Output (for Claude, not for the person):
  NEW       words the person has never used and that are not in the context -> reword, or keep and list them
  WATCH     part of NEW that other people around them use but they never do, or that AI overuses -> reword
  NAMES?    capitalized words in mid-sentence that are not in the list -> probably names; keep only if they are
  SEEN      allowed words they used only rarely -> fine, but prefer common ones
  READABILITY  EFLAW (English) or LIX (other languages) for the draft's prose
  STYLE     habits the draft breaks (from checks.json)
Standard library only. If the optional package simplemma is installed, non-English words are matched by lemma.
Exit code 0 always.
"""
import argparse
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CONNECTORS = {'also', 'then', 'only', 'just', 'still', 'already', 'even', 'again', 'both', 'actually'}
HEDGE = re.compile(r'(?i)^(probably|maybe|perhaps|possibly|it seems|i suppose|i think|i guess)\b')
ABBREV = re.compile(r'\b(e\.g|i\.e|etc|vs|approx|incl|no|nr|cf|z\.B|d\.h|bzw|usw)\.', re.I)
BULLET = re.compile(r'^\s*(?:[*\-•]|\d+[.)])\s+')


def tokens(text):
    out = []
    text = text.replace('’', "'")
    for m in re.finditer(r"[^\W_][\w'\-]*", text):
        raw = m.group(0)
        if any(ch.isdigit() for ch in raw):
            continue
        start = m.start()
        for part in raw.split('-'):
            part = part.strip("'")
            if part:
                out.append((part, start))
            start += len(part) + 1
    return out


def is_technical(tok):
    return (len(tok) >= 2 and tok.isupper()) or bool(re.search(r'[a-z][A-Z]', tok))


def sentence_start(text, pos):
    before = text[:pos].rstrip()
    return before == '' or before[-1] in '.!?:\n*>#-' or before.endswith('@MENTION')


def strip_non_prose(text):
    """Drop things that are not the person's prose: code, quotes, links, mentions, quoted labels."""
    text = re.sub(r'```.*?(```|$)', ' ', text, flags=re.S)
    text = re.sub(r'`[^`\n]*`', ' ', text)
    text = re.sub(r'(?m)^\s*>.*$', ' ', text)
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'(?:https?|ftp)://\S+|\bwww\.\S+', ' ', text)
    text = re.sub(r'\S+@\S+\.\w+', ' ', text)
    text = re.sub(r'@\[[^\]]*\]|@[^\W\d_][\w.\-]*(?: [A-Z][\w\-]+)?', ' ', text)
    text = re.sub(r'"[^"\n]{1,60}"', ' ', text)
    return text


def sentences(text):
    t = ABBREV.sub(lambda m: m.group(0).replace('.', '<DOT>'), text)
    t = re.sub(r'\b(\d+)\.(\d+)', r'\1<DOT>\2', t)
    out = []
    for line in t.split('\n'):
        line = BULLET.sub('', line.strip())
        line = re.sub(r'^#{1,6}\s*', '', line)
        if not line:
            continue
        for p in re.split(r'(?<=[.!?…])\s+(?=[^\W_]|["(\[@*`])', line):
            p = p.replace('<DOT>', '.').strip()
            if re.search(r'[^\W\d_]', p):
                out.append(p)
    return out


def candidate_forms(w, lang, lemmatize):
    w = w.lower()
    c = {w}
    if "'" in w:
        c.add(w.split("'")[0])
    if lang.startswith('en') or not lemmatize:
        for suf, rep in (("ies", "y"), ("ied", "y"), ("es", ""), ("s", ""), ("ed", ""), ("ed", "e"), ("d", ""),
                         ("ing", ""), ("ing", "e"), ("er", ""), ("est", ""), ("ly", "")):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                c.add(w[: -len(suf)] + rep)
    if lemmatize:
        try:
            c.add(lemmatize(w).lower())
        except Exception:
            pass
    return c


def readability(prose, lang='en'):
    """EFLAW for English (lower is easier): <=20 very easy, 21-25 quite easy, 26-29 a little difficult, >=30 hard.
    LIX for other languages (lower is easier): <30 very easy, 30-39 easy, 40-49 medium, 50-59 difficult, 60+ very difficult."""
    prose = re.sub(r'\b\d+(?:[.,:/-]\d+)*\b', 'NUMBER', prose)
    sents = sentences(prose)
    ws = [w for s in sents for w in re.findall(r"[^\W_][\w'\-]*", s)]
    if len(ws) < 15 or not sents:
        return None
    n, S = len(ws), len(sents)
    if lang.startswith('en'):
        mini = sum(1 for w in ws if len(re.sub(r"[^\w]", '', w)) <= 3)
        sc = (n + mini) / S
        verdict = 'very easy' if sc <= 20 else 'quite easy' if sc <= 25 else 'a little difficult' if sc < 30 else 'hard to read'
        return 'EFLAW', sc, verdict
    long_ = sum(1 for w in ws if len(w) > 6)
    sc = n / S + 100 * long_ / n
    verdict = 'very easy' if sc < 30 else 'easy' if sc < 40 else 'medium' if sc < 50 else 'difficult' if sc < 60 else 'very difficult'
    return 'LIX', sc, verdict


def flags_of(s):
    f = 0
    for ch in s or '':
        f |= {'i': re.I, 'm': re.M, 's': re.S}.get(ch, 0)
    return f


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--draft', required=True)
    ap.add_argument('--context', nargs='*', default=[])
    ap.add_argument('--channel', default='')
    ap.add_argument('--lang', default='')
    ap.add_argument('--lexicon', default=os.path.join(HERE, 'lexicon.json'))
    ap.add_argument('--checks', default=os.path.join(HERE, 'checks.json'))
    a = ap.parse_args()
    lex = json.load(open(a.lexicon, encoding='utf-8'))
    checks = json.load(open(a.checks, encoding='utf-8')) if os.path.exists(a.checks) else {'channels': {}, 'custom': []}
    chans = checks.get('channels', {})
    ch = a.channel if a.channel in chans else (next(iter(chans)) if len(chans) == 1 else '')
    if a.channel and a.channel not in chans and chans:
        print(f"NOTE: channel '{a.channel}' has no checks; known: {', '.join(chans)}")
    C = chans.get(ch, {})
    lang = (a.lang or C.get('lang') or lex.get('lang') or 'en').lower()
    lemmatize = None
    if not lang.startswith('en'):
        try:
            import simplemma
            lemmatize = lambda w: simplemma.lemmatize(w, lang=lang[:2])  # noqa: E731
        except ImportError:
            pass

    core = set(lex['core'])
    seen = set(lex['seen']) | set(lex.get('approved', []))
    watch, ai_never = set(lex.get('watch', [])), set(lex.get('ai_never', []))
    draft = open(a.draft, encoding='utf-8').read().replace('’', "'")
    ctx_words = set()
    for p in a.context:
        for t, _ in tokens(open(p, encoding='utf-8').read()):
            ctx_words |= candidate_forms(t, lang, lemmatize)

    prose = strip_non_prose(draft)
    new, names, rare = [], [], []
    for tok, pos in tokens(prose):
        if is_technical(tok):
            continue
        forms = candidate_forms(tok, lang, lemmatize)
        if forms & core or forms & ctx_words:
            continue
        if forms & seen:
            rare.append(tok.lower())
            continue
        if tok[0].isupper() and not sentence_start(prose, pos):
            names.append(tok)
            continue
        new.append(tok.lower())

    def uniq(xs):
        out = []
        for x in xs:
            if x not in out:
                out.append(x)
        return out

    new, names, rare = uniq(new), uniq(names), uniq(rare)
    print('NEW: ' + (', '.join(new) if new else '(none)'))
    w = [x for x in new if candidate_forms(x, lang, lemmatize) & (watch | ai_never)]
    print('WATCH: ' + (', '.join(w) if w else '(none)'))
    print('NAMES?: ' + (', '.join(names) if names else '(none)'))
    print('SEEN (allowed, rarer): ' + (', '.join(rare) if rare else '(none)'))

    style = []
    low = draft.lower()
    first = re.sub(r'^(\s*(@\[[^\]]*\]|@\S+)[\s,:]*)+', '', draft.strip())
    for r in C.get('rules', []) + [r for r in checks.get('custom', []) if not r.get('channels') or ch in r['channels']]:
        try:
            rx = re.compile(r['pattern'], flags_of(r.get('flags')))
        except re.error:
            continue
        hits = list(rx.finditer(first if r.get('target') == 'start' else draft))
        if r.get('allow_after'):
            hits = [m for m in hits if not any(draft[:m.start()].lower().rstrip().endswith(x) for x in r['allow_after'])]
        if hits:
            style.append(r['message'])
    ct = C.get('contractions', {})
    for c, full in ct.get('avoid', {}).items():
        if re.search(r"\b" + re.escape(c) + r"\b", low):
            style.append(f"'{c}' - you usually write '{full}'")
    for full, c in ct.get('prefer', {}).items():
        if re.search(r"\b" + re.escape(full) + r"\b", low):
            style.append(f"'{full}' - you usually write '{c}'")
    for p in C.get('never_phrases', []):
        if re.search(r'\b' + re.escape(p) + r'\b', low):
            style.append(f"'{p}' - you never write this")
    exp = C.get('expect', {})
    if 'greeting' in exp and not re.match(r'(?i)^(' + '|'.join(re.escape(g) for g in exp['greeting']['usual']) + r')\b', first):
        style.append(f"no greeting - you open with one in {exp['greeting']['share_pct']}% of texts ({', '.join(exp['greeting']['usual'])})")
    if 'signoff' in exp:
        tail = '\n'.join(draft.strip().split('\n')[-3:]).lower()
        if not any(s.lower().rstrip(',.!') in tail for s in exp['signoff']['usual']):
            style.append(f"no sign-off - you end with one in {exp['signoff']['share_pct']}% of texts ({', '.join(exp['signoff']['usual'])})")

    sents = sentences(prose)
    opts = set(C.get('enable', [])) | set(checks.get('enable', []))
    sl = [len(re.findall(r"[^\W\d_][\w']*", s)) for s in sents]
    sc = C.get('sentence', {})
    long_warn = sc.get('long_warn', 32)
    for s, n in zip(sents, sl):
        if n > long_warn:
            style.append(f'long sentence ({n} words, yours rarely pass {long_warn}) - split it: ' + s[:60] + '...')
        if 'repeated_connectors' in opts:
            ws = [x.lower() for x in re.findall(r"[^\W\d_][\w']*", s)]
            rep = sorted(x for x in set(ws) if ws.count(x) > 1 and x in CONNECTORS)
            if rep:
                style.append('repeated word in one sentence (' + ', '.join(rep) + '): ' + s[:60] + '...')
    body = [x for x in sl if x > 2]
    if len(body) >= 4:
        med = sorted(body)[len(body) // 2]
        if med < sc.get('choppy_median_below', 6):
            style.append(f"choppy: median sentence {med} words (yours: about {sc.get('your_median', 12)}) - join dependent sentences")
    if 'double_hedge' in opts and any(HEDGE.match(x) and HEDGE.match(y) for x, y in zip(sents, sents[1:])):
        style.append('two hedged sentences in a row - keep one hedge')
    if 'mixed_bullet_case' in opts:
        letters = [b for b in re.findall(r'(?m)^\s*[*\-]\s+(\S)', draft) if b.isalpha()]
        if letters and any(b.islower() for b in letters) and any(b.isupper() for b in letters):
            style.append('bullets start with mixed capitalization')
    if 'inline_numbering' in opts and re.search(r"\b1\)[^\n]{3,}\b2\)", draft):
        style.append("inline '1) ... 2)' numbering - use sentences or a list")

    rd = readability(prose, lang)
    rc = C.get('readability', {})
    if rd is None:
        print('READABILITY: (too short to score)')
    else:
        name, score, verdict = rd
        warn = rc.get('warn_at', 26 if name == 'EFLAW' else 50)
        extra = f", your usual {rc['your_median']}" if rc.get('your_median') else ''
        print(f'READABILITY: {name} {score:.1f} - {verdict} (warn at {warn}{extra}; lower is easier)')
        if score >= warn:
            tip = "shorten the longest sentences or cut filler such as 'of the', 'it is', 'in a'" if name == 'EFLAW' else 'shorten sentences or long words'
            style.append(f'{name} {score:.0f} ({verdict}) - {tip}')
    print('STYLE: ' + ('; '.join(uniq(style)) if style else '(none)'))


if __name__ == '__main__':
    main()
