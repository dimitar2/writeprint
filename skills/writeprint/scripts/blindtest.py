#!/usr/bin/env python3
"""Blind tests: can the person tell their own text from a draft written with their style profile?

  pick   python3 blindtest.py pick  --data data --dir tests --round 1 --n 12 [--channel jira]
         Picks unused holdout texts. Writes tests/round1/items.json (originals - never give this file to the
         drafting agent) and tests/round1/briefs.json (context only; fill in "facts" for each item).
  page   python3 blindtest.py page  --dir tests --round 1 [--title "..."]
         Needs tests/round1/drafts.json ({"1": "draft text", ...}) from the drafting agent. Writes
         tests/round1/blind_test.html (A/B in random order) and tests/round1/key.json.
  score  python3 blindtest.py score --dir tests --round 1 --results results.txt
         Reads the text the person copied from the page, prints the score and their notes, and records the
         round in tests/history.json.
"""
import argparse
import html
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_common import read_jsonl  # noqa: E402


def load(p, default=None):
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    return default


def save(p, obj):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def norm(t):
    t = t.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"')
    t = re.sub(r'@\[([^\]]+)\]', r'@\1', t)
    t = re.sub(r'!\[[^\]]*\]\([^)]*\)', '[image]', t)
    t = re.sub(r'[ \t]+\n', '\n', t)
    return re.sub(r'\n{3,}', '\n\n', t).strip()


def cmd_pick(a):
    hist = load(os.path.join(a.dir, 'history.json'), {'rounds': {}, 'used': []})
    used = set(hist['used'])
    hold = [m for m in read_jsonl(os.path.join(a.data, 'mine.jsonl'))
            if m['holdout'] and not m['excluded'] and m['id'] not in used and (not a.channel or m['channel'] == a.channel)]
    if not hold:
        sys.exit('No unused holdout texts left. Re-run prepare.py with a larger --holdout only if the profile has '
                 'not been built from those texts yet; otherwise stop testing here.')
    rnd = random.Random(a.seed + a.round)
    rnd.shuffle(hold)
    by_ch = {}
    for m in hold:
        by_ch.setdefault(m['channel'], []).append(m)
    picked = []
    while len(picked) < a.n and any(by_ch.values()):       # round-robin over channels
        for ch in sorted(by_ch):
            if by_ch[ch] and len(picked) < a.n:
                picked.append(by_ch[ch].pop())
    items, briefs = [], []
    for i, m in enumerate(picked, 1):
        items.append({'n': i, 'id': m['id'], 'channel': m['channel'], 'kind': m['kind'], 'title': m['title'],
                      'created': m['created'][:10], 'prev': m['prev'], 'original': norm(m['display']), 'words': m['words']})
        briefs.append({'n': i, 'channel': m['channel'], 'kind': m['kind'], 'title': m['title'], 'prev': m['prev'],
                       'length_hint': f"about {max(5, round(m['words'] / 5) * 5)} words",
                       'facts': '', 'addressee': '', 'quotes': ''})
    rd = os.path.join(a.dir, f'round{a.round}')
    save(os.path.join(rd, 'items.json'), items)
    save(os.path.join(rd, 'briefs.json'), briefs)
    print(f'{len(items)} items -> {rd}/items.json (originals, keep away from the drafter) and {rd}/briefs.json')
    print('Next: fill "facts" (what the text says, as neutral notes, no wording from the original), "addressee" '
          '(who it is for / mentions) and "quotes" (anything it quotes) in briefs.json.')


PAGE = '''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#f7f6f3;--card:#fff;--ink:#1f1f1f;--muted:#6b6b6b;--line:#e4e2dc;--accent:#3b5bdb;--sel:#e8edff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}
header{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding:14px 20px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
header h1{font-size:17px;margin:0;font-weight:600}header .prog{color:var(--muted);font-size:14px}
main{max-width:1180px;margin:0 auto;padding:18px 20px 60px}
.intro,.card,.res{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin-bottom:16px}
.card.done{border-color:#c9d3f7}
.top{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}.num{font-weight:700}.key{color:var(--muted);font-size:13px}.sum{font-weight:600}
.ctx{margin:8px 0 12px;font-size:13px;color:var(--muted);background:#faf9f7;border-left:3px solid var(--line);padding:6px 10px;white-space:pre-wrap;word-break:break-word;max-height:220px;overflow:auto}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:820px){.cols{grid-template-columns:1fr}}
.opt{border:1.5px solid var(--line);border-radius:8px;padding:10px 12px;cursor:pointer;position:relative;min-height:60px}
.opt:hover{border-color:#b8c3ef}.opt.sel{border-color:var(--accent);background:var(--sel)}
.lbl{position:absolute;top:-10px;left:10px;background:var(--card);padding:0 6px;font-weight:700;font-size:13px;color:var(--accent)}
.opt.sel .lbl{background:var(--sel)}
.body{font-size:14px;word-break:break-word}.body p{margin:0 0 6px}.body ul,.body ol{margin:2px 0 6px 18px;padding:0}
.body blockquote{margin:4px 0 6px;padding:4px 10px;border-left:3px solid #c7c7c7;color:#555;background:#f6f6f6}
.body code{background:#f1f1ef;padding:0 3px;border-radius:3px;font-size:12.5px}.body pre{background:#f1f1ef;padding:6px 8px;border-radius:6px;overflow:auto;font-size:12.5px;margin:4px 0 6px}
.note{margin-top:10px;width:100%;border:1px solid var(--line);border-radius:6px;padding:6px 8px;font:inherit;font-size:13.5px}
.res textarea{width:100%;height:150px;font:12.5px/1.4 ui-monospace,Consolas,monospace;border:1px solid var(--line);border-radius:6px;padding:8px}
button{background:var(--accent);color:#fff;border:0;border-radius:6px;padding:7px 14px;font:inherit;font-size:14px;cursor:pointer}
.small{font-size:13px;color:var(--muted)}
</style></head><body>
<header><h1>__TITLE__</h1><span class="prog" id="prog"></span></header>
<main>
<div class="intro">In each pair, one text is yours (written before you used AI, never shown to the drafting agent) and one was written by an agent from a short list of facts, using your style profile. Click the one <b>you</b> wrote. Both are cleaned the same way (mentions, quotes, apostrophes, images). If something gave the generated one away, a few words in the note field help most: those notes become rules. When done, copy the results at the bottom and paste them into the chat.</div>
<div id="list"></div>
<div class="res"><b>Results</b> <span class="small">- updates as you click</span><br><br><textarea id="out" readonly></textarea><br><br><button id="copy">Copy results</button> <span class="small" id="copied"></span></div>
</main>
<script>
const TAG=__TAG__;
const PAIRS=__PAIRS__;
const state={};
function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}
function inline(s){s=esc(s);s=s.replace(/`([^`]+)`/g,'<code>$1</code>');s=s.replace(/\\*\\*([^*]+)\\*\\*/g,'<b>$1</b>');s=s.replace(/(^|[\\s(])_([^_]+)_(?=[\\s).,:;]|$)/g,'$1<i>$2</i>');s=s.replace(/\\[([^\\]]+)\\]\\((https?:[^)]+)\\)/g,'<u>$1</u>');return s}
function md(t){const L=t.split('\\n');let h='',i=0;
 while(i<L.length){let l=L[i];
  if(/^```/.test(l.trim())){let b=[];i++;while(i<L.length&&!/^```/.test(L[i].trim())){b.push(L[i]);i++}i++;h+='<pre>'+esc(b.join('\\n'))+'</pre>';continue}
  if(/^\\s*>/.test(l)){let b=[];while(i<L.length&&/^\\s*>/.test(L[i])){b.push(L[i].replace(/^\\s*>\\s?/,''));i++}h+='<blockquote>'+b.map(inline).join('<br>')+'</blockquote>';continue}
  if(/^\\s*([*-])\\s+/.test(l)){h+='<ul>';while(i<L.length&&(/^\\s*([*-])\\s+/.test(L[i])||(L[i].trim()===''&&i+1<L.length&&/^\\s*([*-])\\s+/.test(L[i+1])))){if(L[i].trim()){const ind=L[i].match(/^\\s*/)[0].length;h+='<li style="margin-left:'+(ind>1?14:0)+'px">'+inline(L[i].replace(/^\\s*[*-]\\s+/,''))+'</li>'}i++}h+='</ul>';continue}
  if(/^\\s*\\d+[.)]\\s+/.test(l)){h+='<ol>';while(i<L.length&&/^\\s*\\d+[.)]\\s+/.test(L[i])){h+='<li>'+inline(L[i].replace(/^\\s*\\d+[.)]\\s+/,''))+'</li>';i++}h+='</ol>';continue}
  if(/^#{1,6}\\s/.test(l)){h+='<p><b>'+inline(l.replace(/^#{1,6}\\s/,''))+'</b></p>';i++;continue}
  if(l.trim()===''){i++;continue}
  let b=[];while(i<L.length&&L[i].trim()!==''&&!/^\\s*(>|[*-]\\s|\\d+[.)]\\s|```|#{1,6}\\s)/.test(L[i])){b.push(inline(L[i]));i++}h+='<p>'+b.join('<br>')+'</p>'}
 return h}
const list=document.getElementById('list');
PAIRS.forEach(p=>{const c=document.createElement('div');c.className='card';
 c.innerHTML='<div class="top"><span class="num">#'+p.n+'</span><span class="key">'+esc(p.channel)+'</span><span class="sum">'+esc(p.title)+'</span></div>'+
 '<div class="ctx"><b>Before this:</b> '+esc(p.prev)+'</div>'+
 '<div class="cols"><div class="opt" data-v="A"><span class="lbl">A</span><div class="body">'+md(p.a)+'</div></div><div class="opt" data-v="B"><span class="lbl">B</span><div class="body">'+md(p.b)+'</div></div></div>'+
 '<input class="note" placeholder="Optional: what gave the generated one away?">';
 c.querySelectorAll('.opt').forEach(o=>o.onclick=()=>{c.querySelectorAll('.opt').forEach(x=>x.classList.remove('sel'));o.classList.add('sel');state[p.n]=state[p.n]||{};state[p.n].pick=o.dataset.v;c.classList.add('done');render()});
 c.querySelector('.note').oninput=e=>{state[p.n]=state[p.n]||{};state[p.n].note=e.target.value;render()};
 list.appendChild(c)});
function render(){const done=PAIRS.filter(p=>state[p.n]&&state[p.n].pick).length;document.getElementById('prog').textContent=done+' / '+PAIRS.length+' answered';
 document.getElementById('out').value=TAG+'\\n'+PAIRS.map(p=>{const s=state[p.n]||{};return p.n+': '+(s.pick||'-')+(s.note?' | '+s.note.replace(/\\s+/g,' '):'')}).join('\\n')}
document.getElementById('copy').onclick=()=>{const t=document.getElementById('out');t.select();let ok=false;try{ok=document.execCommand('copy')}catch(e){}
 const msg=document.getElementById('copied');
 if(navigator.clipboard){navigator.clipboard.writeText(t.value).then(()=>{msg.textContent='Copied.'}).catch(()=>{msg.textContent=ok?'Copied.':'Select the text above and copy it manually.'})}else{msg.textContent=ok?'Copied.':'Select the text above and copy it manually.'}};
render();
</script></body></html>
'''


def cmd_page(a):
    rd = os.path.join(a.dir, f'round{a.round}')
    items = load(os.path.join(rd, 'items.json'))
    drafts = load(os.path.join(rd, 'drafts.json'))
    if items is None or drafts is None:
        sys.exit('items.json or drafts.json missing in ' + rd)
    if isinstance(drafts, list):
        drafts = {str(d['n']): d['text'] for d in drafts}
    rnd = random.Random(a.seed * 31 + a.round)
    pairs, key = [], {}
    for it in items:
        d = drafts.get(str(it['n']))
        if not d:
            print(f"skipping #{it['n']}: no draft")
            continue
        orig_first = rnd.random() < 0.5
        a_txt, b_txt = (it['original'], norm(d)) if orig_first else (norm(d), it['original'])
        key[str(it['n'])] = 'A' if orig_first else 'B'
        prev = it['prev'] or '(nothing - this text starts the thread)'
        pairs.append({'n': it['n'], 'channel': it['channel'], 'title': it['title'],
                      'prev': prev[:1500] + (' [...]' if len(prev) > 1500 else ''), 'a': a_txt, 'b': b_txt})
    title = a.title or f'Writeprint - blind test, round {a.round}'
    page = (PAGE.replace('__TITLE__', html.escape(title))
            .replace('__TAG__', json.dumps(f'WRITEPRINT BLINDTEST round {a.round}'))
            .replace('__PAIRS__', json.dumps(pairs, ensure_ascii=False).replace('</', '<\\/')))
    with open(os.path.join(rd, 'blind_test.html'), 'w', encoding='utf-8') as f:
        f.write(page)
    save(os.path.join(rd, 'key.json'), key)
    print(f'{len(pairs)} pairs -> {rd}/blind_test.html (answer key in key.json - do not show it)')


def cmd_score(a):
    rd = os.path.join(a.dir, f'round{a.round}')
    key = load(os.path.join(rd, 'key.json'))
    items = {str(i['n']): i for i in load(os.path.join(rd, 'items.json'))}
    text = open(a.results, encoding='utf-8').read() if a.results != '-' else sys.stdin.read()
    rows, right = [], 0
    for line in text.splitlines():
        m = re.match(r'\s*(\d+)\s*:\s*([ABab-])\s*(?:\|\s*(.*))?$', line)
        if not m or m.group(1) not in key:
            continue
        n, pick, note = m.group(1), m.group(2).upper(), (m.group(3) or '').strip()
        if pick == '-':
            rows.append((n, None, note))
            continue
        ok = pick == key[n]
        right += ok
        rows.append((n, ok, note))
    answered = sum(1 for r in rows if r[1] is not None)
    hist = load(os.path.join(a.dir, 'history.json'), {'rounds': {}, 'used': []})
    hist['rounds'][str(a.round)] = {'answered': answered, 'found_own': right,
                                    'items': [{'n': int(n), 'id': items[n]['id'], 'found_own': ok, 'note': note}
                                              for n, ok, note in rows]}
    hist['used'] = sorted(set(hist['used']) | {i['id'] for i in items.values()})
    save(os.path.join(a.dir, 'history.json'), hist)
    tot_a = sum(r['answered'] for r in hist['rounds'].values())
    tot_r = sum(r['found_own'] for r in hist['rounds'].values())
    out = [f'Round {a.round}: you found your own text in {right} of {answered} pairs'
           f' ({round(100 * right / max(1, answered))}%; 50% means the drafts cannot be told apart).',
           f'All rounds: {tot_r} of {tot_a} ({round(100 * tot_r / max(1, tot_a))}%).', '']
    for n, ok, note in rows:
        tag = 'no answer' if ok is None else ('found yours' if ok else 'picked the draft')
        out.append(f'#{n} [{items[n]["channel"]}] {tag}' + (f' - note: {note}' if note else ''))
    rep = '\n'.join(out)
    with open(os.path.join(rd, 'score.md'), 'w', encoding='utf-8') as f:
        f.write(rep + '\n')
    print(rep)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('pick')
    p.add_argument('--data', required=True)
    p.add_argument('--dir', required=True)
    p.add_argument('--round', type=int, required=True)
    p.add_argument('--n', type=int, default=12)
    p.add_argument('--channel', default='')
    p.add_argument('--seed', type=int, default=5)
    p = sub.add_parser('page')
    p.add_argument('--dir', required=True)
    p.add_argument('--round', type=int, required=True)
    p.add_argument('--title', default='')
    p.add_argument('--seed', type=int, default=5)
    p = sub.add_parser('score')
    p.add_argument('--dir', required=True)
    p.add_argument('--round', type=int, required=True)
    p.add_argument('--results', required=True, help="file with the copied results, or '-' for stdin")
    a = ap.parse_args()
    {'pick': cmd_pick, 'page': cmd_page, 'score': cmd_score}[a.cmd](a)


if __name__ == '__main__':
    main()
