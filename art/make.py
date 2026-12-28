"""Draws every SVG in this folder. Run: pip install fonttools numpy pillow && python art/make.py

GitHub shows SVGs as images: no scripts, no web fonts. So text becomes outlines and motion is CSS or SMIL.
"""
import math
import xml.etree.ElementTree as ET
from functools import cache
from io import BytesIO
from pathlib import Path

import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).parent
W = 1200
ROYAL, PALE, YELLOW, ORANGE = '#2648D8', '#F3F6FF', '#FFD84D', '#FF6A2B'


@cache
def font(wdth, wght):
    f = instantiateVariableFont(TTFont(HERE / 'Anybody.ttf'), {'wdth': wdth, 'wght': wght})
    return f, f.getGlyphSet(), f.getBestCmap()


def width(s, size, wdth=100, wght=700):
    f, _, cmap = font(wdth, wght)
    return sum(f['hmtx'][cmap[ord(c)]][0] for c in s) * size / f['head'].unitsPerEm


def text(s, x, y, size, fill, wdth=100, wght=700, anchor=0.0, extra=''):
    """Outlined text. anchor: 0 left, 0.5 middle, 1 right."""
    f, glyphs, cmap = font(wdth, wght)
    k = size / f['head'].unitsPerEm
    x -= width(s, size, wdth, wght) * anchor
    pen = SVGPathPen(glyphs, ntos=lambda v: f'{v:.1f}'.rstrip('0').rstrip('.'))
    for c in s:
        g = cmap[ord(c)]
        glyphs[g].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += f['hmtx'][g][0] * k
    return f'<path fill="{fill}" d="{pen.getCommands()}" {extra}/>'


def save(name, h, bg, body, css='', w=W, r=28):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
           f'<style>{css}.still{{display:none}}@media(prefers-reduced-motion:reduce){{'
           f'*{{animation:none!important}}.moving{{display:none}}.still{{display:inline}}}}</style>'
           f'<clipPath id="card"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>'
           f'<g clip-path="url(#card)"><rect width="{w}" height="{h}" fill="{bg}"/>{body}</g></svg>')
    ET.fromstring(svg)  # fails here, not on GitHub, if the markup is broken
    (HERE / f'{name}.svg').write_text(svg)
    print(f'{name}.svg {len(svg) // 1024} KB')


def simplify(pts, tol=0.35):
    """Ramer-Douglas-Peucker: drops points that sit on a straight line."""
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    if len(pts) < 3:
        return pts
    d = [abs(y0 + (y1 - y0) * (x - x0) / (x1 - x0) - y) for x, y in pts]
    i = max(range(len(d)), key=d.__getitem__)
    return [pts[0], pts[-1]] if d[i] < tol else simplify(pts[:i + 1], tol)[:-1] + simplify(pts[i:], tol)


def line(pts):
    return 'M' + 'L'.join(f'{x:g} {y:.1f}' for x, y in simplify(pts))


# --- Name: telemetry lines that rise where the letters are ---------------------------------------
def hero():
    h, gap, lift = 690, 10, 19
    buf = BytesIO()
    font(150, 900)[0].save(buf)
    mask = Image.new('L', (W, h))
    for word, base in (('MARIUS', 287), ('BAICAN', 530)):
        big = Image.new('L', (3000, 600))
        ImageDraw.Draw(big).text((100, 50), word, 255, ImageFont.truetype(BytesIO(buf.getvalue()), 400))
        big = big.crop(big.getbbox()).resize((1080, 200), Image.LANCZOS)
        mask.paste(big, (60, base - 200))
    solid = np.asarray(mask) / 255
    soft = np.asarray(mask.filter(ImageFilter.GaussianBlur(3))) / 255
    out = ''
    for n, y in enumerate(range(50, 560, gap)):
        xs = range(0, W + 1, 3)
        def height(x):
            c = min(x, W - 1)
            ripple = 2.5 * math.sin(x / 47 + n * .55) + 1.8 * math.sin(x / 19 - n * .8)
            return -(lift * soft[y][c] + ripple * (1 - soft[y][c]))
        pts = [(x, height(x)) for x in xs]
        runs, run = [], []
        for p in pts:
            if solid[y][min(p[0], W - 1)] > .5:
                run.append(p)
            elif run:
                runs.append(run)
                run = []
        bright = ''.join(line(r) for r in runs if len(r) > 1)
        d = line(pts)
        pulse = ''
        if n % 6 == 2:
            pulse = (f'<path class="p" d="{d}" pathLength="100" stroke="{YELLOW}" stroke-width="6" '
                     f'style="animation-duration:{4 + n * 7 % 5}s;animation-delay:{2 + n * 5 % 7 * .6:.1f}s"/>')
        out += (f'<g transform="translate(0 {y})"><g class="r" style="animation-delay:{n * .035:.2f}s">'
                f'<g class="s" style="animation-delay:{2.6 - n * .16:.2f}s">'
                f'<path fill="{ROYAL}" stroke="none" d="{d}V{gap * 2}H0Z"/>'
                f'<path stroke="#5B78F0" stroke-width="1.6" d="{d}"/>'
                f'<path stroke="{PALE}" stroke-width="5" d="{bright}"/>{pulse}</g></g></g>')
    css = ('.r{animation:r 1.4s cubic-bezier(.2,.9,.25,1) both}@keyframes r{from{transform:scaleY(0)}}'
           '.s{animation:s 3.6s ease-in-out infinite alternate}@keyframes s{from{transform:scaleY(1.12)}to{transform:scaleY(.45)}}'
           '.p{stroke-dasharray:5 200;stroke-dashoffset:6;animation:p linear infinite both}@keyframes p{to{stroke-dashoffset:-101}}')
    body = f'<g fill="none" stroke-linecap="round" stroke-linejoin="round">{out}</g><rect y="565" width="{W}" height="125" fill="{ROYAL}"/>'
    body += text('Full-stack dev', 60, 622, 42, PALE, 125, 800) + text('Robotics', 780, 622, 42, PALE, 125, 800, .5)
    body += text('CAD', 1140, 622, 42, PALE, 125, 800, 1)
    body += text('Open to internships, Bucharest or remote', 60, 664, 27, YELLOW, 100, 700)
    save('name', h, ROYAL, body, css)


# --- Pallow: friends settling on the sofa ---------------------------------------------------------
def pallow():
    h, ink, blue, dark = 440, '#1E1F4F', '#5560C4', '#3E479F'
    shape = 'M-62-58Q0-44 62-58Q50 0 62 58Q0 44-62 58Q-50 0-62-58Z'
    def cushion(name, x, y, color, stripe, rot):
        stripes = ''.join(f'<path d="M{i}-60V60" stroke="{stripe}" stroke-width="13"/>' for i in range(-45, 60, 30))
        return (f'<g transform="translate({x} {y}) rotate({rot})"><path d="{shape}" fill="{color}"/><g clip-path="url(#cushion)">{stripes}</g>'
                f'<path d="{shape}" fill="none" stroke="{ink}" stroke-width="7" stroke-linejoin="round"/>'
                f'<rect x="-46" y="-21" width="92" height="42" rx="12" fill="#fff"/>{text(name, 0, 10, 28, ink, 100, 800, .5)}</g>')
    def note(s, x, y, cls):
        w = width(s, 25, 100, 700) + 40
        return (f'<g class="{cls}" style="transform-origin:{x}px {y + 40}px"><path d="M{x - 12} {y + 20}h24l-12 18z" fill="{ink}"/>'
                f'<rect x="{x - w / 2}" y="{y - 26}" width="{w}" height="50" rx="14" fill="{ink}"/>{text(s, x, y + 8, 25, "#fff", 100, 700, .5)}</g>')
    body = (f'<clipPath id="cushion"><path d="{shape}"/></clipPath><rect y="372" width="{W}" height="70" fill="#F59BAD"/><rect y="366" width="{W}" height="7" fill="#FFF0C2"/>'
            f'<path d="M630 385l-12 34M1085 385l12 34" stroke="#8A5524" stroke-width="16" stroke-linecap="round"/>'
            f'<path d="M600 330V170Q600 118 660 112Q760 70 857 100Q955 70 1055 112Q1115 118 1115 170V330Z" fill="{blue}"/>'
            f'<path d="M857 100V290" stroke="{dark}" stroke-width="7"/>'
            f'<rect x="610" y="284" width="495" height="66" rx="16" fill="#6E78DA"/><path d="M857 286V348" stroke="{dark}" stroke-width="7"/>'
            f'<rect x="590" y="338" width="535" height="52" rx="14" fill="{dark}"/>'
            f'<path d="M640 368H1075" stroke="#FFD65C" stroke-width="4" stroke-dasharray="14 10"/>')
    body += cushion('Ana', 712, 232, '#F59BAD', '#FBD0D8', -5) + cushion('Mihai', 838, 236, '#8CC4F5', '#CFE6FC', 3)
    body += f'<g class="toss">{cushion("Tom", 976, 232, "#FF8A4C", "#FFC3A0", 6)}</g>'
    for x in (572, 1080):
        body += (f'<rect x="{x}" y="196" width="66" height="196" rx="30" fill="{blue}" stroke="{dark}" stroke-width="6"/>'
                 f'<circle cx="{x + 33}" cy="230" r="17" fill="none" stroke="{dark}" stroke-width="6"/>')
    body += note('Exam on Tuesday', 700, 126, 'n1') + note('Moved to Lisbon', 990, 126, 'n2')
    body += text('Pallow', 60, 150, 92, ink, 125, 900)
    for i, s in enumerate(('Remember the', 'little things about', 'your friends')):
        body += text(s, 60, 222 + i * 44, 36, ink, 100, 700)
    css = ('.toss{transform-origin:976px 290px;animation:t 7s infinite both}'
           '@keyframes t{0%{transform:translate(260px,-330px) rotate(150deg);animation-timing-function:cubic-bezier(.4,0,.9,.6)}'
           '9%{transform:none}11%{transform:scale(1.12,.84)}14%{transform:scale(.96,1.05)}17%,92%{transform:none;animation-timing-function:ease-in}'
           '100%{transform:translate(0,-420px)}}'
           '.n1{animation:n 7s infinite both}.n2{animation:m 7s infinite both}'
           '@keyframes n{0%,26%{transform:scale(0)}30%{transform:scale(1.08)}33%,84%{transform:none}88%,100%{transform:scale(0)}}'
           '@keyframes m{0%,16%{transform:scale(0)}20%{transform:scale(1.08)}23%,84%{transform:none}88%,100%{transform:scale(0)}}')
    save('pallow', h, '#FFD65C', body, css)


# --- BrickDocs: gears that really mesh --------------------------------------------------------------
def brickdocs():
    h, ink, m = 440, '#0E2350', 9.4  # m: gear module, so radius = m * teeth / 2
    def gear(cx, cy, n, phase, color, direction, holes):
        r, pts = m * n / 2, []
        for i in range(n):
            for off, rad in ((-.29, r - m * 1.15), (-.15, r + m * .9), (.15, r + m * .9), (.29, r - m * 1.15)):
                a = phase + (i + off) * 2 * math.pi / n
                pts.append(f'{rad * math.cos(a):.1f} {rad * math.sin(a):.1f}')
        inner = ''.join(f'<circle cx="{r * .56 * math.cos(a):.1f}" cy="{r * .56 * math.sin(a):.1f}" r="{r * .17:.1f}" fill="#8AB8FF"/>'
                        for a in (2 * math.pi * k / holes for k in range(holes)))
        hexa = ' '.join(f'{12 * math.cos(k * math.pi / 3):.1f},{12 * math.sin(k * math.pi / 3):.1f}' for k in range(6))
        return (f'<g transform="translate({cx:.1f} {cy:.1f})"><g stroke="{ink}" stroke-width="5" stroke-linejoin="round" '
                f'style="animation:{direction} {n * .75}s linear infinite"><path d="M{"L".join(pts)}Z" fill="{color}"/>{inner}'
                f'<circle r="{max(20, r * .24):.1f}" fill="{color}"/><polygon points="{hexa}" fill="#8AB8FF"/></g></g>')
    def mesh(phase_a, na, nb, angle):
        a = (angle - phase_a) * na / (2 * math.pi)
        return angle + math.pi - (.5 - a) * 2 * math.pi / nb
    body = ''.join(f'<path d="M{x} 0V{h}" stroke="#7AAAF5" stroke-width="2"/>' for x in range(20, W, 40))
    body += ''.join(f'<path d="M0 {y}H{W}" stroke="#7AAAF5" stroke-width="2"/>' for y in range(20, h, 40))
    ax, ay, na, nb, nc = 712, 262, 28, 14, 22
    t1, t2 = math.radians(-32), math.radians(28)
    r1, r2 = m * (na + nb) / 2, m * (nb + nc) / 2
    bx, by = ax + r1 * math.cos(t1), ay + r1 * math.sin(t1)
    cx, cy = bx + r2 * math.cos(t2), by + r2 * math.sin(t2)
    pb = mesh(0, na, nb, t1)
    pc = mesh(pb, nb, nc, t2)
    body += gear(cx, cy, nc, pc, '#FF5D73', 'cw', 5) + gear(ax, ay, na, 0, '#F4F7FF', 'cw', 6) + gear(bx, by, nb, pb, '#FFD84D', 'ccw', 3)
    body += text('BrickDocs', 60, 150, 62, ink, 125, 900)
    for i, s in enumerate(('Learn to build', 'a robot, one part', 'at a time')):
        body += text(s, 60, 222 + i * 44, 36, ink, 100, 700)
    save('brickdocs', h, '#8AB8FF', body, '@keyframes cw{to{transform:rotate(360deg)}}@keyframes ccw{to{transform:rotate(-360deg)}}')


# --- brick-web: the CMS, stock and auth apps write to one database, the public sites read from it --------
def brickweb():
    h, ink, pale = 440, '#3A0716', '#FFE3E8'
    def window(name, x, y, cls=''):
        return (f'<g class="{cls}" style="transform-origin:{x + 85}px {y + 46}px"><rect x="{x}" y="{y}" width="170" height="92" rx="12" fill="{pale}"/>'
                f'<path d="M{x} {y + 26}v-14a12 12 0 0 1 12-12h146a12 12 0 0 1 12 12v14z" fill="{ink}"/>'
                + ''.join(f'<circle cx="{x + 16 + i * 15}" cy="{y + 13}" r="4" fill="#FF8DA3"/>' for i in range(3))
                + text(name, x + 85, y + 69, 28, ink, 100, 800, .5) + '</g>')
    ins = [(y, f'M700 {y}C770 {y} 750 220 822 220') for y in (90, 220, 350)]
    outs = [(y, f'M918 220C980 220 960 {y} 990 {y}') for y in (150, 290)]
    body = ''.join(f'<path d="{d}" fill="none" stroke="#F0708C" stroke-width="5"/>' for _, d in ins + outs)
    for i, (_, d) in enumerate(ins + outs):
        body += f'<path class="{"i" if i < 3 else "o"}" d="{d}" pathLength="100" fill="none" stroke="#FFD84D" stroke-width="11" stroke-linecap="round"/>'
    for name, (y, _) in zip(('Auth', 'CMS', 'Stock'), ins):
        body += window(name, 530, y - 46)
    for name, (y, _) in zip(('Website', 'Links'), outs):
        body += window(name, 990, y - 46, 'w')
    body += (f'<g class="db" style="transform-origin:870px 220px"><path d="M818 168v104c0 34 104 34 104 0V168z" fill="#FFD84D"/>'
             f'<ellipse cx="870" cy="168" rx="52" ry="22" fill="#FFF0B0"/>'
             f'<path d="M818 203c0 30 104 30 104 0M818 238c0 30 104 30 104 0" fill="none" stroke="{ink}" stroke-width="5"/></g>')
    body += text('brick-web', 60, 150, 56, '#fff', 125, 900)
    for i, s in enumerate(('A robotics team', 'runs on this')):
        body += text(s, 60, 222 + i * 44, 36, pale, 100, 700)
    css = ('.i,.o{stroke-dasharray:12 200;stroke-dashoffset:14}.i{animation:i 3.6s infinite both}.o{animation:o 3.6s infinite both}'
           '@keyframes i{0%{stroke-dashoffset:14;animation-timing-function:ease-in}36%,100%{stroke-dashoffset:-102}}'
           '@keyframes o{0%,46%{stroke-dashoffset:14;animation-timing-function:ease-out}76%,100%{stroke-dashoffset:-102}}'
           '.db{animation:d 3.6s infinite both}@keyframes d{0%,33%,54%,100%{transform:none}41%{transform:scale(1.12)}}'
           '.w{animation:w 3.6s infinite both}@keyframes w{0%,68%,92%,100%{transform:none}76%{transform:scale(1.09)}}')
    save('brick-web', h, '#C21F45', body, css)


# --- Quickstart: a robot runs its commands, and the lanes below the title show the same schedule ----------
def quickstart():
    h, ink, cream = 440, '#2B0F04', '#FFF1E6'
    t, dur = '0;.35;.45;.8;1', '9s'
    path = 'M660 330C760 390 1040 400 1090 300C1130 200 1040 190 960 230C860 280 800 220 760 160C700 70 560 270 660 330Z'
    body = f'<rect x="590" y="22" width="560" height="396" rx="14" fill="#E2470F"/>'
    body += ''.join(f'<path d="M{590 + i * 93.3:.1f} 22V418" stroke="{ORANGE}" stroke-width="4"/>' for i in range(1, 6))
    body += ''.join(f'<path d="M590 {22 + i * 99}H1150" stroke="{ORANGE}" stroke-width="4"/>' for i in range(1, 4))
    body += f'<path d="{path}" fill="none" stroke="{cream}" stroke-width="5" stroke-dasharray="4 14" stroke-linecap="round"/>'
    body += f'<path d="M590 22h110l-110 110z" fill="{cream}"/>'
    def robot(inner):
        wheels = ''.join(f'<rect x="{x}" y="{y}" width="26" height="14" rx="4" fill="{ink}"/>' for x in (-36, 10) for y in (-41, 27))
        return (f'<g>{wheels}<rect x="-38" y="-30" width="76" height="60" rx="10" fill="{cream}"/>'
                f'<path d="M38-20h12v40H38z" fill="{ink}"/><circle r="18" fill="none" stroke="{ink}" stroke-width="4"/>{inner}</g>')
    ball = '<circle r="13" fill="#7C3AED"/>'
    # B, where the robot stops to collect, is the point 43% along the path
    motion = (f'<animateMotion dur="{dur}" repeatCount="indefinite" rotate="auto" path="{path}" calcMode="spline" '
              f'keyTimes="{t}" keyPoints="0;.43;.43;1;1" keySplines=".45 0 .3 1;0 0 1 1;.45 0 .3 1;0 0 1 1"/>')
    held = (f'<g opacity="0">{ball}<animate attributeName="opacity" dur="{dur}" repeatCount="indefinite" '
            f'calcMode="discrete" keyTimes="0;.41;.84" values="0;1;0"/></g>')
    body += (f'<g class="moving"><g>{ball}<animateMotion dur="{dur}" repeatCount="indefinite" path="{path}" calcMode="linear" keyTimes="0;1" keyPoints=".475;.475"/>'
             f'<animate attributeName="opacity" dur="{dur}" repeatCount="indefinite" calcMode="discrete" keyTimes="0;.41" values="1;0"/></g>{robot(motion + held)}'
             f'<g opacity="0">{ball}<animateMotion dur="{dur}" repeatCount="indefinite" path="M660 330Q600 190 620 54" calcMode="linear" keyTimes="0;.84;.93;1" keyPoints="0;0;1;1"/>'
             f'<animate attributeName="opacity" dur="{dur}" repeatCount="indefinite" calcMode="discrete" keyTimes="0;.84;.93" values="0;1;0"/></g></g>'
             f'<g class="still" transform="translate(660 330) rotate(31)">{robot(ball)}</g>')
    body += text('Quickstart', 60, 130, 60, ink, 125, 900)
    for i, s in enumerate(('The framework our', 'robots start from')):
        body += text(s, 60, 186 + i * 40, 33, ink, 100, 700)
    lanes = (('Drive', ((0, .35), (.45, .8))), ('Intake', ((.3, .45),)), ('Shoot', ((.7, .95),)))
    x0, span = 185, 340
    for i, (name, bars) in enumerate(lanes):
        y = 268 + i * 46
        body += text(name, 60, y + 25, 26, ink, 100, 800)
        body += f'<rect x="{x0}" y="{y}" width="{span}" height="34" rx="8" fill="#E2470F"/>'
        body += ''.join(f'<rect x="{x0 + a * span:.0f}" y="{y}" width="{(b - a) * span:.0f}" height="34" rx="8" fill="{cream}"/>' for a, b in bars)
    body += (f'<path class="moving" d="M{x0} 258V404" stroke="{ink}" stroke-width="6" stroke-linecap="round">'
             f'<animateTransform attributeName="transform" type="translate" dur="{dur}" repeatCount="indefinite" from="0 0" to="{span} 0"/></path>')
    save('quickstart', h, ORANGE, body)


# --- AI agent: the think, act, read loop, calling its four real tools --------------------------------------
def agent():
    h, ink, bg = 440, '#3A0A2C', '#FF9FD0'
    track = 'M860 70H1010A150 150 0 0 1 1010 370H710A150 150 0 0 1 710 70H860'
    body = f'<path d="{track}" fill="none" stroke="{ink}" stroke-width="40"/><path d="{track}" fill="none" stroke="{bg}" stroke-width="3" stroke-dasharray="14 14"/>'
    body += f'<path class="run" d="{track}" pathLength="100" fill="none" stroke="#FFE14D" stroke-width="16" stroke-linecap="round"/>'
    for i, (name, x, y) in enumerate((('Think', 860, 70), ('Act', 1060, 361), ('Read', 660, 361))):
        w = width(name, 32, 110, 800) + 48
        body += (f'<g class="st" style="transform-origin:{x}px {y}px;animation-delay:{(0, 1.135, 1.865)[i]}s"><rect x="{x - w / 2:.0f}" y="{y - 32}" width="{w:.0f}" height="64" rx="16" fill="#fff" stroke="{ink}" stroke-width="6"/>'
                 f'{text(name, x, y + 11, 32, ink, 110, 800, .5)}</g>')
    for i, tool in enumerate(('get_files_info', 'get_file_content', 'write_file', 'run_python_file')):
        body += text(tool, 860, 232, 37, ink, 90, 800, .5, f'class="tool{" first" if i == 0 else ""}" style="animation-delay:{i * 3}s"')
    body += text('AI agent', 60, 150, 72, ink, 125, 900)
    for i, s in enumerate(('Give it a task.', 'It reads, writes', 'and runs the code.')):
        body += text(s, 60, 222 + i * 44, 36, ink, 100, 700)
    css = ('.run{stroke-dasharray:9 91;animation:run 3s linear infinite}@keyframes run{from{stroke-dashoffset:9}to{stroke-dashoffset:-91}}'
           '.st{animation:st 3s infinite both}@keyframes st{0%,14%,100%{transform:none}5%{transform:scale(1.13)}}'
           '.tool{opacity:0;animation:tool 12s infinite both}.first{opacity:1}@keyframes tool{0%{opacity:0;transform:translateY(14px)}3%,22%{opacity:1;transform:none}25%,100%{opacity:0;transform:translateY(-14px)}}')
    save('ai-agent', h, bg, body, css)


# --- Top 10: exactly 8,000 dots, ten of them lit -------------------------------------------------------------
def top10():
    h, s = 400, 5.4
    x0, y0 = 60, 140
    body = (f'<defs><pattern id="d" x="{x0}" y="{y0}" width="{s}" height="{s}" patternUnits="userSpaceOnUse"><circle cx="{s / 2}" cy="{s / 2}" r="1.7" fill="{PALE}"/></pattern>'
            f'<linearGradient id="g"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<mask id="m"><rect class="sw" x="-500" y="{y0}" width="500" height="{s * 40}" fill="url(#g)"/></mask></defs>'
            f'<rect x="{x0}" y="{y0}" width="{s * 200}" height="{s * 40}" fill="url(#d)" opacity=".38"/>'
            f'<rect x="{x0}" y="{y0}" width="{s * 200}" height="{s * 40}" fill="url(#d)" mask="url(#m)"/>')
    for i in range(10):
        x, y = x0 + s * (i + .5), y0 + s / 2
        body += f'<circle class="t" cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{YELLOW}" style="transform-origin:{x:.1f}px {y:.1f}px;animation-delay:{i * .09:.2f}s"/>'
    body += text('Top 10', x0, 108, 74, YELLOW, 125, 900) + text('of 8,000+ teams worldwide', 1140, 106, 36, PALE, 100, 700, 1)
    css = ('.sw{animation:sw 5s ease-in-out infinite}@keyframes sw{to{transform:translateX(1750px)}}'
           '.t{animation:t 2.4s ease-in-out infinite}@keyframes t{0%,60%,100%{transform:none}25%{transform:translateY(-7px) scale(1.25)}}')
    save('top10', h, ROYAL, body, css)


# --- Stack: three rows drifting past each other -------------------------------------------------------------
def stack():
    ink, bg = '#160B3A', '#8A6BFF'
    rows = (('C', 'C++', 'Java', 'Kotlin', 'Python', 'Go', 'JavaScript', 'TypeScript', 'SQL'),
            ('React', 'Next.js', 'Tailwind CSS', 'Node.js', 'Flask', 'MongoDB', 'HTML', 'CSS'),
            ('Cloudflare', 'Vercel', 'Git', 'Linux', 'VS Code', 'Android Studio'))
    body, css = '', ''
    for i, row in enumerate(rows):
        x, strip = 0, ''
        for j, name in enumerate(row):
            strip += text(name, x, 0, 68, '#fff' if (i + j) % 3 == 0 else ink, 115, 900)
            x += width(name, 68, 115, 900) + 62
        a, b = (0, -x) if i != 1 else (-x, 0)
        body += f'<g transform="translate(40 {108 + i * 100})"><g class="k{i}"><g id="k{i}">{strip}</g><use href="#k{i}" x="{x:.1f}"/><use href="#k{i}" x="{-x:.1f}"/></g></g>'
        css += f'.k{i}{{animation:k{i} {x / 55:.0f}s linear infinite}}@keyframes k{i}{{from{{transform:translateX({a:.1f}px)}}to{{transform:translateX({b:.1f}px)}}}}'
    save('stack', 370, bg, body, css)


def button(name, label, bg, ink):
    body = text(label, 44, 98, 56, ink, 125, 900)
    body += f'<path class="a" d="M480 100L528 52M490 52h38v38" fill="none" stroke="{ink}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>'
    save(name, 150, bg, body, '.a{animation:a 2.8s ease-in-out infinite}@keyframes a{0%,60%,100%{transform:none}30%{transform:translate(9px,-9px)}}', 590)


if __name__ == '__main__':
    for draw in (hero, pallow, brickdocs, brickweb, quickstart, agent, top10, stack):
        draw()
    button('linkedin', 'LinkedIn', '#1F57E0', '#fff')
    button('email', 'Email', ORANGE, '#2B0F04')
