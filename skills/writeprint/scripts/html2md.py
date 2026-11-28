"""Small HTML -> light markdown converter (standard library only).

Used for Jira XML exports, Jira "rendered" HTML, Outlook / Microsoft 365 HTML mail bodies.
Mentions (Jira user-hover links, Outlook @mentions) become @[Name]. Quotes become "> " lines.
"""
import html
import re
from html.parser import HTMLParser

BLOCK = {'p', 'div', 'section', 'article', 'header', 'footer', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'tr', 'table',
         'ul', 'ol', 'li', 'pre', 'blockquote', 'hr', 'dl', 'dt', 'dd', 'center', 'address'}
SKIP = {'style', 'script', 'head', 'title', 'meta', 'xml', 'o:p'}


class _Conv(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []            # list of finished lines
        self.cur = ''            # current line
        self.quote = 0
        self.lists = []          # stack of ['ul'|'ol', counter]
        self.skip = 0
        self.pre = 0
        self.link = None         # (href, is_mention, text_parts)
        self.cell = False
        self.cells = None
        self.hidden = 0
        self.stack = []

    # -- helpers
    def _prefix(self):
        return '> ' * self.quote

    def newline(self, force=False):
        line = self.cur.rstrip()
        if line or force:
            self.out.append(self._prefix() + line if line else self._prefix().rstrip())
        self.cur = ''

    def blank(self):
        self.newline()
        if self.out and self.out[-1].strip('> ').strip() != '':
            self.out.append(self._prefix().rstrip())

    def write(self, s):
        if self.link is not None:
            self.link[2].append(s)
            return
        if self.cells is not None and self.cell:
            self.cells[-1] += s
            return
        self.cur += s

    # -- parser callbacks
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        style = (a.get('style') or '').replace(' ', '').lower()
        self.stack.append(tag)
        if tag in SKIP or 'display:none' in style:
            self.skip += 1
            return
        if self.skip:
            return
        cls = a.get('class') or ''
        if tag == 'br':
            self.newline(force=True)
        elif tag in ('p', 'div', 'section', 'center', 'address', 'dl', 'dt', 'dd'):
            self.newline()
        elif tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self.blank()
            self.write('### ')
        elif tag == 'hr':
            self.blank()
            self.out.append(self._prefix() + '---')
        elif tag == 'blockquote':
            self.blank()
            self.quote += 1
        elif tag in ('ul', 'ol'):
            self.newline()
            self.lists.append([tag, 0])
        elif tag == 'li':
            self.newline()
            depth = max(0, len(self.lists) - 1)
            if self.lists and self.lists[-1][0] == 'ol':
                self.lists[-1][1] += 1
                self.write('    ' * depth + f'{self.lists[-1][1]}. ')
            else:
                self.write('    ' * depth + '* ')
        elif tag in ('b', 'strong'):
            self.write('**')
        elif tag in ('i', 'em', 'cite') and not self.pre:
            self.write('_')
        elif tag in ('code', 'tt', 'kbd', 'samp') and not self.pre:
            self.write('`')
        elif tag in ('del', 's', 'strike'):
            self.write('~~')
        elif tag == 'pre' or (tag == 'div' and 'preformatted' in cls):
            self.blank()
            self.out.append(self._prefix() + '```')
            self.pre += 1
        elif tag == 'img':
            self.write('![](%s)' % (a.get('src') or ''))
        elif tag == 'a':
            href = a.get('href') or ''
            mention = ('user-hover' in cls or 'mention' in cls or a.get('data-account-id') or
                       (href.startswith('mailto:') and 'mention' in (a.get('id') or '').lower()))
            self.link = (href, bool(mention), [])
        elif tag == 'table':
            self.newline()
        elif tag == 'tr':
            self.newline()
            self.cells = []
        elif tag in ('td', 'th'):
            if self.cells is None:
                self.cells = []
            self.cells.append('')
            self.cell = True

    def handle_endtag(self, tag):
        if self.stack and tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in ('p', 'div', 'section', 'center', 'address'):
            if tag == 'div' and self.pre:
                self.newline()
                self.out.append(self._prefix() + '```')
                self.pre -= 1
                self.blank()
                return
            self.blank() if tag == 'p' else self.newline()
        elif tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self.blank()
        elif tag == 'blockquote':
            self.newline()
            self.quote = max(0, self.quote - 1)
            self.blank()
        elif tag in ('ul', 'ol'):
            self.newline()
            if self.lists:
                self.lists.pop()
            if not self.lists:
                self.blank()
        elif tag == 'li':
            self.newline()
        elif tag in ('b', 'strong'):
            self.write('**')
        elif tag in ('i', 'em', 'cite') and not self.pre:
            self.write('_')
        elif tag in ('code', 'tt', 'kbd', 'samp') and not self.pre:
            self.write('`')
        elif tag in ('del', 's', 'strike'):
            self.write('~~')
        elif tag == 'pre':
            self.newline()
            self.out.append(self._prefix() + '```')
            self.pre = max(0, self.pre - 1)
            self.blank()
        elif tag == 'a' and self.link is not None:
            href, mention, parts = self.link
            self.link = None
            text = ''.join(parts).strip()
            if mention:
                self.write('@[%s]' % text.lstrip('@'))
            elif not text:
                pass
            elif href and href.rstrip('/') != text.rstrip('/') and not href.startswith('mailto:'):
                self.write('[%s](%s)' % (text, href))
            else:
                self.write(text)
        elif tag in ('td', 'th'):
            self.cell = False
        elif tag == 'tr' and self.cells is not None:
            cells = [re.sub(r'\s+', ' ', c).strip() for c in self.cells]
            self.cells = None
            if any(cells):
                self.out.append(self._prefix() + '| ' + ' | '.join(cells) + ' |')
        elif tag == 'table':
            self.blank()

    def handle_data(self, data):
        if self.skip:
            return
        if self.pre:
            lines = data.split('\n')
            for i, l in enumerate(lines):
                if i:
                    self.newline(force=True)
                self.cur += l
            return
        data = re.sub(r'[ \t\r\n]+', ' ', data)
        if not self.cur and self.link is None and not self.cell:
            data = data.lstrip()
        self.write(data)

    def result(self):
        self.newline()
        txt = '\n'.join(l.rstrip() for l in self.out)
        txt = re.sub(r'\*\*\s*\*\*', '', txt)
        txt = re.sub(r'(?<!\w)_\s*_(?!\w)', '', txt)
        txt = re.sub(r'\n(>\s*\n){2,}', '\n>\n', txt)
        txt = re.sub(r'\n{3,}', '\n\n', txt)
        return txt.strip()


def html2md(h):
    if not h:
        return ''
    p = _Conv()
    try:
        p.feed(h)
        p.close()
    except Exception:
        return re.sub(r'<[^>]+>', ' ', html.unescape(h)).strip()
    return p.result()


if __name__ == '__main__':
    import sys
    print(html2md(open(sys.argv[1], encoding='utf-8').read()))
