#!/usr/bin/env python3
"""GoalPulse → Telegram-канал. Ранок: матч дня + опитування. Вечір: рахунки дня.
Токен береться з секрету TG_BOT_TOKEN (GitHub Actions); без нього — лише показує текст (dry run)."""
import json, os, re, sys, urllib.request, urllib.error, datetime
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


def acc_count():
    m = re.search(r'GP_SB=\{url:"([^"]+)",key:"([^"]+)"', g)
    if not m: return None
    try:
        req = urllib.request.Request(m.group(1) + '/rest/v1/profiles?select=id', method='HEAD',
              headers={'apikey': m.group(2), 'Authorization': 'Bearer ' + m.group(2), 'Prefer': 'count=exact'})
        cr = urllib.request.urlopen(req, timeout=20).headers.get('Content-Range', '')
        return int(cr.split('/')[-1])
    except Exception:
        return None

PRIZES = ("🥇 бутси або сороконіжки до 6 000 ₴\n🥈 воротарські рукавички або форма до 4 000 ₴\n🥉 GTA 6 або FIFA 27")

def promo():
    n = acc_count()
    left = f"Зараз нас <b>{n}</b> — до розіграшу лишилося <b>{max(0, 500 - n)}</b> акаунтів!" if n else "Розіграш — щойно на сайті буде 500 акаунтів!"
    wd = datetime.datetime.now(KYIV).weekday()
    posts = [
        f"🎁 <b>Розіграш GoalPulse</b>\n\n{PRIZES}\n\nЩоб узяти участь — зареєструйся на сайті й будь активним 3 різні дні (гра, прогноз, вікторина). Безкоштовно, нічого купувати не треба.\n{left}\n\n👉 {SITE}",
        f"🧠 <b>Вікторина дня</b>\n\n5 питань про футбол — скільки вгадаєш ти? Скинь свій результат у коментарі 👇\n\n👉 {SITE}",
        f"⭐ <b>Фентезі-ліга GoalPulse</b>\n\nЗбери команду мрії з гравців топ-ліг — вони отримують очки за справжні матчі. Обжени друзів у таблиці!\n\n👉 {SITE}",
        f"🎁 <b>Нагадування про розіграш</b>\n\n{left}\nПоклич друзів — тоді розіграш буде швидше 🔥\n\n{PRIZES}\n\n👉 {SITE}",
        f"🎯 <b>Вгадай рахунок</b>\n\nТочний рахунок — 3 очки, вгаданий результат — 1. Без ставок і грошей, просто азарт і таблиця лідерів 🏆\n\n👉 {SITE}",
        f"🎁 <b>Хочеш бутси до 6 000 ₴?</b>\n\nРеєструйся на GoalPulse, грай чи роби прогнози 3 різні дні — і ти в розіграші. {left}\n\n👉 {SITE}",
        f"📱 <b>GoalPulse на телефоні</b>\n\nДодай сайт на головний екран — відкриватиметься як застосунок: рахунки, прогнози, фентезі й ігри завжди під рукою.\n\n👉 {SITE}",
    ]
    api('sendMessage', {'chat_id': CHAT, 'text': posts[wd], 'parse_mode': 'HTML', 'disable_web_page_preview': True})

def news():
    items = json.load(open('news.json', encoding='utf-8')).get('items', [])[:4]
    if not items: print('no news'); return
    rows = [f"• {esc(i['h'].get('uk') or i['h'].get('en',''))} ({LG.get(i.get('k',''), i.get('k','').upper())})" for i in items]
    txt = "📰 <b>Головні футбольні новини</b>\n\n" + '\n\n'.join(rows) + f"\n\nУсі новини й рахунки 👉 {SITE}"
    api('sendMessage', {'chat_id': CHAT, 'text': txt, 'parse_mode': 'HTML', 'disable_web_page_preview': True})


def api_r(method, payload):
    if not TOKEN:
        print('[dry run]', method, json.dumps(payload, ensure_ascii=False)); return {'message_id': 0}
    req = urllib.request.Request(f'https://api.telegram.org/bot{TOKEN}/{method}', data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json'})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        r = json.load(e)
    return r

def giveaway():
    """Закріплений пост про розіграш із живим лічильником: створює раз, далі щогодини оновлює."""
    n = acc_count()
    if n is None: print('no count'); return
    k = min(n, 500); filled = round(k / 500 * 10)
    bar = '🟩' * filled + '⬜' * (10 - filled)
    upd = datetime.datetime.now(KYIV).strftime('%d.%m о %H:%M')
    txt = (f"🎁 <b>РОЗІГРАШ GOALPULSE</b>\n\n{PRIZES}\n\n"
           f"📊 <b>Онлайн-лічильник:</b>\n{bar}\n<b>{k} / 500</b> акаунтів — до розіграшу лишилося <b>{max(0, 500 - n)}</b>\n"
           f"<i>оновлено {upd}</i>\n\n"
           "✅ Як узяти участь: зареєструйся на сайті й будь активним 3 різні дні — зіграй, зроби прогноз або вікторину. Прогрес видно на головній. Безкоштовно, нічого купувати не треба. Одна людина — один акаунт.\n"
           "🎲 Щойно буде 500 акаунтів — оберемо трьох переможців випадково.\n\n"
           f"👉 {SITE}")
    st_path = 'tg_state.json'
    st = json.load(open(st_path)) if os.path.exists(st_path) else {}
    mid = st.get('giveaway_id')
    if mid:
        if st.get('giveaway_n') == n: print('count unchanged'); return
        r = api_r('editMessageText', {'chat_id': CHAT, 'message_id': mid, 'text': txt, 'parse_mode': 'HTML', 'disable_web_page_preview': True})
        if r and (r.get('ok') or 'not modified' in str(r.get('description', ''))):
            st['giveaway_n'] = n; json.dump(st, open(st_path, 'w')); return
        print('edit failed, reposting:', r)
    r = api_r('sendMessage', {'chat_id': CHAT, 'text': txt, 'parse_mode': 'HTML', 'disable_web_page_preview': True})
    if not TOKEN: return
    if not r.get('ok'): sys.exit(f'Telegram error: {r}')
    mid = r['result']['message_id']
    p = api_r('pinChatMessage', {'chat_id': CHAT, 'message_id': mid, 'disable_notification': True})
    if not p.get('ok'): print('pin failed:', p)
    st.update(giveaway_id=mid, giveaway_n=n); json.dump(st, open(st_path, 'w'))


VID = [
 ('top5.mp4', '⚽ <b>Топ-5 бомбардирів АПЛ</b> — вгадав, хто №1?\n\n🥇 Голанд — 13\n🥈 Джексон — 9\n🥉 Калверт-Льюїн, Баррі, Ісак — по 7\n\nПовна таблиця бомбардирів усіх ліг 👉 <a href="{S}">goalpulse.com.ua</a>'),
 ('vgaday.mp4', '🔮 <b>Вгадай рахунок вихідних!</b>\n\nЛіверпуль — Тоттенгем\nМан Сіті — Галл\nАрсенал — Ман Юнайтед\n\nПиши прогнози в коментарях 👇 А на сайті за точний рахунок +3 очки 👉 <a href="{S}">зробити прогноз</a>'),
 ('quiz.mp4', '🧠 <b>Скільки ти знаєш про футбол?</b>\n\nЩодня нова вікторина на 5 питань 👉 <a href="{S}">пройти вікторину</a>'),
 ('fantasy.mp4', '🧤 <b>Фентезі GoalPulse</b> — збери команду з реальних гравців і обганяй друзів!\n\nБезкоштовно 👉 <a href="{S}">зібрати склад</a>'),
 ('team.mp4', '❤️ <b>За кого ти вболіваєш?</b> Пиши в коментарях 👇\n\nОбери свою команду на сайті — і всі її матчі, таблиця й новини під рукою 👉 <a href="{S}">goalpulse.com.ua</a>'),
 ('all.mp4', '🔥 <b>Знаєш футбол краще за друзів?</b>\n\n📊 Таблиці всіх топ-ліг\n🎯 Прогнози\n🧤 Фентезі\n🧠 Вікторина\n\nВсе українською і безкоштовно 👉 <a href="{S}">goalpulse.com.ua</a>'),
 ('prizes.mp4', '🎁 <b>Розіграш GoalPulse!</b>\n\n🥇 Бутси або сороконіжки до 6 000 ₴\n🥈 Рукавички або форма до 4 000 ₴\n🥉 GTA 6 або FIFA 27\n\nРеєструйся — участь безкоштовна 👉 <a href="{S}">goalpulse.com.ua</a>'),
]
def videos():
    import time
    base = 'https://www.goalpulse.com.ua/promo/tg/'
    for k, (f, cap) in enumerate(VID):
        p = {'chat_id': CHAT, 'video': base + f, 'caption': cap.replace('{S}', SITE), 'parse_mode': 'HTML',
             'supports_streaming': True, 'disable_notification': k > 0}
        r = api_r('sendVideo', p)
        print(f, r.get('ok'), r.get('description', ''))
        if k < len(VID) - 1: time.sleep(45)

mode = sys.argv[1] if len(sys.argv) > 1 else ('morning' if datetime.datetime.now(KYIV).hour < 15 else 'evening')
{'morning': morning, 'promo': promo, 'news': news, 'evening': evening, 'giveaway': giveaway, 'videos': videos}[mode]()
