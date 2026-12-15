#!/usr/bin/env python3
"""GoalPulse → Telegram-канал. Ранок: матч дня + опитування. Вечір: рахунки дня.
Токен береться з секрету TG_BOT_TOKEN (GitHub Actions); без нього — лише показує текст (dry run)."""
import json, os, re, sys, urllib.request, datetime
from zoneinfo import ZoneInfo

KYIV = ZoneInfo('Europe/Kyiv')
CHAT = os.environ.get('TG_CHANNEL') or '@Goalpulse_ua'
TOKEN = os.environ.get('TG_BOT_TOKEN', '')
SITE = 'https://www.goalpulse.com.ua/?ref=tg'
LG = {'epl': 'АПЛ', 'laliga': 'Ла Ліга', 'ucl': 'Ліга чемпіонів', 'upl': 'УПЛ', 'spl': 'Саудівська ліга', 'mls': 'MLS',
      'seriea': 'Серія А', 'bundes': 'Бундесліга', 'ligue1': 'Ліга 1', 'uel': 'Ліга Європи'}

g = open('index.html', encoding='utf-8').read()
NM = {}
m = re.search(r"const NM=\{(.*?)\};", g, re.S)
if m:
    for k, uk in re.findall(r"'([^']+)':\['([^']*)'", m.group(1)):
        NM[k] = uk
X = lambda s: NM.get(s, s)

def utc(args):
    p = [int(x) for x in args.split(',')] + [0] * 6
    return datetime.datetime(p[0], p[1] + 1, p[2], p[3], p[4], p[5], tzinfo=datetime.timezone.utc)

def api(method, payload):
    if not TOKEN:
        print('[dry run]', method, json.dumps(payload, ensure_ascii=False, indent=1)); return
    req = urllib.request.Request(f'https://api.telegram.org/bot{TOKEN}/{method}', data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json'})
    r = json.load(urllib.request.urlopen(req, timeout=30))
    if not r.get('ok'): sys.exit(f'Telegram error: {r}')

def esc(s): return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def morning():
    hm = re.search(r"const HERO\s*=\s*\{ko:Date\.UTC\(([^)]*)\),h:'([^']*)',a:'([^']*)',lg:\{[^}]*?uk:'([^']*)'", g)
    if not hm: sys.exit('HERO not found')
    ko, h, a, lg = utc(hm.group(1)).astimezone(KYIV), X(hm.group(2)), X(hm.group(3)), hm.group(4)
    fm = re.search(r"const HERO\s*=.*?foot:\{ru:'.*?',uk:'(.*?)',en:", g, re.S)
    foot = fm.group(1) if fm else ''
    today = datetime.datetime.now(KYIV).date()
    when = ('Сьогодні' if ko.date() == today else 'Завтра' if ko.date() == today + datetime.timedelta(1) else ko.strftime('%d.%m')) + ko.strftime(' о %H:%M')
    txt = (f"⚽ <b>Матч дня: {esc(h)} — {esc(a)}</b>\n🏆 {esc(lg)} · {when}\n\n{esc(foot)}\n\n"
           f"🎯 Зроби прогноз на сайті — без ставок і грошей:\n{SITE}")
    api('sendMessage', {'chat_id': CHAT, 'text': txt, 'parse_mode': 'HTML', 'disable_web_page_preview': True})
    api('sendPoll', {'chat_id': CHAT, 'question': f'Хто виграє: {h} — {a}?',
                     'options': [{'text': h}, {'text': 'Нічия'}, {'text': a}], 'is_anonymous': True})

def evening():
    res = json.load(open('results.json', encoding='utf-8')).get('r', {})
    today = datetime.datetime.now(KYIV).date()
    rows = []
    for mid, lg, lock, h, a in re.findall(r"\{id:'(m\d+)',lg:'(\w+)',lock:Date\.UTC\(([^)]*)\),h:'([^']*)',a:'([^']*)'", g):
        if mid in res and utc(lock).astimezone(KYIV).date() == today:
            r = res[mid]; rows.append(f"{esc(X(h))} <b>{r['h']}:{r['a']}</b> {esc(X(a))} · {LG.get(lg, lg)}")
    if not rows: print('no results today'); return
    txt = "📊 <b>Рахунки дня</b>\n\n" + '\n'.join(rows) + f"\n\nХто вгадав рахунок — дивись таблицю лідерів 👉 {SITE}"
    api('sendMessage', {'chat_id': CHAT, 'text': txt, 'parse_mode': 'HTML', 'disable_web_page_preview': True})

mode = sys.argv[1] if len(sys.argv) > 1 else ('morning' if datetime.datetime.now(KYIV).hour < 15 else 'evening')
morning() if mode == 'morning' else evening()
