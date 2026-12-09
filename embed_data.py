#!/usr/bin/env python3
"""Copy results.json and fpoints.json into index.html (between /*EMB_R*/ and /*EMB_F*/ markers),
so the claude.ai copy of the site shows them too. Run after changing either JSON file."""
import json,os,re
here=os.path.dirname(os.path.abspath(__file__));p=os.path.join(here,'index.html')
h=open(p).read()
for tag,f in (('EMB_R','results.json'),('EMB_F','fpoints.json'),('EMB_N','news.json')):
    fp=os.path.join(here,f)
    if not os.path.exists(fp):continue
    if ('/*'+tag+'*/') not in h:continue
    j=json.dumps(json.load(open(fp)),ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    h,n=re.subn(r'/\*'+tag+r'\*/.*?/\*'+tag+r'\*/',lambda m:'/*'+tag+'*/'+j+'/*'+tag+'*/',h,count=1,flags=re.S)
    assert n==1,tag
open(p,'w').write(h);print('embedded')
