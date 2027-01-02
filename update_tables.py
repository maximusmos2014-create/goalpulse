#!/usr/bin/env python3
"""GoalPulse auto-update (runs hourly in GitHub Actions, no AI needed).

From the public ESPN API it:
  1. rewrites the league tables D.<league>.rows in index.html (UCL, La Liga, EPL, Saudi);
  2. fills finished scores into the fixture lists ('Team — Team' -> 'Team 2:1 Team');
  3. adds final scores of prediction matches (PM) to results.json.
A league is left untouched if any of its teams cannot be matched to a name on the site.
Usage: python3 update_tables.py   (then run embed_data.py)"""
import json, os, re, sys, unicodedata, urllib.request, datetime as dt
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
IDX = os.path.join(HERE, 'index.html')
B = 'https://site.api.espn.com/apis/'
LG = {'ucl': 'uefa.champions', 'laliga': 'esp.1', 'epl': 'eng.1', 'spl': 'ksa.1', 'mls': 'usa.1'}
ALIAS = {'internazionale': 'inter', 'manchestercity': 'mancity', 'manchesterunited': 'manunited',
         'parissaintgermain': 'psg', 'borussiadortmund': 'dortmund', 'bayernmunich': 'bayern',
         'atleticomadrid': 'atletico', 'rbleipzig': 'leipzig', 'bodoglimt': 'bodoglimt',
         'clubbrugge': 'clubbrugge', 'sportingcp': 'sportingcp', 'psveindhoven': 'psv',
         'fcporto': 'porto', 'asroma': 'roma', 'tottenhamhotspur': 'tottenham',
         'newcastleunited': 'newcastle', 'brightonhovealbion': 'brighton', 'leedsunited': 'leeds',
         'afcbournemouth': 'bournemouth', 'nottinghamforest': 'nottingham', 'wolverhamptonwanderers': 'wolves',
         'westhamunited': 'westham', 'ipswichtown': 'ipswich', 'coventrycity': 'coventry', 'hullcity': 'hull',
         'celtavigo': 'celta', 'realbetis': 'betis', 'athleticclub': 'athletic', 'vfbstuttgart': 'stuttgart',
         'shakhtardonetsk': 'shakhtar', 'feyenoordrotterdam': 'feyenoord', 'slaviaprague': 'slavia',
         'slovanbratislava': 'slovan', 'aekathens': 'aek', 'lasklinz': 'lask', 'vikingfk': 'viking',
         'sabahfk': 'sabah', 'neomsc': 'neom', 'bodglimt': 'bodoglimt'}


def get(url):
    for _ in range(3):
        try:
            return json.load(urllib.request.urlopen(url, timeout=25))
        except Exception:
            pass
    return None


def nz(s):
    s = re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
    return ALIAS.get(s, s)


def js_str(s):
    return "'" + s.replace('\\', '\\\\').replace("'", "\\'") + "'"


h = open(IDX, encoding='utf-8').read()
nm_src = h[h.index('const NM={'):h.index('const NMK')]
nm_en = {}
for k, v in re.findall(r"'([^'\\]+)':\['[^'\\]*','([^'\\]*)'\]", nm_src):
    nm_en.setdefault(k, v)
by_en = {}
for ru, en in nm_en.items():
    by_en.setdefault(nz(en), ru)
    by_en.setdefault(nz(ru), ru)


def ru_name(espn_names):
    for n in espn_names:
        k = nz(n)
        if k in by_en:
            return by_en[k]
    for n in espn_names:   # loose: one name contains the other (long names only)
        k = nz(n)
        for e, ru in by_en.items():
            if len(e) >= 5 and len(k) >= 5 and (e in k or k in e):
                return ru
    return None


def league_block(src, key):
    i = src.index('const D={')
    j = src.index('\n' + key + ':{', i)
    nxt = re.search(r'\n[a-z]+:\{t:', src[j + 2:])
    end = j + 2 + nxt.start() if nxt else src.index('\n};', j)
    return j, end


changed = []
# 1. tables
for key in ('ucl', 'laliga', 'epl', 'spl'):
    j = get(f'{B}v2/sports/soccer/{LG[key]}/standings')
    try:
        entries = j['children'][0]['standings']['entries']
    except Exception:
        print('no standings', key); continue
    rows, miss = [], []
    for e in entries:
        t = e['team']
        names = [t.get('displayName', ''), t.get('shortDisplayName', ''), t.get('name', ''), t.get('location', '')]
        ru = ru_name(names)
        st = {s['name']: s.get('displayValue', '') for s in e.get('stats', [])}
        if not ru:
            miss.append(t.get('displayName')); continue
        rank = int(st.get('rank') or 99)
        P, W, Dr, Lo, F, A, Pts = (int(st.get(x) or 0) for x in ('gamesPlayed', 'wins', 'ties', 'losses', 'pointsFor', 'pointsAgainst', 'points'))
        rows.append((rank, ru, P, W, Dr, Lo, F, A, Pts))
    if miss or len(rows) < 10:
        print(key, 'skipped, unmatched:', miss); continue
    rows.sort(key=lambda r: (r[0], -r[8]))
    if key == 'ucl':
        def gd(x): return '0' if x == 0 else ('+%d' % x if x > 0 else '−%d' % -x)
        js = ','.join(f"[{js_str(r[1])},{r[2]},'{gd(r[6]-r[7])}',{r[8]}]" for r in rows)
    else:
        js = ','.join(f"[{js_str(r[1])},{r[2]},{r[3]},{r[4]},{r[5]},'{r[6]}–{r[7]}',{r[8]}]" for r in rows)
    a, b = league_block(h, key)
    blk = h[a:b]
    new = re.sub(r'\n rows:\[.*?\]\],\n', lambda m: '\n rows:[' + js + '],\n', blk, count=1, flags=re.S)
    if new != blk:
        kv = dt.datetime.now(ZoneInfo("Europe/Kyiv"))
        ru_m = ['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'][kv.month-1]
        uk_m = ['січня','лютого','березня','квітня','травня','червня','липня','серпня','вересня','жовтня','листопада','грудня'][kv.month-1]
        en_m = kv.strftime('%B')
        tm = kv.strftime('%H:%M')
        note = (f"note:{{ru:'Таблица обновлена автоматически по данным ESPN: {kv.day} {ru_m}, {tm} по Киеву.',"
                f"uk:'Таблицю оновлено автоматично за даними ESPN: {kv.day} {uk_m}, {tm} за Києвом.',"
                f"en:'Table updated automatically from ESPN: {kv.day} {en_m}, {tm} Kyiv time.'}}}}")
        new = re.sub(r"note:\{ru:'[^']*',uk:'[^']*',en:'[^']*'\}\}", lambda m: note, new, count=1)
        h = h[:a] + new + h[b:]; changed.append('table ' + key)

# 2+3. finished scores from scoreboards (yesterday, today)
now = dt.datetime.now(dt.timezone.utc)
finals = []   # (league, ru_home, ru_away, hs, as, kyiv_date)
for key, code in LG.items():
    for d in (now - dt.timedelta(days=1), now):
        sb = get(f'{B}site/v2/sports/soccer/{code}/scoreboard?dates={d.strftime("%Y%m%d")}') or {}
        for ev in sb.get('events', []):
            try:
                c = ev['competitions'][0]
                if ev['status']['type']['state'] != 'post' or ev['status']['type'].get('name') in ('STATUS_POSTPONED', 'STATUS_CANCELED', 'STATUS_ABANDONED'):
                    continue
                H = next(x for x in c['competitors'] if x['homeAway'] == 'home')
                A = next(x for x in c['competitors'] if x['homeAway'] == 'away')
                rh = ru_name([H['team'].get('displayName', ''), H['team'].get('shortDisplayName', '')])
                ra = ru_name([A['team'].get('displayName', ''), A['team'].get('shortDisplayName', '')])
                if rh and ra:
                    finals.append((key, rh, ra, int(H['score']), int(A['score'])))
            except Exception:
                pass
for key, rh, ra, hs, as_ in finals:
    if key in ('ucl', 'laliga', 'epl', 'spl'):
        a, b = league_block(h, key)
        blk = h[a:b]
        old = f"'{rh} — {ra}'"
        if old in blk:
            blk2 = blk.replace(old, f"'{rh} {hs}:{as_} {ra}'", 1)
            h = h[:a] + blk2 + h[b:]; changed.append(f'score {rh}-{ra}')

# 4. top scorers (goals) and assists from ESPN
kv = dt.datetime.now(ZoneInfo("Europe/Kyiv"))
ru_m = ['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'][kv.month-1]
uk_m = ['січня','лютого','березня','квітня','травня','червня','липня','серпня','вересня','жовтня','листопада','грудня'][kv.month-1]
src_js = f"{{ru:'ESPN, на {kv.day} {ru_m}',uk:'ESPN, на {kv.day} {uk_m}',en:'ESPN, as of {kv.day} {kv.strftime('%B')}'}}"
player_ru = {}
for ru, en in nm_en.items():
    player_ru.setdefault(nz(en), ru)
def pname(n):
    return player_ru.get(nz(n), n)
for key in ('ucl', 'laliga', 'epl', 'spl'):
    j = get(f'{B}site/v2/sports/soccer/{LG[key]}/statistics')
    try:
        stats = {x['name']: x['leaders'] for x in j['stats']}
        goals = stats['goalsLeaders'][:8]
    except Exception:
        print('no scorers', key); continue
    if not goals:
        continue
    rows = []
    for g in goals:
        a = g['athlete']; tm = a.get('team') or {}
        club = ru_name([tm.get('displayName', ''), tm.get('shortDisplayName', '')]) or tm.get('displayName', '')
        rows.append(f"[{js_str(pname(a['displayName']))},{js_str(club)},{int(g['value'])},'e{a['id']}']")
    extra = None
    ast = stats.get('assistsLeaders', [])[:3]
    if ast and key != 'spl':
        ru_l = ', '.join(f"{pname(x['athlete']['displayName'])} ({int(x['value'])})" for x in ast)
        en_l = ', '.join(f"{x['athlete']['displayName']} ({int(x['value'])})" for x in ast)
        extra = "{ru:" + js_str('Больше всех голевых передач: ' + ru_l + '.') + ",uk:" + js_str('Найбільше гольових передач: ' + ru_l + '.') + ",en:" + js_str('Most assists: ' + en_l + '.') + "}"
    a0 = h.index('const SC={'); b0 = h.index('};\n', a0)
    sc = h[a0:b0]
    m = re.search(r'\n ' + key + r':\{src:(.*?),rows:\[(?:\[.*?\])?\](,extra:(\{.*?\}))?\}(,?)(?=\n|$)', sc, flags=re.S)
    if not m:
        print('SC pattern not found', key); continue
    keep_extra = m.group(3) if key == 'spl' else None
    new = '\n ' + key + ':{src:' + src_js + ',rows:[' + ','.join(rows) + ']' + (',extra:' + (extra or keep_extra) if (extra or keep_extra) else '') + '}' + m.group(4)
    if new != m.group(0):
        sc2 = sc[:m.start()] + new + sc[m.end():]
        h = h[:a0] + sc2 + h[b0:]; changed.append('scorers ' + key)

res_path = os.path.join(HERE, 'results.json')
res = json.load(open(res_path, encoding='utf-8'))
res.setdefault('r', {})
pm = h[h.index('const PM=['):h.index('const LGN=')]
for mid, lg, hh, aa in re.findall(r"\{id:'(m\d+)',lg:'(\w+)',[^\n]*?h:'([^']+)',a:'([^']+)'", pm):
    if mid in res['r']:
        continue
    for key, rh, ra, hs, as_ in finals:
        if key == lg and rh == hh and ra == aa:
            res['r'][mid] = {'h': hs, 'a': as_}; changed.append(f'result {mid}')
json.dump(res, open(res_path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
open(IDX, 'w', encoding='utf-8').write(h)
print('changed:', ', '.join(changed) or 'nothing')
