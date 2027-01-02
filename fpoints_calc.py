#!/usr/bin/env python3
"""Fantasy points for GoalPulse: goal = 4, assist = 3, for every player in the pool;
coach (id "k:<club>"): win = 3, draw = 1.
Usage: python3 fpoints_calc.py [YYYY-MM-DD ...]   (Kyiv dates; default: today and yesterday)
Updates fpoints.json in place and prints the days it changed."""
import json,sys,os,urllib.request,datetime as dt
from zoneinfo import ZoneInfo
KY=ZoneInfo('Europe/Kyiv');B='https://site.api.espn.com/apis/site/v2/sports/soccer/'
LG=['uefa.champions','esp.1','eng.1','ksa.1','usa.1']
here=os.path.dirname(os.path.abspath(__file__))
IDS=json.load(open(os.path.join(here,'fantasy_ids.json')))
TEAMS=json.load(open(os.path.join(here,'fantasy_teams.json')))
def get(u):
    for _ in range(3):
        try:return json.load(urllib.request.urlopen(u,timeout=25))
        except Exception:pass
    return None
days=sys.argv[1:] or [(dt.datetime.now(KY)-dt.timedelta(days=d)).strftime('%Y-%m-%d') for d in (1,0)]
fp=json.load(open(os.path.join(here,'fpoints.json')));fp.setdefault('d',{})
for day in days:
    d0=dt.date.fromisoformat(day);pts={}
    evs={}
    for lg in LG:
        for q in (d0-dt.timedelta(days=1),d0):
            j=get(f'{B}{lg}/scoreboard?dates={q.strftime("%Y%m%d")}') or {}
            for e in j.get('events',[]):
                t=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(KY).strftime('%Y-%m-%d')
                st=e.get('status',{}).get('type',{}).get('state')
                if t==day and st in('in','post'):evs[e['id']]=lg
    for eid in evs:
        j=get(f'{B}all/summary?event={eid}') or {}
        try:
            comp=j['header']['competitions'][0]
            ct=comp['status']['type']
            if ct['state']=='post' and ct.get('name') not in('STATUS_POSTPONED','STATUS_CANCELED','STATUS_ABANDONED'):
                cs=comp['competitors']
                for c in cs:
                    o=[x for x in cs if x is not c][0]
                    club=TEAMS.get(str(c['team']['id']))
                    if club:
                        a,b=int(c.get('score') or 0),int(o.get('score') or 0)
                        v=3 if a>b else 1 if a==b else 0
                        if v: pts['k:'+club]=pts.get('k:'+club,0)+v
        except Exception:
            pass
        for r in j.get('rosters',[]):
            for p in r.get('roster',[]):
                s={x['name']:float(x.get('value') or 0) for x in p.get('stats',[])}
                v=int(s.get('totalGoals',0))*4+int(s.get('goalAssists',0))*3
                if v>0:
                    aid=p['athlete']['id'];pid=IDS.get(aid,'e'+aid);pts[pid]=pts.get(pid,0)+v
    if pts or day in fp['d']:
        if fp['d'].get(day)!=pts:print(day,len(evs),'matches',pts)
        fp['d'][day]=pts
fp['d']=dict(sorted(fp['d'].items())[-60:])
json.dump(fp,open(os.path.join(here,'fpoints.json'),'w'),ensure_ascii=False,separators=(',',':'))
