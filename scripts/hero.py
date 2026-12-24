"""Build the standalone animated banner from assets/banner.png. Python 3.10+."""
import base64
from pathlib import Path
from html import escape

assets = Path(__file__).resolve().parents[1] / 'assets'
roles = ['Software Developer', 'AI/ML Enthusiast', 'Deep Learning Explorer',
         'Problem Solver', 'Lifelong Learner']
image = base64.b64encode((assets / 'banner.png').read_bytes()).decode()
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="2172" height="724" viewBox="0 0 2172 724" role="img">
<title>Naman Garg — {escape(' · '.join(roles))}</title>
<defs>
 <clipPath id="outer"><rect width="2172" height="724" rx="40"/></clipPath>
 <radialGradient id="aura"><stop stop-color="#a287ff"/><stop offset="1" stop-color="#3b82f6" stop-opacity="0"/></radialGradient>
 <linearGradient id="light"><stop stop-color="#22d3ee"/><stop offset="1" stop-color="#a855f7"/></linearGradient>
</defs>
<g clip-path="url(#outer)">
<rect width="2172" height="724" fill="#080b14"/>
<image width="2172" height="724" xlink:href="data:image/png;base64,{image}"/>
<path d="M118 234l16-34h19l-16 34zm32 0 16-34h19l-16 34zm32 0 16-34h19l-16 34z" fill="url(#light)"/>
<path d="M121 467l25 22-25 22" stroke="#22d3ee" stroke-width="9" stroke-linejoin="round" fill="none"/>
'''
# Preserve a full first role in renderers without SMIL. Each step reveals one character.
duration = 4 * len(roles)
def steps(attr, frames):
    times = ';'.join(f'{t / duration:.6f}' for t, _ in frames)
    values = ';'.join(str(v) for _, v in frames)
    return f'<animate attributeName="{attr}" calcMode="discrete" dur="{duration}s" repeatCount="indefinite" keyTimes="{times}" values="{values}"/>'

cursor = []
for i, role in enumerate(roles):
    start = i * 4
    n = len(role)
    size = n * 37
    times = [(start + j * .058, j * 37) for j in range(n + 1)]
    times += [(start + 3.85 - j * .026, j * 37) for j in reversed(range(n))]
    cursor.extend((t, x + 181) for t, x in times)
    if start:
        times.insert(0, (0, 0))
    times.append((duration, 0))
    svg += f'''<clipPath id="r{i}"><rect x="175" y="437" width="{0 if i else size}" height="100">{steps('width',times)}</rect></clipPath>
<text x="175" y="510" textLength="{size}" lengthAdjust="spacingAndGlyphs" font-family="Menlo,Consolas,monospace" font-size="61" fill="#b9efff" clip-path="url(#r{i})">{escape(role)}</text>
'''
cursor.append((duration, 181))
svg += f'''<rect x="{181+37*len(roles[0])}" y="455" width="6" height="66" fill="#af82ff">{steps('x',cursor)}
<animate attributeName="opacity" values="1;1;0.15;1" dur="1s" repeatCount="indefinite"/></rect>
'''
for x,y,d in [(1312,236,4),(2074,91,3.1),(1981,537,4.8),(1348,541,3.6),(1873,88,5.2),(1160,516,4.2),(2121,418,3.9)]:
    svg += f'''<g transform="translate({x} {y})"><circle r="29" fill="url(#aura)"/><circle r="4.3" fill="#c8f6ff"/><animate attributeName="opacity" values=".1;1;.1" dur="{d}s" repeatCount="indefinite"/></g>'''
(assets / 'typing.svg').write_text(svg + '</g></svg>\n', encoding='utf-8')
