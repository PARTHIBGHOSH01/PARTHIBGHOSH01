#!/usr/bin/env python3
"""Generate a monochrome GitHub footprint from real contribution-calendar data."""
import datetime as dt
import json
import os
import pathlib
import urllib.request
from xml.sax.saxutils import escape

QUERY = """
query($login:String!, $start:DateTime!, $end:DateTime!) {
  user(login:$login) {
    repositories(first:1, ownerAffiliations:OWNER, privacy:PUBLIC) { totalCount }
    contributionsCollection(from:$start,to:$end) {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount } }
      }
    }
  }
}
"""
PALETTE = ["#d7d7d1", "#b6b6b0", "#888882", "#545450", "#242424"]
DURATION = 30

def github_data():
    now = dt.datetime.now(dt.timezone.utc)
    start = now - dt.timedelta(days=364)
    body = json.dumps({"query":QUERY,"variables":{
        "login":"PARTHIBGHOSH01",
        "start":start.isoformat(),
        "end":now.isoformat()
    }}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization":"Bearer "+os.environ["GITHUB_TOKEN"],
                 "Content-Type":"application/json","User-Agent":"pg-profile-footprint"})
    with urllib.request.urlopen(req, timeout=60) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise RuntimeError("GitHub GraphQL returned errors: "+str(payload["errors"]))
    return payload["data"]["user"]

def render(user):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = calendar["weeks"]
    if not weeks or len(weeks)>54:
        raise ValueError("Unexpected calendar range")
    entries = [(i, d["weekday"], d["date"], int(d["contributionCount"]))
               for i, week in enumerate(weeks) for d in week["contributionDays"]]
    if not entries:
        raise ValueError("Empty calendar")
    dates = sorted(d[2] for d in entries)
    days = {d[2]: d[3] for d in entries}
    public_repos = user["repositories"]["totalCount"]
    total = sum(days.values())
    active = sum(n>0 for n in days.values())
    best = streak = 0
    for date in sorted(days):
        streak = streak + 1 if days[date] else 0
        best = max(best,streak)
    size=15
    gap=2
    step=size+gap
    left=(1000-len(weeks)*step+gap)/2
    top=202
    coordinates = {(i,j):(left+i*step+size/2,top+j*step+size/2)
                   for i,j,_,_ in entries}
    # Traverse each week in alternating directions to form a single snake trail.
    traversal = sorted(coordinates, key=lambda p:(p[0], p[1] if p[0]%2==0 else -p[1]))
    points = [coordinates[k] for k in traversal]
    distances = [0.0]
    for a,b in zip(points,points[1:]):
        distances.append(distances[-1]+((b[0]-a[0])**2+(b[1]-a[1])**2)**0.5)
    length = max(distances[-1],1)
    order={p:distances[i]/length for i,p in enumerate(traversal)}
    path = "M"+" L".join(f"{x:.1f},{y:.1f}" for x,y in points)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="400" viewBox="0 0 1000 400" role="img" aria-labelledby="title desc">',
           '<title id="title">GitHub digital footprint</title>',
           f'<desc id="desc">{total} contributions over {len(days)} days, {active} active days, longest active streak {best} days, {public_repos} public repositories. Animated snake traverses the calendar.</desc>',
           '<rect width="1000" height="400" rx="16" fill="#eeeee9"/>',
           '<g font-family="Arial,Helvetica,sans-serif" fill="#171717">',
           '<text x="30" y="38" font-size="22" font-weight="700">Digital footprint</text>',
           f'<text x="970" y="37" text-anchor="end" font-size="15" fill="#555">{escape(dates[0])} — {escape(dates[-1])}</text>',
           '<path d="M30 53H970" stroke="#b8b8b1"/>']
    for i,(value,label) in enumerate([(total,"Contributions shown"),(active,"Active days"),(best,"Longest daily streak"),(public_repos,"Public repositories")]):
        x=30+i*238
        svg.extend([f'<rect x="{x}" y="69" width="226" height="86" rx="7" fill="#deded8"/>',
                    f'<text x="{x+14}" y="109" font-size="32" font-weight="700">{value:,}</text>',
                    f'<text x="{x+14}" y="135" font-size="16" fill="#4a4a46">{label}</text>'])
    svg.append('<text x="30" y="183" font-size="16" font-weight="700">Contribution history</text>')
    for i,j,date,count in entries:
        x,y=coordinates[(i,j)]
        level=0 if count==0 else 1 if count==1 else 2 if count<=3 else 3 if count<=7 else 4
        svg.append(f'<rect x="{x-size/2:.1f}" y="{y-size/2:.1f}" width="{size}" height="{size}" rx="2.5" fill="{PALETTE[0]}"><title>{escape(date)}: {count} contributions</title></rect>')
        if level:
            t=max(0.001,min(0.998,order[(i,j)]))
            svg.append(f'<rect x="{x-size/2:.1f}" y="{y-size/2:.1f}" width="{size}" height="{size}" rx="2.5" fill="{PALETTE[level]}"><animate attributeName="opacity" values="1;0;0" keyTimes="0;{t:.5f};1" calcMode="discrete" dur="{DURATION}s" repeatCount="indefinite"/></rect>')
    if len(points)>1:
        # The circles follow the same timed motion path with short delays.
        # A dark outline separates the snake from dark contribution squares.
        for i in reversed(range(7)):
            r=5.2 if i==0 else max(3.4,4.8-i*.22)
            svg.append(f'<circle r="{r:.1f}" fill="#fafaf5" stroke="#252525" stroke-width="1.2" visibility="hidden"><set attributeName="visibility" to="visible" begin="{i*0.05:.2f}s"/><animateMotion path="{path}" dur="{DURATION}s" begin="{i*0.05:.2f}s" repeatCount="indefinite"/></circle>')
    svg.append('<text x="30" y="355" font-size="15" fill="#555">Daily contributions</text>')
    for i,label in enumerate(["0","1","2–3","4–7","8+"]):
        x=190+i*72
        svg.append(f'<rect x="{x}" y="342" width="16" height="16" rx="2" fill="{PALETTE[i]}"/><text x="{x+22}" y="355" font-size="14" fill="#454545">{label}</text>')
    svg.append('<text x="970" y="355" text-anchor="end" font-size="14" fill="#555">REFRESHED DAILY</text>')
    svg.append('<path d="M30 375H970" stroke="#b8b8b1"/>')
    svg.append('<text x="30" y="392" font-size="11" fill="#666">Source: GitHub contribution calendar. Public repository count includes forks.</text></g></svg>')
    return "\n".join(svg)+"\n"

if __name__ == "__main__":
    svg = render(github_data())
    pathlib.Path("assets/digital-footprint.svg").write_text(svg, encoding="utf-8")
