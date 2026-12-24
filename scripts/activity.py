"""Refresh GitHub data and render standalone, script-free SVG images. Python 3.10+."""
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree
import json
import os
import re
import time

OWNER = 'NamanGarg2075'
TARGET = Path(__file__).resolve().parents[1] / 'assets' / 'activity'
TOKEN = os.getenv('GITHUB_TOKEN')
API = 'https://api.github.com'
CYAN, BLUE, VIOLET, DIM, WHITE = '#53def6', '#699fff', '#bd91fc', '#a3b4cd', '#f1f5ff'


def request(path, query=None):
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'naman-profile'}
    if TOKEN:
        headers['Authorization'] = 'Bearer ' + TOKEN
    body = None
    if query:
        body = json.dumps({'query': query, 'variables': {'login': OWNER}}).encode()
        headers['Content-Type'] = 'application/json'
    for attempt in range(3):
        try:
            req = Request(API + path, data=body, headers=headers)
            with urlopen(req, timeout=30) as response:
                data = json.load(response)
            if isinstance(data, dict) and data.get('errors'):
                raise ValueError(str(data['errors']))
            return data
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(3 + 6 * attempt)


def calendar():
    if TOKEN:
        result = request('/graphql', '''
          query($login: String!) {
            user(login: $login) {
              contributionsCollection {
                contributionCalendar { weeks { contributionDays { date contributionCount } } }
              }
            }
          }''')
        weeks = result['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
        return {date.fromisoformat(d['date']): d['contributionCount']
                for w in weeks for d in w['contributionDays']}
    # Anonymous local builds can use GitHub's public calendar instead of a token.
    url = f'https://github.com/users/{OWNER}/contributions'
    with urlopen(Request(url, headers={'Accept-Language': 'en'}), timeout=30) as response:
        html = response.read().decode()
    cells = re.findall(r'data-date="([0-9-]+)"[^>]*? id="([^"]+)"', html)
    tips = dict(re.findall(r'for="(contribution-day-component-[^"]+)"[^>]*>(No|[\d,]+) contributions? on', html))
    return {date.fromisoformat(d): int(tips[key].replace(',', '').replace('No', '0'))
            for d, key in cells}


def collect():
    profile = request('/users/' + OWNER)
    repos = []
    page = 1
    while True:
        batch = request(f'/users/{OWNER}/repos?type=owner&per_page=100&page={page}')
        repos.extend(r for r in batch if not r['private'])
        if len(batch) < 100:
            break
        page += 1
    if len(repos) != profile['public_repos']:
        raise ValueError('Incomplete public repository list. Retry the build.')
    original = [r for r in repos if not r['fork']]
    languages = Counter()
    for repo in original:
        languages.update(request('/repos/' + repo['full_name'] + '/languages'))
    # .ipynb bytes also include notebook metadata, outputs and embedded graphics.
    languages.pop('Jupyter Notebook', None)
    if not languages.total():
        raise ValueError('Missing language data')
    days = calendar()
    end = max(days)
    dates = [end - timedelta(days=i) for i in reversed(range(365))]
    values = [days[d] for d in dates]  # Reject incomplete data rather than filling gaps.
    if any(type(v) is not int or v < 0 for v in values):
        raise ValueError('Invalid day in GitHub calendar')
    return dates, values, len(repos), sum(r['stargazers_count'] for r in original), profile['followers'], languages


def text(x, y, value, size=14, fill=WHITE, bold=500, anchor='start', mono=False):
    face = 'Menlo,Consolas,monospace' if mono else 'Arial,Helvetica,sans-serif'
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-family="{face}" font-size="{size}" '
            f'font-weight="{bold}" text-anchor="{anchor}">{escape(str(value))}</text>')


def panel(w, h, title, inner):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<title>{escape(title)}</title>
<defs>
 <linearGradient id="bg" x2="1" y2="1"><stop stop-color="#111827"/><stop offset="1" stop-color="#080b14"/></linearGradient>
 <linearGradient id="neon"><stop stop-color="#22d3ee"/><stop offset=".5" stop-color="#3b82f6"/><stop offset="1" stop-color="#a855f7"/></linearGradient>
 <linearGradient id="fog" x2="0" y2="1"><stop stop-color="#3b82f6" stop-opacity=".38"/><stop offset="1" stop-color="#a855f7" stop-opacity="0"/></linearGradient>
</defs>
<rect x=".75" y=".75" width="{w-1.5}" height="{h-1.5}" rx="17" stroke="#273552" stroke-width="1.5" fill="url(#bg)"/>
{inner}
</svg>
'''


def streaks(values):
    current = best = 0
    for n in values:
        current = current + 1 if n else 0
        best = max(current, best)
    return current, best


def overview(values, repos, stars, followers):
    current, best = streaks(values)
    s = text(21, 30, 'GITHUB  /  365 DAYS', 13, CYAN, 600, mono=True)
    s += '<path d="M20 115H380" stroke="#2a3651"/>'
    for i, (label, count) in enumerate([('Public repos', repos), ('Stars earned', stars),
                                         ('Followers', followers), ('Contributions', sum(values)),
                                         ('Streak · days', current), ('Best · days', best)]):
        x, y = 21 + 124 * (i % 3), 74 + 79 * (i // 3)
        s += text(x, y, f'{count:,}', 29, WHITE if i < 3 else [CYAN, BLUE, VIOLET][i-3], 700)
        s += text(x, y + 22, label, 14, DIM)
    return panel(400, 200, f'{sum(values)} contributions in 365 days. Streak in days · current {current}, best {best}.', s)


def usage(languages):
    s = text(21, 30, 'LANGUAGES  /  BYTES', 13, VIOLET, 600, mono=True)
    rows = languages.most_common(5)
    rest = languages.total() - sum(n for _, n in rows)
    if rest:
        rows.append(('Other', rest))
    s += '<clipPath id="bar"><rect x="21" y="51" width="358" height="10" rx="5"/></clipPath>'
    x = 21
    for i, (name, n) in enumerate(rows):
        color = [CYAN, BLUE, '#9486ff', VIOLET, '#ec9ada', '#7486a9'][i]
        share = n / languages.total()
        width = 358 * share
        s += f'<rect clip-path="url(#bar)" x="{x:.3f}" y="51" width="{width:.3f}" height="10" fill="{color}"/>'
        x += width
        cx, y = 25 + (i % 2) * 189, 94 + (i // 2) * 29
        s += f'<circle cx="{cx}" cy="{y-5}" r="4.5" fill="{color}"/>'
        s += text(cx + 12, y, name[:14], 14, WHITE, 600)
        s += text(cx + 164, y, f'{share:.1%}', 13, DIM, 500, 'end', True)
    s += text(21, 181, 'Public source · excludes forks and notebooks', 13, DIM)
    return panel(400, 200, 'Most-used languages by source bytes', s)


def graph(dates, values):
    weeks = [sum(values[i:i+7]) for i in range(len(values)-182, len(values), 7)]
    peak = max(4, (max(weeks) + 3) // 4 * 4)
    s = text(25, 33, 'CONTRIBUTIONS  /  26 WEEKS', 15, CYAN, 600, mono=True)
    s += text(787, 33, dates[-1].strftime('Through %d %b %Y'), 15, DIM, anchor='end')
    for i in range(5):
        y = 62 + 29 * i
        s += f'<path d="M55 {y}H784" stroke="#2a3550" stroke-dasharray="3 5"/>'
        s += text(42, y + 5, peak * (4-i) // 4, 13, DIM, anchor='end')
    points = [(64 + i * 28.4, 178 - n / peak * 116) for i, n in enumerate(weeks)]
    path = 'M' + ' L'.join(f'{x:.1f} {y:.1f}' for x,y in points)
    s += f'<path d="{path}V180H64Z" fill="url(#fog)"/><path d="{path}" fill="none" stroke="url(#neon)" stroke-width="3" stroke-linejoin="round"/>'
    for i, (x,y) in enumerate(points):
        s += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.3" fill="{CYAN if i<13 else VIOLET}"><title>{weeks[i]} contributions</title></circle>'
        if i % 5 == 0:
            s += text(round(x), 204, dates[-176 + i*7].strftime('%d %b'), 13, DIM, anchor='middle')
    s += f'''<circle r="5" fill="#ecfbff" opacity="0"><animateMotion path="{path}" dur="12s" repeatCount="indefinite"/><animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.05;.95;1" dur="12s" repeatCount="indefinite"/></circle>'''
    return panel(812, 224, 'Weekly contributions by week ending date', s)


def snake(dates, values):
    # Move left to right, visiting all active squares in each week before advancing.
    offset = (dates[0].weekday() + 1) % 7
    cells = {divmod(i + offset, 7): n for i,n in enumerate(values)}
    cols = max(c for c,r in cells) + 1
    sx = (812 - 14 * (cols-1)) / 2
    def pos(c,r):
        return f'{sx+c*14:g} {56+r*14}'
    route = [(-8,3)]
    for c in range(cols):
        rows = [r for r in range(7) if cells.get((c,r))]
        row = route[-1][1]
        route.append((c,row))
        if rows:
            if abs(row - rows[-1]) < abs(row - rows[0]):
                rows.reverse()
            for goal in (rows[0], rows[-1]):
                while row != goal:
                    row += 1 if goal > row else -1
                    route.append((c,row))
    # Build a unit-speed path, including entrance and exit beyond the card.
    route = [(i,3) for i in range(-8,0)] + route[1:]
    route += [(i,route[-1][1]) for i in range(cols,cols+10)]
    hits = {p:i for i,p in enumerate(route)}
    path = 'M' + ' L'.join(pos(*p) for p in route)
    steps = len(route) - 1
    duration = steps * .135 + 3
    s = text(25, 30, 'CONTRIBUTION SNAKE', 14, VIOLET, 600, mono=True)
    s += text(787, 30, '365 days', 14, DIM, anchor='end')
    for (c,r), n in cells.items():
        x,y = sx+c*14-5.5, 50.5+r*14
        shade = ['#6740b8','#9253ec','#5398ff','#22d3ee'][sum(n>=t for t in (2,5,10))]
        rect = f'<rect x="{x:g}" y="{y:g}" width="11" height="11" rx="2.6"'
        s += rect + ' fill="#1e2a41"/>'
        if n:
            when = (1 + hits[c,r] * .135) / duration
            s += rect + f''' fill="{shade}"><animate attributeName="opacity" values="1;1;0;0;1" keyTimes="0;{when:.6f};{when+.002:.6f};.96;1" dur="{duration:.3f}s" repeatCount="indefinite"/></rect>'''
    for i, color in reversed(list(enumerate(['#99faff','#22d3ee','#2eb5ff','#3b82f6','#8663fb','#a855f7']))):
        start = (1 + .135*i) / duration
        end = start + steps*.135 / duration
        s += f'''<g><animateMotion path="{path}" calcMode="linear" keyPoints="0;0;1;1" keyTimes="0;{start:.6f};{end:.6f};1" dur="{duration:.3f}s" repeatCount="indefinite"/>
        <rect width="13" height="13" x="-6.5" y="-6.5" rx="4" fill="{color}"/>'''
        if i == 0:
            s += '<circle cx="2" cy="-2.7" r="1.4" fill="#080b14"/><circle cx="2" cy="2.7" r="1.4" fill="#080b14"/>'
        s += '</g>'
    return panel(812, 166, 'Snake collecting the last 365 days of contributions', s)


def render():
    dates, values, repos, stars, followers, languages = collect()
    files = {'overview': overview(values, repos, stars, followers), 'languages': usage(languages),
             'graph': graph(dates, values), 'snake': snake(dates, values)}
    for svg in files.values():
        ElementTree.fromstring(svg)
    TARGET.mkdir(parents=True, exist_ok=True)
    for name, svg in files.items():
        (TARGET / (name + '.svg')).write_text(svg, encoding='utf-8')
    print(f'Built through {dates[-1]} · {sum(values)} contributions · {repos} repos · {stars} stars')


if __name__ == '__main__':
    render()
