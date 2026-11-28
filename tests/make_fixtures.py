#!/usr/bin/env python3
"""Write small synthetic fixtures (fictional people, fictional products) for the Writeprint tests.

  python3 tests/make_fixtures.py <out-dir>

Creates: jira_connector.json, jira_export.xml, slack_export/ (users.json, channels.json, <channel>/<date>.json),
graph_sent.json, mail/*.eml, teams.csv.
"""
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone

R = random.Random(42)
ME = {'jira': 'acc-alex', 'slack': 'U0ALEX', 'mail': 'alex@example.com', 'name': 'Alex Example'}
OTHERS = [('acc-sam', 'U0SAM', 'sam@example.com', 'Sam Sample'), ('acc-kim', 'U0KIM', 'kim@example.com', 'Kim Test'),
          ('acc-lee', 'U0LEE', 'lee@example.org', 'Lee Demo')]
VERS = ['4.2.1', '4.2.3', '4.3.0', '5.0.1', '5.1.2']
THINGS = ['export', 'login page', 'invoice view', 'search', 'report builder', 'upload', 'settings page', 'sync job']

MY_JIRA = [
    'Fixed in {v}', 'Fixed in {v} - the {t} needs to be updated as well.',
    'I could not reproduce this with {v}. Could you attach the file you used?',
    'I reproduced it with {v}. This is because the {t} keeps the old value after a refresh.',
    'This is expected. The {t} only shows items that are already saved, so the new one appears after you save it.',
    '@[{o}] Could you check if the {t} works with {v}? I tested it with two accounts and it worked for both.',
    'We are aware of this and working on a fix. For the time being, you can reload the {t}.',
    'The problem is that the {t} uses the old setting. It should be fixed in {v}, but we should keep it open until it is tested.',
    'I tested the {t} with {v}:\n* the first case works\n* the second case still fails with a timeout\n\nI suppose the timeout is caused by the size of the file.',
    'Reproduced.', 'Implemented in {v}', 'I am not sure this is related to the {t}. Do you see the same with {v}?',
]
OTHER_JIRA = [
    'Hey team, the {t} is broken again!! Can someone take a look asap?', 'Here is what I found: the {t} fails when I click save.',
    'Thanks, I was able to verify that the {t} works now.', 'In today\'s meeting we agreed to move this to the next release.',
    'Any update on this? The customer is waiting for the {t}.', 'I would like to know when {v} will be released.',
    'Please see the attached screenshot - the {t} shows an error.', 'Just a heads up, the {t} is slow on our side as well.',
]
MY_SLACK = ['yes, it is in {v}', 'I am checking the {t} now', '<@U0SAM> could you look at the {t}? it fails with {v}',
            'the {t} works for me with {v}', 'no, the {t} is not part of {v}', 'I will test it after lunch',
            'done, *{v}* is on the test server', 'it is because of the cache - reload the {t} and it should work',
            'I could not reproduce it. which browser do you use?', 'ok, thanks']
OTHER_SLACK = ['hey <@U0ALEX>! quick question about the {t} :sweat_smile:', 'anyone seen the {t} failing today?',
               'great, thanks a lot!!', 'I was able to fix the {t} :tada:', 'can we deploy {v} today?',
               'lol the {t} again', 'just pushed a change to the {t}', 'meeting in 5 min']
MY_MAIL = ['Hi {o},\n\nThe {t} is fixed in {v}. You can update when it suits you.\n\nBest regards,\nAlex',
           'Hi {o},\n\nI tested the {t} with {v} and it works. One thing to keep in mind: the old reports need to be created again.\n\nBest regards,\nAlex',
           'Hi {o},\n\nCould you send me the file you used for the {t}? I could not reproduce the problem with {v}.\n\nBest regards,\nAlex',
           'Hi {o},\n\nThank you for the update. We will include the {t} change in {v}.\n\nBest regards,\nAlex']
SIG = '\n\nAlex Example\nQuality Lead | Example Corp\n+1 555 0100 200'


def fill(t, other_name='Sam Sample'):
    return t.format(v=R.choice(VERS), t=R.choice(THINGS), o=other_name.split()[0])


def when(i, start=datetime(2023, 1, 5, tzinfo=timezone.utc)):
    return start + timedelta(days=i * 5 + R.randint(0, 3), hours=R.randint(8, 17), minutes=R.randint(0, 59))


def jira(out):
    nodes, items = [], []
    for k in range(1, 61):
        key = f'DEMO-{k}'
        comments = []
        n = R.randint(2, 6)
        for c in range(n):
            mine = c % 2 == 1
            o = R.choice(OTHERS)
            body = fill(R.choice(MY_JIRA if mine else OTHER_JIRA), o[3])
            body = body.replace('@[' + o[3].split()[0] + ']', '@[' + o[3] + ']')
            body = body.replace('@[{o}]', '')
            if mine and '@[' in body:
                body = body.replace('@[' + o[3] + ']', '<custom data-type="mention" id="%s">@%s</custom>' % (o[0], o[3]))
            au = {'accountId': ME['jira'], 'displayName': ME['name']} if mine else {'accountId': o[0], 'displayName': o[3]}
            comments.append({'id': str(1000 + k * 10 + c), 'author': au, 'updateAuthor': au, 'body': body,
                             'created': when(k * 3 + c).strftime('%Y-%m-%dT%H:%M:%S.000+0000')})
        if k == 7:
            comments.append({'id': '9999', 'author': {'accountId': ME['jira'], 'displayName': ME['name']},
                             'body': 'The password is Hunter2! and the token=abcDEF1234567890', 'created': when(30).strftime('%Y-%m-%dT%H:%M:%S.000+0000')})
        nodes.append({'key': key, 'fields': {'summary': f'{R.choice(THINGS).capitalize()} problem {k}',
                                             'issuetype': {'name': 'Bug' if k % 9 else 'Test'},
                                             'created': when(k * 3).strftime('%Y-%m-%dT%H:%M:%S.000+0000'),
                                             'comment': {'comments': comments[:4], 'total': len(comments)}}})
        if len(comments) > 4:
            items.append((key, nodes[-1]['fields']['summary'], comments))
    with open(os.path.join(out, 'jira_connector.json'), 'w') as f:
        json.dump({'issues': {'nodes': nodes, 'pageInfo': {'hasNextPage': False}}}, f, indent=1)
    x = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="0.92"><channel>']
    for key, summ, comments in items:
        x.append(f'<item><title>[{key}] {summ}</title><key>{key}</key><summary>{summ}</summary><type>Bug</type><comments>')
        for c in comments:
            html = '<p>' + c['body'].replace('&', '&amp;').replace('<custom', '&lt;custom').replace('</custom>', '&lt;/custom&gt;').replace('\n\n', '</p><p>').replace('\n', '<br/>') + '</p>'
            html = html.replace('&lt;custom data-type="mention" id="', '<a class="user-hover" rel="').replace('"&gt;@', '">').replace('&lt;/custom&gt;', '</a>')
            created = datetime.strptime(c['created'], '%Y-%m-%dT%H:%M:%S.000+0000').strftime('%a, %d %b %Y %H:%M:%S +0000')
            esc = html.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            x.append(f'<comment id="{c["id"]}" author="{c["author"]["accountId"]}" created="{created}">{esc}</comment>')
        x.append('</comments></item>')
    x.append('</channel></rss>')
    with open(os.path.join(out, 'jira_export.xml'), 'w') as f:
        f.write('\n'.join(x))


def slack(out):
    root = os.path.join(out, 'slack_export')
    os.makedirs(os.path.join(root, 'dev'), exist_ok=True)
    users = [{'id': ME['slack'], 'name': 'alex', 'real_name': ME['name'], 'profile': {'display_name': 'Alex', 'email': ME['mail']}}]
    users += [{'id': o[1], 'name': o[3].split()[0].lower(), 'real_name': o[3], 'profile': {'display_name': o[3].split()[0]}} for o in OTHERS]
    users.append({'id': 'B0BOT', 'name': 'deploybot', 'is_bot': True, 'profile': {}})
    json.dump(users, open(os.path.join(root, 'users.json'), 'w'))
    json.dump([{'id': 'C0DEV', 'name': 'dev'}], open(os.path.join(root, 'channels.json'), 'w'))
    for d in range(40):
        day = datetime(2024, 3, 1, tzinfo=timezone.utc) + timedelta(days=d * 9)
        msgs = []
        for i in range(6):
            mine = i % 2 == 1
            ts = (day + timedelta(minutes=17 * i)).timestamp()
            uid = ME['slack'] if mine else R.choice(OTHERS)[1]
            msgs.append({'type': 'message', 'user': uid, 'text': fill(R.choice(MY_SLACK if mine else OTHER_SLACK)), 'ts': f'{ts:.6f}'})
        msgs.append({'type': 'message', 'subtype': 'bot_message', 'bot_id': 'B0BOT', 'text': 'Deployed 5.1.2', 'ts': f'{(day + timedelta(hours=3)).timestamp():.6f}'})
        json.dump(msgs, open(os.path.join(root, 'dev', day.strftime('%Y-%m-%d') + '.json'), 'w'))


def mail(out):
    msgs = []
    for i in range(70):
        o = R.choice(OTHERS)
        sent = when(i, datetime(2024, 1, 3, tzinfo=timezone.utc))
        body = fill(R.choice(MY_MAIL), o[3]) + SIG
        quoted = f'\n\nFrom: {o[3]} <{o[2]}>\nSent: Monday, 1 January 2024 10:00\nTo: {ME["name"]}\nSubject: RE: {THINGS[i % 8]}\n\nHi Alex, can you check the {THINGS[i % 8]}?'
        html = '<html><body>' + ''.join(f'<p>{p}</p>' for p in (body + quoted).split('\n\n')).replace('\n', '<br>') + '</body></html>'
        msgs.append({'id': f'm{i}', 'internetMessageId': f'<m{i}@example.com>', 'conversationId': f'conv{i}',
                     'subject': f'RE: {THINGS[i % 8]}', 'from': {'emailAddress': {'address': ME['mail'], 'name': ME['name']}},
                     'sentDateTime': sent.isoformat(), 'body': {'contentType': 'html', 'content': html}, 'isDraft': False})
        msgs.append({'id': f'r{i}', 'internetMessageId': f'<r{i}@example.org>', 'conversationId': f'conv{i}',
                     'subject': f'{THINGS[i % 8]}', 'from': {'emailAddress': {'address': o[2], 'name': o[3]}},
                     'sentDateTime': (sent - timedelta(hours=2)).isoformat(),
                     'body': {'contentType': 'text', 'content': f'Hi Alex,\n\nCan you check the {THINGS[i % 8]}? It was working last week.\n\nThanks,\n{o[3]}'}})
    msgs.append({'id': 'auto', 'subject': 'Automatic reply: holiday', 'from': {'emailAddress': {'address': ME['mail']}},
                 'sentDateTime': '2024-05-01T10:00:00Z', 'body': {'contentType': 'text', 'content': 'I am out of office.'}})
    json.dump({'value': msgs}, open(os.path.join(out, 'graph_sent.json'), 'w'), indent=1)
    os.makedirs(os.path.join(out, 'mail'), exist_ok=True)
    for i in range(3):
        eml = (f'From: {ME["name"]} <{ME["mail"]}>\nTo: Sam Sample <sam@example.com>\nSubject: Re: upload\n'
               f'Date: Tue, 0{i + 2} Jul 2024 10:00:00 +0000\nMessage-ID: <eml{i}@example.com>\nMIME-Version: 1.0\n'
               'Content-Type: text/plain; charset=utf-8\n\nHi Sam,\n\nThe upload works in 5.1.2. I tested it with three files.\n\n'
               'Best regards,\nAlex\n\nOn Mon, 1 Jul 2024 at 09:00, Sam Sample <sam@example.com> wrote:\n> Does the upload work now?\n')
        open(os.path.join(out, 'mail', f'{i}.eml'), 'w').write(eml)


def teams(out):
    rows = ['date,author,text,conversation']
    for i in range(30):
        mine = i % 2
        t = fill(R.choice(MY_SLACK if mine else OTHER_SLACK)).replace('"', "'").replace('<@U0SAM> ', '')
        rows.append(f'2024-0{1 + i % 9}-1{i % 10} 10:00,{ME["name"] if mine else "Kim Test"},"{t}",chat-1')
    open(os.path.join(out, 'teams.csv'), 'w').write('\n'.join(rows) + '\n')


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    jira(out)
    slack(out)
    mail(out)
    teams(out)
    print('fixtures ->', out)
