"""Draws every SVG in this folder. Run: pip install fonttools numpy pillow && python art/make.py

GitHub shows SVGs as images: no scripts, no web fonts. So text becomes outlines and motion is CSS or SMIL.
"""
import base64
import json
import math
import re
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
def font(wdth, wght, face='Anybody'):
    f = instantiateVariableFont(TTFont(HERE / f'{face}.ttf'), {'wdth': wdth, 'wght': wght})
    return f, f.getGlyphSet(), f.getBestCmap()


def width(s, size, wdth=100, wght=700, face='Anybody'):
    f, _, cmap = font(wdth, wght, face)
    return sum(f['hmtx'][cmap[ord(c)]][0] for c in s) * size / f['head'].unitsPerEm


def text(s, x, y, size, fill, wdth=100, wght=700, anchor=0.0, extra='', face='Anybody'):
    """Outlined text. anchor: 0 left, 0.5 middle, 1 right."""
    f, glyphs, cmap = font(wdth, wght, face)
    k = size / f['head'].unitsPerEm
    x -= width(s, size, wdth, wght, face) * anchor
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


# --- BrickBot's own look, shared by the next two: black, its exact yellow, burgundy, Anek Latin -------------
BOT, BONE, BURGUNDY = '#FFEC17', '#F4F1E8', '#6E0F2A'
EDGE = f'<rect x="1.5" y="1.5" width="{W - 3}" height="477" rx="26.5" fill="none" stroke="#38362F" stroke-width="3"/>'


def anek(s, x, y, size, fill, wdth=125, wght=800, anchor=0.0, extra=''):
    return text(s, x, y, size, fill, wdth, wght, anchor, extra, 'AnekLatin')


# --- BrickDocs: its home page, where the robot builds itself from a CAD feature list ----------------------
def brickdocs():
    h, dur = 480, 13.5
    film = json.loads((HERE / 'robot-film.json').read_text())
    data = base64.b64encode((HERE / 'robot-film.webp').read_bytes()).decode()
    fw, fh, cols, frames = film['width'], film['height'], film['columns'], film['frames']
    k = 640 / fw
    share = lambda f: 4 + f / film['length'] * 78  # rests on the sketch, plays, then rests on the robot
    at = lambda i: f'translate({-(i % cols) * fw}px,{-(i // cols) * fh}px)'
    last, rows = len(frames) - 1, -(-len(frames) // cols)
    css = f'.film{{transform:{at(last)};animation:film {dur}s step-end infinite}}@keyframes film{{'
    css += f'0%{{transform:{at(0)}}}' + ''.join(f'{share(f):.2f}%{{transform:{at(i)}}}' for i, f in enumerate(frames)) + '}'
    body = (f'<g transform="translate(566 0) scale({k})"><svg width="{fw}" height="{fh}" viewBox="0 0 {fw} {fh}">'
            f'<image class="film" width="{fw * cols}" height="{fh * rows}" href="data:image/webp;base64,{data}"/></svg></g>')
    body += f'<path d="M80 62l22 12.7v25.4L80 112.8 58 100.1V74.7z" fill="none" stroke="{BONE}" stroke-width="6.5"/>'
    body += anek('BrickDocs', 120, 108, 60, BONE)
    body += anek('Everything', 58, 166, 33, BONE) + anek('BrickBot knows.', 58 + width('Everything ', 33, 125, 800, 'AnekLatin'), 166, 33, BOT)
    steps = ('Sketch', 'Extrude', 'Pockets', 'Drivetrain', 'Intake', 'Turret and shooter', 'Finished robot')
    ends = (0, 44, 98, 176, 220, 260, 290)  # the frames where each step is done, from the BrickDocs home page
    starts = [0] + [share(f) for f in ends[:-1]]
    y0, gap = 226, 36
    bar = ''
    for i, step in enumerate(steps):
        a, b = starts[i], starts[i + 1] if i < 6 else 100
        body += anek(step, 78, y0 + i * gap, 25, BOT if i == 6 else BONE, 110, 650, 0, f'class="s{i}"')
        css += (f'.s{i}{{animation:s{i} {dur}s step-end infinite}}@keyframes s{i}{{0%{{fill:{BOT if i == 0 else "#5C5A53"}}}'
                f'{a:.2f}%{{fill:{BOT}}}' + (f'{b:.2f}%,100%{{fill:{BONE}}}' if i < 6 else '') + '}')
        bar += f'{a:.2f}%{{transform:translateY({(max(i - 1, 0) - 6) * gap}px)}}{a + 2.5:.2f}%{{transform:translateY({(i - 6) * gap}px)}}'
    y = y0 + 6 * gap + 13
    css += f'.bar{{animation:bar {dur}s cubic-bezier(.16,1,.3,1) infinite}}@keyframes bar{{{bar}100%{{transform:none}}}}'
    body += (f'<g class="bar"><path d="M58 {y}H400" stroke="{BOT}" stroke-width="4"/><rect x="378" y="{y - 10}" width="42" height="20" rx="8" fill="{BOT}"/>'
             f'<path d="M390 {y - 3}h18M390 {y + 3}h18" stroke="#000" stroke-width="2.5"/></g>')
    save('brickdocs', h, '#000', body + EDGE, css)


# --- brick-web: the team's apps write to one database, the public sites read it; BrickBot's field tape below --
def brickweb():
    h = 480
    mark = ''.join(re.findall(r'<(?:path|polygon|rect)[^>]*/>', (HERE / 'brickbot-wordmark.svg').read_text())).replace(' class="cls-1"', '')
    def board(name, x, y, cls=''):
        return (f'<g class="{cls}" style="transform-origin:{x + 88}px {y + 42}px"><rect x="{x}" y="{y}" width="176" height="84" rx="18" fill="#1C1B18" stroke="#45433B" stroke-width="2.5"/>'
                f'{anek(name, x + 88, y + 52, 29, BONE, 118, 750, .5)}</g>')
    ins = [(y, f'M690 {y}C770 {y} 750 184 818 184') for y in (68, 184, 300)]
    outs = [(y, f'M922 184C985 184 950 {y} 990 {y}') for y in (116, 252)]
    body = (f'<defs><g id="mark">{mark}</g><radialGradient id="glow"><stop stop-color="{BOT}" stop-opacity=".55"/><stop offset="1" stop-color="{BOT}" stop-opacity="0"/></radialGradient></defs>'
            f'<circle class="glow" cx="870" cy="184" r="150" fill="url(#glow)" opacity=".5"/>')
    for i, (_, d) in enumerate(ins + outs):
        cls = 'i' if i < 3 else 'o'
        body += (f'<path d="{d}" fill="none" stroke="#5C5A53" stroke-width="7" stroke-linecap="round" stroke-dasharray="0 13"/>'
                 f'<path class="{cls}" d="{d}" pathLength="100" fill="none" stroke="{BOT}" stroke-width="12" stroke-linecap="round"/>'
                 f'<path class="{cls}" d="{d}" pathLength="100" fill="none" stroke="#FFFBD6" stroke-width="5" stroke-linecap="round"/>')
    for name, (y, _) in zip(('Auth', 'CMS', 'Stock'), ins):
        body += board(name, 514, y - 42)
    for name, (y, _) in zip(('Website', 'Links'), outs):
        body += board(name, 990, y - 42, 'w')
    body += (f'<g class="db" style="transform-origin:870px 184px"><path d="M816 134v100c0 34 108 34 108 0V134z" fill="{BOT}"/>'
             f'<ellipse cx="870" cy="134" rx="54" ry="21" fill="#FFFBD6"/><path d="M884 164l-36 44h20l-10 38 38-48h-21z" fill="#000"/></g>')
    body += anek('brick-', 58, 150, 66, BONE) + anek('web', 58 + width('brick-', 66, 125, 800, 'AnekLatin'), 150, 66, BOT)
    body += anek('A robotics team', 58, 208, 35, BONE, 115, 700) + anek('runs on this', 58, 250, 35, BONE, 115, 700)

    def tape(cls, y, tilt, fill, items, secs, back):
        x, strip = 0, ''
        for item in items * 2:
            if item == 'BRICKBOT':
                strip += f'<use href="#mark" transform="translate({x:.0f} -33) scale(.17)" fill="{BOT}"/>'
                x += 1115 * .17 + 44
            else:
                strip += anek(item, x, 0, 30, BOT if back else '#000', 118, 750)
                x += width(item, 30, 118, 750, 'AnekLatin') + 44
                if not back:
                    strip += f'<path d="M{x - 18:.0f}-27l-13 16h8l-4 14 14-18h-8z" fill="{BURGUNDY}"/>'
                    x += 18
        a, b = (-x / 2, 0) if back else (0, -x / 2)
        return (f'<g transform="translate(600 {y}) rotate({tilt})"><rect x="-660" y="-27" width="1320" height="54" fill="{fill}"/>'
                f'<g transform="translate(-660 10)"><g class="{cls}">{strip}</g></g></g>',
                f'.{cls}{{animation:{cls} {secs}s linear infinite}}@keyframes {cls}{{from{{transform:translateX({a:.1f}px)}}to{{transform:translateX({b:.1f}px)}}}}')
    back, css1 = tape('tb', 404, 3.2, BURGUNDY, ['BRICKBOT', '#15996'] * 5, 44, True)
    front, css2 = tape('tf', 432, -1.2, BOT, ['One login', 'Five apps', 'Permissions in the database', 'English and Romanian', 'Card donations'], 34, False)
    css = css1 + css2 + (
        '.i,.o{stroke-dasharray:12 200;stroke-dashoffset:14}.i{animation:i 3.6s infinite both}.o{animation:o 3.6s infinite both}'
        '@keyframes i{0%{stroke-dashoffset:14;animation-timing-function:ease-in}36%,100%{stroke-dashoffset:-102}}'
        '@keyframes o{0%,46%{stroke-dashoffset:14;animation-timing-function:ease-out}76%,100%{stroke-dashoffset:-102}}'
        '.db{animation:d 3.6s infinite both}@keyframes d{0%,33%,54%,100%{transform:none}41%{transform:scale(1.1)}}'
        '.glow{animation:g 3.6s infinite both}@keyframes g{0%,32%{opacity:.25}41%{opacity:1}80%,100%{opacity:.25}}'
        '.w{animation:w 3.6s infinite both}@keyframes w{0%,68%,92%,100%{transform:none}76%{transform:scale(1.07)}}')
    save('brick-web', h, '#000', body + back + front + EDGE, css)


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
