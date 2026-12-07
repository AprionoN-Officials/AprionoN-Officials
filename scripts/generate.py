#!/usr/bin/env python3
"""Generate standalone animated SVG contribution cards; Python stdlib only."""
import argparse
import calendar
import datetime as dt
import html
import json
import os
from pathlib import Path
import random
import urllib.request
import urllib.error
import math

QUERY = '''query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) { contributionsCollection(from: $from, to: $to) {
    contributionCalendar { totalContributions weeks { contributionDays { date weekday contributionCount contributionLevel } } }
  } }
}'''
LEVELS = {'NONE':0,'FIRST_QUARTILE':1,'SECOND_QUARTILE':2,'THIRD_QUARTILE':3,'FOURTH_QUARTILE':4}
THEMES = {
 'dark': dict(bg='#10151D', border='#263444', text='#E3EEF9', muted='#9CAFC4', empty='#1C2734', colors=['#174A51','#16766F','#2EBDA7','#84F5D3'], bubble='#8DEBFF', glint='#E7FFFF', pill='#203745'),
 'light': dict(bg='#F8FBFE', border='#D4E0E8', text='#203344', muted='#536B7E', empty='#E7EEF4', colors=['#B0E4DB','#65CBBB','#239B8E','#087669'], bubble='#138DA7', glint='#FFFFFF', pill='#E3F1F5'),
}

def fetch(login):
    token = os.environ.get('CONTRIBUTION_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if not token:
        raise SystemExit('Set GITHUB_TOKEN or CONTRIBUTION_TOKEN; or run --demo.')
    now = dt.datetime.now(dt.timezone.utc)
    start = now - dt.timedelta(days=364)
    start = start.replace(hour=0, minute=0, second=0, microsecond=0)
    payload = {'query':QUERY, 'variables':{'login':login,'from':start.isoformat(),'to':now.isoformat()}}
    req = urllib.request.Request('https://api.github.com/graphql', data=json.dumps(payload).encode(), headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','User-Agent':'Bubble-Contribution'})
    try:
        with urllib.request.urlopen(req,timeout=45) as response:
            result = json.load(response)
    except urllib.error.HTTPError as e:
        raise SystemExit(f'GitHub API HTTP {e.code}. Check token and permissions.') from None
    if result.get('errors'):
        raise SystemExit('GitHub GraphQL error: '+ '; '.join(e.get('message','Unknown error') for e in result['errors']))
    user = result.get('data',{}).get('user')
    if not user:
        raise SystemExit('GitHub user not found or inaccessible.')
    return user['contributionsCollection']['contributionCalendar']

def demo():
    end=dt.date(2026,12,7); start=end-dt.timedelta(days=364)
    rng=random.Random(42); weeks=[]; total=0
    for i in range(365):
        date=start+dt.timedelta(days=i); weekday=(date.weekday()+1)%7
        if i==0 or weekday==0: weeks.append({'contributionDays':[]})
        chance=.10 if i<330 else .63
        n=rng.randint(1,8) if rng.random()<chance else 0; total+=n
        weeks[-1]['contributionDays'].append({'date':date.isoformat(),'weekday':weekday,'contributionCount':n,'contributionLevel':list(LEVELS)[0 if n==0 else min(4,1+(n-1)//2)]})
    return {'totalContributions':total,'weeks':weeks}

def render(data, login, theme, is_demo=False):
    t=THEMES[theme]; esc=html.escape; weeks=data['weeks']; duration=18
    if not weeks or len(weeks)>54: raise ValueError('Unexpected number of calendar weeks')
    out=[]; add=out.append
    add('<svg xmlns="http://www.w3.org/2000/svg" width="900" height="230" viewBox="0 0 900 230" role="img" aria-labelledby="title desc">')
    add(f'<title id="title">Bubble Contribution | {esc(login)}</title><desc id="desc">{data["totalContributions"]} contributions. Animated bubbles float and pop above a GitHub contribution calendar. {"Synthetic demo data." if is_demo else "GitHub contribution data."}</desc>')
    add('<style>text{font-family:system-ui,-apple-system,Segoe UI,sans-serif}.animated-only{pointer-events:none}.static-only{display:none}@media(prefers-reduced-motion:reduce){.animated-only{display:none}.static-only{display:inline}.active-cell{display:none}}</style>')
    add(f'<defs><radialGradient id="bubble" cx="33%" cy="24%" r="79%"><stop stop-color="{t["glint"]}" stop-opacity=".90"/><stop offset=".22" stop-color="{t["bubble"]}" stop-opacity=".30"/><stop offset=".72" stop-color="{t["bubble"]}" stop-opacity=".08"/><stop offset="1" stop-color="{t["bubble"]}" stop-opacity=".65"/></radialGradient></defs>')
    add(f'<rect x="1" y="1" width="898" height="228" rx="19" fill="{t["bg"]}" stroke="{t["border"]}"/>')
    add(f'<circle cx="28" cy="28" r="10" fill="url(#bubble)" stroke="{t["bubble"]}"/><circle cx="37" cy="18" r="4" fill="url(#bubble)" stroke="{t["bubble"]}"/>')
    add(f'<text x="48" y="33" font-size="20" font-weight="700" fill="{t["text"]}">Bubble Contribution</text>')
    add(f'<text x="23" y="54" font-size="11" fill="{t["muted"]}">@{esc(login)}  ·  {"DEMO / synthetic data" if is_demo else "A year of open-source activity"}</text>')
    add(f'<rect x="715" y="16" width="163" height="29" rx="14.5" fill="{t["pill"]}"/><text x="796.5" y="34.5" text-anchor="middle" font-size="12" font-weight="600" fill="{t["text"]}">{data["totalContributions"]:,} contributions</text>')
    x0=47; y0=80; step=min(15.35,819/max(1,len(weeks))); size=step-3.1
    for weekday,label in [(1,'Mon'),(3,'Wed'),(5,'Fri')]:
        add(f'<text x="15" y="{y0+weekday*step+size*.78:.2f}" font-size="9" fill="{t["muted"]}">{label}</text>')
    prevmonth=None; last_label=-10; active=[]
    for w,week in enumerate(weeks):
        days=week['contributionDays']; x=x0+w*step
        if not days: continue
        date=dt.date.fromisoformat(days[0]['date']); month=date.month
        if month!=prevmonth and w-last_label>=3:
            add(f'<text x="{x:.2f}" y="73" font-size="9.5" fill="{t["muted"]}">{calendar.month_abbr[month]}</text>'); last_label=w
        prevmonth=month
        for day in days:
            y=y0+day['weekday']*step; lvl=LEVELS[day['contributionLevel']]; count=day['contributionCount']
            rect=f'x="{x:.2f}" y="{y:.2f}" width="{size:.2f}" height="{size:.2f}" rx="3"'
            add(f'<rect {rect} fill="{t["empty"]}"/>')
            if not lvl: continue
            color=t['colors'][lvl-1]; start=.10+.66*(w/max(1,len(weeks)-1))+.014*day['weekday']; pop=start+.055; reset=.94
            title=f'{esc(day["date"])}: {count} contributions'
            add(f'<rect {rect} fill="{color}" class="static-only"><title>{title}</title></rect>')
            add(f'<rect {rect} fill="{color}" class="active-cell"><title>{title}</title><animate attributeName="opacity" values="1;1;0;0;1;1" keyTimes="0;{start:.4f};{start+.018:.4f};{reset:.4f};.98;1" dur="{duration}s" repeatCount="indefinite"/></rect>')
            active.append((x+size/2,y+size/2,lvl,start,pop))
    add('<g class="animated-only">')
    for x,y,lvl,start,pop in active:
        r=5+lvl*1.5; end=pop+.045; drift=math.sin(x*.1+y)*10; rise=16+lvl*5
        add(f'<g opacity="0"><animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="0;{start:.4f};{start+.012:.4f};{pop-.008:.4f};{pop:.4f};1" dur="{duration}s" repeatCount="indefinite"/>')
        add(f'<animateTransform attributeName="transform" type="translate" values="{x:.2f} {y:.2f};{x:.2f} {y:.2f};{x+drift:.2f} {y-rise:.2f};{x+drift:.2f} {y-rise:.2f}" keyTimes="0;{start:.4f};{pop:.4f};1" dur="{duration}s" repeatCount="indefinite"/>')
        add(f'<circle r="{r}" fill="url(#bubble)" stroke="{t["bubble"]}" stroke-width=".9"/><ellipse cx="{-r*.32:.2f}" cy="{-r*.4:.2f}" rx="{r*.25:.2f}" ry="{r*.12:.2f}" fill="{t["glint"]}" opacity=".85" transform="rotate(-35)"/></g>')
        add(f'<g transform="translate({x+drift:.2f} {y-rise:.2f})" opacity="0"><animate attributeName="opacity" values="0;0;.85;0;0" keyTimes="0;{pop-.005:.4f};{pop:.4f};{end:.4f};1" dur="{duration}s" repeatCount="indefinite"/>')
        add(f'<circle r="{r}" fill="none" stroke="{t["bubble"]}" stroke-width="1.1"><animate attributeName="r" values="{r};{r};{r*2.5};{r*2.5}" keyTimes="0;{pop:.4f};{end:.4f};1" dur="{duration}s" repeatCount="indefinite"/></circle>')
        for angle in range(0,360,90):
            a=math.radians(angle+30); dx=math.cos(a)*r*2.1; dy=math.sin(a)*r*2.1
            add(f'<circle r="1.4" fill="{t["bubble"]}"><animate attributeName="cx" values="0;0;{dx:.2f};{dx:.2f}" keyTimes="0;{pop:.4f};{end:.4f};1" dur="{duration}s" repeatCount="indefinite"/><animate attributeName="cy" values="0;0;{dy:.2f};{dy:.2f}" keyTimes="0;{pop:.4f};{end:.4f};1" dur="{duration}s" repeatCount="indefinite"/></circle>')
        add('</g>')
    add('</g>')
    add(f'<text x="23" y="211" font-size="10" fill="{t["muted"]}">BUBBLE  /  EVERY CONTRIBUTION MAKES A RIPPLE</text>')
    add(f'<text x="738" y="211" font-size="9" fill="{t["muted"]}">Less</text>')
    for i,color in enumerate([t['empty']]+t['colors']): add(f'<rect x="{762+i*15}" y="201" width="11" height="11" rx="3" fill="{color}"/>')
    add(f'<text x="840" y="211" font-size="9" fill="{t["muted"]}">More</text></svg>')
    return '\n'.join(out)

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--user',required=True); parser.add_argument('--out',default='assets'); parser.add_argument('--demo',action='store_true'); args=parser.parse_args()
    data=demo() if args.demo else fetch(args.user); output=Path(args.out); output.mkdir(parents=True,exist_ok=True)
    for theme in THEMES:
        path=output/f'bubble-{theme}.svg'; path.write_text(render(data,args.user,theme,args.demo),encoding='utf-8'); print(path)

if __name__=='__main__': main()
