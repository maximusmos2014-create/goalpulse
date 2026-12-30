#!/usr/bin/env python3
"""Додає в розклад ліг (D.*.groups в index.html) найближчі матчі з ESPN, яких там ще немає.

Запуск: python3 fixtures_update.py [днів_уперед=8]
Нові матчі йдуть однією групою «Далі: <дати>» у кінець groups ліги, у форматі
'Команда — Команда' (рахунки потім підставляє погодинне завдання).
Назви команд беруться з NM (англійська назва -> російський ключ). Невідомі команди
пропускаються з попередженням, щоб не зламати переклади.
"""
import datetime, json, re, subprocess, sys

LEAGUES = {'laliga': 'esp.1', 'epl': 'eng.1', 'spl': 'ksa.1', 'ucl': 'uefa.champions'}
ALIAS = {'tottenham hotspur': 'Тоттенхэм', 'manchester united': 'Ман Юнайтед', 'manchester city': 'Ман Сити',
         'neom sc': 'НЕОМ', 'brighton & hove albion': 'Брайтон', 'afc bournemouth': 'Борнмут',
         'nottingham forest': 'Ноттингем', 'atlético madrid': 'Атлетико', 'athletic club': 'Атлетик',
         'real betis': 'Бетис', 'celta vigo': 'Сельта', 'racing santander': 'Расинг'}
MR = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек']
MU = ['січ', 'лют', 'бер', 'квіт', 'трав', 'черв', 'лип', 'серп', 'вер', 'жовт', 'лист', 'груд']
ME = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
MUG = ['січня', 'лютого', 'березня', 'квітня', 'травня', 'червня', 'липня', 'серпня', 'вересня', 'жовтня', 'листопада', 'грудня']
MRG = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
MEG = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']


def kyiv(dt):
    # Київ: UTC+2 взимку, UTC+3 з останньої неділі березня до останньої неділі жовтня
    y = dt.year
    def last_sun(m):
        d = datetime.datetime(y, m, 31 if m in (3, 10) else 30)
        return d - datetime.timedelta(days=(d.weekday() + 1) % 7)
    s, e = last_sun(3).replace(hour=1), last_sun(10).replace(hour=1)
    return dt + datetime.timedelta(hours=3 if s <= dt < e else 2)


def espn(lg, d):
    r = subprocess.run(['curl', '-s', '--max-time', '15',
                        f'https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/scoreboard?dates={d}'],
                       capture_output=True, text=True).stdout
    try:
        return json.loads(r).get('events', [])
    except Exception:
        return []


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    s = open('index.html', encoding='utf-8').read()
    nm = {}
    for m in re.finditer(r"'([^']+)':\['([^']*)','([^']*)'\]", s):
        nm.setdefault(m.group(3).lower(), m.group(1))

    def ru(team):
        for k in (team.get('displayName', ''), team.get('shortDisplayName', ''), team.get('name', '')):
            k = k.lower()
            if k in ALIAS:
                return ALIAS[k]
            if k in nm:
                return nm[k]
        return None

    today = datetime.datetime.now(datetime.timezone.utc).date()
    dstart = s.find('const D=')
    changed = 0
    for key, lg in LEAGUES.items():
        m = re.search(r'\n' + key + r':\{t:', s[dstart:])
        if not m:
            continue
        b0 = dstart + m.start()
        end = s.find(']]]],\n cols:', b0)
        if end < 0:
            print('!', key, 'кінець groups не знайдено'); continue
        block = s[b0:end]
        rows, dates = [], []
        seen = set()
        for i in range(days):
            for e in espn(lg, (today + datetime.timedelta(days=i)).strftime('%Y%m%d')):
                c = e['competitions'][0]
                if e['status']['type']['state'] != 'pre':
                    continue
                h = [x for x in c['competitors'] if x['homeAway'] == 'home'][0]['team']
                a = [x for x in c['competitors'] if x['homeAway'] == 'away'][0]['team']
                H, A = ru(h), ru(a)
                if not H or not A:
                    print('! невідома команда:', h.get('displayName'), '/', a.get('displayName'), '— пропущено'); continue
                if (H, A) in seen or re.search(re.escape(H) + r" (—|\d+:\d+) " + re.escape(A) + "'", block):
                    continue
                seen.add((H, A))
                t = kyiv(datetime.datetime.strptime(e['date'], '%Y-%m-%dT%H:%MZ'))
                hm = t.strftime('%H:%M')
                rows.append((t, f"[{{ru:'{t.day} {MR[t.month-1]} {hm}',uk:'{t.day} {MU[t.month-1]} {hm}',en:'{t.day} {ME[t.month-1]} {hm}'}},'{H} — {A}']"))
                dates.append(t)
        if not rows:
            continue
        rows.sort()
        d1, d2 = min(dates), max(dates)
        def rng(G):
            if d1.date() == d2.date():
                return f"{d1.day} {G[d1.month-1]}"
            if d1.month == d2.month:
                return f"{d1.day}–{d2.day} {G[d1.month-1]}"
            return f"{d1.day} {G[d1.month-1]} – {d2.day} {G[d2.month-1]}"
        lab = f"{{ru:'Дальше: {rng(MRG)}',uk:'Далі: {rng(MUG)}',en:'Next: {rng(MEG)}'}}"
        grp = f",[{lab},[{','.join(r for _, r in rows)}]]"
        s = s[:end + 3] + grp + s[end + 3:]
        changed += len(rows)
        print(key, '+', len(rows), 'матчів')
    if changed:
        open('index.html', 'w', encoding='utf-8').write(s)
    print('готово, додано', changed)


if __name__ == '__main__':
    main()
