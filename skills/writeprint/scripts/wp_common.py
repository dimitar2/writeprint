"""Shared helpers for the Writeprint scripts.

Corpus record (one JSON object per line, written by the import_* scripts):
  id        unique id, e.g. "jira:ABC-12:c:10001", "slack:C024:1712345678.000100", "email:<message-id>"
  source    jira | slack | email | generic
  channel   free label chosen by the person, e.g. "jira-work", "slack", "email" (one style per channel)
  kind      comment | issue | message | email | text
  author    "me" or "other"
  author_id short hash of the author (others only; used to count distinct people, never their names)
  created   ISO 8601 timestamp
  thread    thread / issue / conversation id (texts in one thread are ordered by created)
  title     issue summary, email subject, channel name (context only)
  text      body as light markdown: mentions are written @[Name], quotes start with "> ", code in ``` or `
  auto      true for automated texts (bots, auto-replies, notifications) - never used for style
"""
import hashlib
import json
import re
import unicodedata

# ----------------------------------------------------------------------------- io

def read_jsonl(path):
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def write_jsonl(path, rows):
    n = 0
    with open(path, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
            n += 1
    return n


def short_hash(s, salt='writeprint'):
    return hashlib.sha1((salt + '|' + str(s)).encode('utf-8')).hexdigest()[:10]


# ----------------------------------------------------------------------------- text normalization

ZW = re.compile('[​-‍﻿  ]')


def normalize(s):
    s = unicodedata.normalize('NFC', s or '')
    s = ZW.sub(' ', s)
    s = s.replace('\r\n', '\n').replace('\r', '\n')
    return (s.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"')
            .replace('„', '"').replace('«', '"').replace('»', '"'))


# ----------------------------------------------------------------------------- secrets

SECRET_PATTERNS = [
    re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----', re.S),
    re.compile(r'(?i)\b(password|passwd|pwd|passphrase|secret|api[ _-]?key|access[ _-]?key|client[ _-]?secret|'
               r'auth[ _-]?token|token|pin)\b(\s*(?:is|was|=|:|->)\s*)(["\']?(?=[^\s,;]*[\d#$%@!&*^~+=])[^\s,;]{4,})'),
    re.compile(r'(?i)\b(password|pwd|user id|uid)=([^;\s]+)'),                       # connection strings
    re.compile(r'\bAKIA[0-9A-Z]{16}\b'),                                              # AWS
    re.compile(r'\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}'),     # JWT
    re.compile(r'\b(?:xox[abposr]-[A-Za-z0-9-]{10,}|gh[pousr]_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9_-]{20,})'),
    re.compile(r'\b[0-9a-fA-F]{32,}\b'),                                              # long hex
    re.compile(r'(?<![\w/+=.-])(?=[A-Za-z0-9+]*\d)(?=[A-Za-z0-9+]*[A-Z])(?=[A-Za-z0-9+]*[a-z])[A-Za-z0-9+]{40,}={0,2}(?![\w/+=])'),  # base64
]
EMAIL_ADDR = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')
PHONE = re.compile(r'(?<![\w+])\+\d{1,3}[ \-]?(?:\(\d+\)[ \-]?)?\d[\d \-]{6,}\d(?!\w)')


def scrub(text):
    """Remove secrets and contact details. Returns (text, number_of_replacements)."""
    n = 0

    def rep_kv(m):
        nonlocal n
        n += 1
        return m.group(1) + m.group(2) + '[SECRET]'

    def rep(_m):
        nonlocal n
        n += 1
        return '[SECRET]'

    t = SECRET_PATTERNS[0].sub(rep, text)
    t = SECRET_PATTERNS[1].sub(rep_kv, t)

    def rep_conn(m):
        nonlocal n
        n += 1
        return m.group(1) + '=[SECRET]'

    t = SECRET_PATTERNS[2].sub(rep_conn, t)
    for p in SECRET_PATTERNS[3:]:
        t = p.sub(rep, t)
    t, k = EMAIL_ADDR.subn('[EMAIL]', t)
    n += k
    t, k = PHONE.subn('[PHONE]', t)
    n += k
    return t, n


# ----------------------------------------------------------------------------- markdown cleanup

MENTION = re.compile(r'@\[([^\]\n]{1,80})\]')
IMAGE = re.compile(r'!\[[^\]]*\]\([^)]*\)')
FENCE = re.compile(r'```.*?(```|$)', re.S)
INLINE_CODE = re.compile(r'`[^`\n]+`')
LINK = re.compile(r'\[([^\]]*)\]\(([^)]*)\)')
URL = re.compile(r'(?:https?|ftp)://\S+|\bwww\.\S+')
PATHLIKE = re.compile(r'(?:[A-Za-z]:\\|\\\\)[^\s]+|(?<!\w)/(?:[\w.-]+/)+[\w.-]*')
ITALIC = re.compile(r'(?<![\w*\\])_(?!_)([^_\n]+?)_(?![\w])|(?<![\w*\\])\*(?!\*)([^*\n]+?)\*(?!\*)')
HTMLTAG = re.compile(r'</?[A-Za-z][^>\n]*>')
TABLE_LINE = re.compile(r'^\s*\|.*\|\s*$')
BULLET = re.compile(r'^\s*(?:[*\-•]|\d+[.)])\s+')
MARKERS = re.compile(r'\[(QUOTE|ITALIC_QUOTE|IMAGE|CODEBLOCK|SECRET|EMAIL|PHONE)\]|@MENTION')


def italic_is_quote(line, m, mode):
    if mode == 'none':
        return False
    inner = (m.group(1) or m.group(2)).strip()
    stripped = BULLET.sub('', line).strip()
    whole = stripped == m.group(0).strip() or stripped.rstrip(':.') == m.group(0).strip()
    return whole or len(inner.split()) >= 6


def own_markdown(body, italic_quotes='long'):
    """The person's own text with other people's text replaced by markers.
    Keeps formatting (bullets, bold, line breaks) for structure analysis."""
    body = normalize(body)
    body = MENTION.sub('@MENTION', body)
    body = IMAGE.sub('[IMAGE]', body)
    body = FENCE.sub('[CODEBLOCK]', body)
    out, in_quote = [], False
    for line in body.split('\n'):
        if line.lstrip().startswith('>'):
            if not in_quote:
                out.append('[QUOTE]')
            in_quote = True
            continue
        if line.strip() == '' and in_quote:
            continue
        in_quote = False
        if italic_quotes != 'none' and any(italic_is_quote(line, m, italic_quotes) for m in ITALIC.finditer(line)):
            line = ITALIC.sub(lambda m: '[ITALIC_QUOTE]' if italic_is_quote(line, m, italic_quotes) else m.group(0), line)
        out.append(line)
    txt = '\n'.join(out)
    txt = re.sub(r'(\[ITALIC_QUOTE\]\s*\n?\s*){2,}', '[ITALIC_QUOTE]\n', txt)
    return re.sub(r'\n{3,}', '\n\n', txt).strip()


def lexicon_text(own_md, italic_quotes='long', quoted_strings=False):
    """Plain prose for the word list: drop code, links, urls, paths, tables, html, markers.
    italic_quotes='all' also drops every italic span (for people who quote with italics)."""
    lines = [l for l in own_md.split('\n') if not TABLE_LINE.match(l)]
    t = '\n'.join(lines)
    t = INLINE_CODE.sub(' ', t)
    t = LINK.sub(lambda m: ' ' if URL.match(m.group(1).strip()) or not m.group(1).strip() else ' ', t)
    t = URL.sub(' ', t)
    t = PATHLIKE.sub(' ', t)
    if italic_quotes == 'all':
        t = ITALIC.sub(' ', t)
    else:
        t = ITALIC.sub(lambda m: m.group(1) or m.group(2), t)
    if quoted_strings:
        t = re.sub(r'"[^"\n]{25,}"', ' ', t)
    t = HTMLTAG.sub(' ', t)
    t = MARKERS.sub(' ', t)
    t = re.sub(r'~~.*?~~', ' ', t)          # struck-through (retracted) text
    t = re.sub(r'^\s*#{1,6}\s*', '', t, flags=re.M)
    t = BULLET.sub('', t)
    t = re.sub(r'(?m)^\s*\*(?=\S)', '', t)
    t = t.replace('**', '').replace('__', '')
    return re.sub(r'[ \t]+', ' ', t).strip()


def plain_context(body, limit=1500):
    """Readable version of a text (someone else's or the person's), for context display."""
    t = normalize(body)
    t = MENTION.sub(r'@\1', t)
    t = IMAGE.sub('[image]', t)
    t = FENCE.sub('[code block]', t)
    t = re.sub(r'\n{3,}', '\n\n', t).strip()
    return t if len(t) <= limit else t[:limit] + ' [...]'


def display_text(body):
    """The person's own text as shown in a blind test: mentions as @Name, images as [image]."""
    t = normalize(body)
    t = MENTION.sub(r'@\1', t)
    t = IMAGE.sub('[image]', t)
    return re.sub(r'\n{3,}', '\n\n', t).strip()


# ----------------------------------------------------------------------------- words and sentences

WORD = re.compile(r"[^\W\d_]+(?:['\-][^\W\d_]+)*")


def words(text):
    """All word tokens (letters only; numbers are skipped; hyphenated words stay whole)."""
    return WORD.findall(text.replace('’', "'"))


def tokens(text):
    """Word tokens for the word list: hyphenated words are split into parts."""
    out = []
    for raw in re.findall(r"[^\W_][\w'\-]*", text.replace('’', "'")):
        if any(ch.isdigit() for ch in raw):
            continue
        for part in raw.split('-'):
            part = part.strip("'")
            if part:
                out.append(part)
    return out


def is_technical(tok):
    """Identifiers / acronyms: ALLCAPS (2+), camelCase or mixed case inside the word."""
    if len(tok) >= 2 and tok.isupper():
        return True
    return bool(re.search(r'[a-z][A-Z]', tok))


ABBREV = re.compile(r'\b(e\.g|i\.e|etc|vs|approx|incl|no|nr|cf|resp|Mr|Mrs|Ms|Dr|z\.B|d\.h|bzw|usw|т\.е|напр)\.', re.I)


def sentences(text):
    """Sentences of a plain or light-markdown text. Each line and bullet is its own unit."""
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
            if words(p):
                out.append(p)
    return out


# ----------------------------------------------------------------------------- readability

def readability(prose, lang='en'):
    """EFLAW for English (McAlpine): (words + words of <=3 letters) / sentences. Lower is easier.
       <=20 very easy, 21-25 quite easy, 26-29 a little difficult, >=30 hard.
    LIX for other languages: words/sentences + 100 * words longer than 6 letters / words. Lower is easier.
       <30 very easy, 30-39 easy, 40-49 medium, 50-59 difficult, >=60 very difficult.
    Numbers, builds and dates count as one ordinary word. Returns (name, score, verdict) or None if too short."""
    prose = re.sub(r'\b\d+(?:[.,:/-]\d+)*\b', 'NUMBER', prose)
    sents = sentences(prose)
    ws = [w for s in sents for w in re.findall(r"[^\W_][\w'\-]*", s)]
    if len(ws) < 15 or not sents:
        return None
    n, S = len(ws), len(sents)
    if (lang or 'en').lower().startswith('en'):
        mini = sum(1 for w in ws if len(re.sub(r"[^\w]", '', w)) <= 3)
        sc = (n + mini) / S
        verdict = ('very easy' if sc <= 20 else 'quite easy' if sc <= 25 else
                   'a little difficult' if sc < 30 else 'hard to read')
        return 'EFLAW', sc, verdict
    long_ = sum(1 for w in ws if len(w) > 6)
    sc = n / S + 100 * long_ / n
    verdict = ('very easy' if sc < 30 else 'easy' if sc < 40 else 'medium' if sc < 50 else
               'difficult' if sc < 60 else 'very difficult')
    return 'LIX', sc, verdict


# ----------------------------------------------------------------------------- lemmas

def lemma_backend(lang):
    """'lemminflect' for English, 'simplemma' for other languages, or 'suffix' as a fallback."""
    from importlib.util import find_spec
    if (lang or 'en').lower().startswith('en') and find_spec('lemminflect'):
        return 'lemminflect'
    if find_spec('simplemma'):
        return 'simplemma'
    return 'suffix'


EN_NEG_BASES = {'don', 'doesn', 'didn', 'isn', 'aren', 'wasn', 'weren', 'can', 'couldn', 'wouldn', 'shouldn',
                'won', 'haven', 'hasn', 'hadn', 'mustn', 'needn', 'ain', 'shan'}


def suffix_forms(w):
    w = w.lower()
    c = {w}
    for suf, rep in (("ies", "y"), ("ied", "y"), ("es", ""), ("s", ""), ("ed", ""), ("ed", "e"), ("d", ""),
                     ("ing", ""), ("ing", "e"), ("er", ""), ("est", ""), ("ly", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            c.add(w[: -len(suf)] + rep)
    return c


def lemmas(word, lang='en', backend=None):
    """Set of lemma candidates for a word (always includes the lowercase word itself)."""
    w = word.lower()
    backend = backend or lemma_backend(lang)
    is_en = (lang or 'en').lower().startswith('en')
    if is_en and "'" in w:
        base = w.split("'")[0]
        out = {w}
        if base and base not in EN_NEG_BASES:
            out |= lemmas(base, lang, backend)
        return out
    res = {w}
    if backend == 'lemminflect' and is_en:
        from lemminflect import getAllLemmas
        for lst in getAllLemmas(w).values():
            res.update(l.lower() for l in lst)
    elif backend == 'simplemma':
        import simplemma
        try:
            res.add(simplemma.lemmatize(w, lang=(lang or 'en')[:2]).lower())
        except Exception:
            pass
    else:
        res |= suffix_forms(w)
    return res


def inflections(lemma, lang='en'):
    """All inflected forms of an English lemma (lemminflect). Other languages: just the lemma."""
    out = {lemma}
    if (lang or 'en').lower().startswith('en'):
        try:
            from lemminflect import getAllInflections
            for forms in getAllInflections(lemma).values():
                out.update(f.lower() for f in forms)
        except ImportError:
            pass
    return out


# ----------------------------------------------------------------------------- languages

def guess_lang(texts):
    """Very rough language guess from script and stop words. The person's answer in setup wins."""
    sample = ' '.join(texts[:300]).lower()
    ws = re.findall(r"[^\W\d_]+", sample)
    if not ws:
        return 'en'
    cyr = sum(1 for w in ws if re.match(r'[Ѐ-ӿ]', w)) / len(ws)
    if cyr > 0.5:
        bg = sum(w in ('и', 'на', 'да', 'се', 'е', 'за', 'не', 'че', 'това', 'са') for w in ws)
        ru = sum(w in ('и', 'на', 'не', 'что', 'это', 'как', 'в', 'с', 'по', 'я') for w in ws)
        return 'bg' if bg >= ru else 'ru'
    stops = {
        'en': ('the', 'is', 'and', 'to', 'of', 'it', 'that', 'not', 'with', 'this'),
        'de': ('der', 'die', 'und', 'ist', 'nicht', 'das', 'ich', 'mit', 'sie', 'es'),
        'fr': ('le', 'la', 'les', 'est', 'et', 'pas', 'que', 'une', 'pour', 'des'),
        'es': ('el', 'la', 'que', 'de', 'los', 'es', 'por', 'una', 'para', 'con'),
        'it': ('il', 'che', 'di', 'la', 'non', 'per', 'una', 'sono', 'con', 'del'),
        'nl': ('de', 'het', 'een', 'en', 'niet', 'van', 'dat', 'is', 'ik', 'met'),
        'pt': ('o', 'que', 'de', 'não', 'para', 'uma', 'com', 'os', 'é', 'do'),
    }
    score = {k: sum(w in v for w in ws) for k, v in stops.items()}
    return max(score, key=score.get)


GREETINGS = re.compile(
    r'^\s*(hi|hello|hey|dear|good (morning|afternoon|evening)|greetings|hallo|guten (morgen|tag)|'
    r'bonjour|salut|hola|buenos d[ií]as|ciao|buongiorno|здравей(те)?|здрасти|привет|здравствуйте|добър ден|'
    r'добро утро|hej|hoi|ol[aá]|bom dia)\b', re.I)
SIGNOFFS = re.compile(
    r'(?im)^\s*(best( regards)?|kind regards|regards|cheers|thanks( again)?|thank you|br|sincerely|'
    r'many thanks|all the best|mit freundlichen gr[üu]ßen|viele gr[üu]ße|cordialement|saludos|'
    r'поздрави|с уважение|благодаря)[,.!]?\s*$')
