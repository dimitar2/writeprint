#!/usr/bin/env python3
"""End-to-end test of the Writeprint scripts on synthetic fixtures.

  python3 tests/run_tests.py

Builds fixtures in a temporary folder, runs every importer, prepare, analyze, sample, build_lexicon,
check_words and the blind-test pick/page/score cycle, and checks the results.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(HERE, '..', 'skills', 'writeprint', 'scripts')
FAILS = []


def run(*args):
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        raise SystemExit(f'FAILED: {" ".join(args)}')
    return r.stdout


def check(cond, msg):
    print(('ok   ' if cond else 'FAIL ') + msg)
    if not cond:
        FAILS.append(msg)


def jl(p):
    return [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]


def main():
    t = tempfile.mkdtemp(prefix='writeprint-test-')
    fx = os.path.join(t, 'fx')
    run(os.path.join(HERE, 'make_fixtures.py'), fx)
    c = os.path.join(t, 'corpus')
    os.makedirs(c)
    out = run(f'{S}/import_jira.py', '--channel', 'jira', '--me', 'acc-alex', '--json', f'{fx}/jira_connector.json',
              '--out', f'{c}/jira_partial.jsonl')
    check('NOTE:' in out, 'jira importer reports truncated threads')
    run(f'{S}/import_jira.py', '--channel', 'jira', '--me', 'acc-alex', '--json', f'{fx}/jira_connector.json',
        '--xml', f'{fx}/jira_export.xml', '--out', f'{c}/jira.jsonl')
    j = jl(f'{c}/jira.jsonl')
    check(len(j) > len(jl(f'{c}/jira_partial.jsonl')), 'xml export adds the missing comments')
    check(not any(r['issue_type'] == 'Test' for r in j), 'issue type Test skipped')
    check(any('@[' in r['text'] and r['author'] == 'me' for r in j), 'mentions converted to @[Name]')
    os.remove(f'{c}/jira_partial.jsonl')

    run(f'{S}/import_slack.py', '--channel', 'slack', '--me', 'U0ALEX', '--export', f'{fx}/slack_export', '--out', f'{c}/slack.jsonl')
    s = jl(f'{c}/slack.jsonl')
    check(any(r['auto'] for r in s), 'slack bot messages marked auto')
    check(any('@[Sam]' in r['text'] for r in s), 'slack user mention resolved to name')
    check(any('**' in r['text'] for r in s if r['author'] == 'me'), 'slack *bold* converted')

    out = run(f'{S}/import_email.py', '--channel', 'email', '--me', 'alex@example.com', '--graph', f'{fx}/graph_sent.json',
              '--eml', f'{fx}/mail', '--out', f'{c}/email.jsonl')
    e = [r for r in jl(f'{c}/email.jsonl') if r['author'] == 'me']
    check(all('From:' not in r['text'] and 'wrote:' not in r['text'] for r in e), 'email reply history removed')
    check(all('Quality Lead' not in r['text'] for r in e), 'email signature block removed')
    check(sum('Best regards' in r['text'] for r in e) > len(e) * 0.8, 'email sign-off kept')
    check(any(r['auto'] for r in jl(f'{c}/email.jsonl')), 'automatic reply marked auto')

    run(f'{S}/import_generic.py', '--channel', 'teams', '--me', 'Alex Example', '--table', f'{fx}/teams.csv', '--out', f'{c}/teams.jsonl')
    g = jl(f'{c}/teams.jsonl')
    check(0 < sum(r['author'] == 'me' for r in g) < len(g), 'generic table splits me / others')

    d = os.path.join(t, 'data')
    run(f'{S}/prepare.py', '--corpus', f'{c}/*.jsonl', '--cutoff', '2025-06-01', '--holdout', '6', '--out-dir', d)
    mine = jl(f'{d}/mine.jsonl')
    summ = json.load(open(f'{d}/summary.json'))
    check(not any('Hunter2' in m['display'] or 'abcDEF1234567890' in m['display'] for m in mine), 'secrets scrubbed')
    check(all(m['excluded'] == 'ai_era' for m in mine if m['created'][:10] >= '2025-06-01'), 'AI-era texts excluded')
    check(sum(m['holdout'] for m in mine) > 0, 'holdout selected')
    check(set(summ['languages'].values()) == {'en'}, 'language detected as English')

    a = os.path.join(t, 'analysis')
    run(f'{S}/analyze.py', '--data', d, '--out', a)
    ck = json.load(open(f'{a}/checks.json'))
    check(set(ck['channels']) == {'jira', 'slack', 'email', 'teams'}, 'checks for every channel')
    check(any('greeting' in r['message'] for r in ck['channels']['jira']['rules']), 'jira: greeting rule (never greets)')
    check('greeting' in ck['channels']['email'].get('expect', {}), 'email: greeting expected (always greets)')
    check(os.path.getsize(f'{a}/analysis.md') > 2000, 'analysis report written')
    run(f'{S}/sample.py', '--data', d, '--channel', 'jira', '--n', '40', '--out', f'{a}/sample_jira.md')

    p = os.path.join(t, 'personal')
    run(f'{S}/build_lexicon.py', '--data', d, '--out', f'{p}/lexicon.json')
    lx = json.load(open(f'{p}/lexicon.json'))
    check('reproduce' in lx['core'] and 'reproduced' in lx['core'], 'lexicon holds lemma and inflections')
    check('asap' in lx['watch'] or 'heads' in lx['watch'], 'watch list holds words only others use')
    with open(f'{t}/draft.txt', 'w') as f:
        f.write('Hi Sam! I delved into the export — it is seamless now; feel free to reach out.')
    out = run(f'{S}/check_words.py', '--draft', f'{t}/draft.txt', '--lexicon', f'{p}/lexicon.json', '--checks', f'{a}/checks.json', '--channel', 'jira')
    check('delved' in out.split('\n')[0] and 'seamless' in out.split('\n')[1], 'checker flags new and AI words')
    check('em/en dash' in out and 'greeting' in out, 'checker flags dash and greeting')
    with open(f'{t}/draft2.txt', 'w') as f:
        f.write('I could not reproduce this with 5.1.2. Could you attach the file you used?')
    out = run(f'{S}/check_words.py', '--draft', f'{t}/draft2.txt', '--lexicon', f'{p}/lexicon.json', '--checks', f'{a}/checks.json', '--channel', 'jira')
    check('NEW: (none)' in out and 'STYLE: (none)' in out, 'checker passes a text in the person\'s style')

    tests = os.path.join(t, 'tests')
    run(f'{S}/blindtest.py', 'pick', '--data', d, '--dir', tests, '--round', '1', '--n', '4')
    items = json.load(open(f'{tests}/round1/items.json'))
    briefs = json.load(open(f'{tests}/round1/briefs.json'))
    check(all('original' not in b for b in briefs), 'briefs hold no original text')
    json.dump({str(i['n']): 'Draft %d.' % i['n'] for i in items}, open(f'{tests}/round1/drafts.json', 'w'))
    run(f'{S}/blindtest.py', 'page', '--dir', tests, '--round', '1')
    key = json.load(open(f'{tests}/round1/key.json'))
    html = open(f'{tests}/round1/blind_test.html').read()
    check(len(key) == len(items) and 'WRITEPRINT BLINDTEST' in html, 'blind test page and key written')
    with open(f'{tests}/res.txt', 'w') as f:
        f.write('WRITEPRINT BLINDTEST round 1\n' + '\n'.join(f'{n}: {v} | note {n}' for n, v in key.items()))
    out = run(f'{S}/blindtest.py', 'score', '--dir', tests, '--round', '1', '--results', f'{tests}/res.txt')
    check(f'{len(key)} of {len(key)}' in out, 'scoring counts correct picks')
    run(f'{S}/blindtest.py', 'pick', '--data', d, '--dir', tests, '--round', '2', '--n', '30')
    used = {i['id'] for i in items}
    check(not used & {i['id'] for i in json.load(open(f'{tests}/round2/items.json'))}, 'used holdout texts are not reused')

    print(f'\n{"ALL TESTS PASSED" if not FAILS else str(len(FAILS)) + " FAILED"} (work folder: {t})')
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main()
