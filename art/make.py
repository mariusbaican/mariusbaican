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
    h, film = 600, json.loads((HERE / 'quickstart-film.json').read_text())
    data = base64.b64encode((HERE / 'quickstart-film.webp').read_bytes()).decode()
    fw, fh, cols, frames, length = film['width'], film['height'], film['columns'], film['frames'], film['length']
    dur, rows = length / 30, -(-len(frames) // cols)
    at = lambda i: f'translate({-(i % cols) * fw}px,{-(i // cols) * fh}px)'
    css = f'.film{{transform:{at(frames.index(film["still"]))};animation:film {dur}s step-end infinite}}@keyframes film{{'
    css += ''.join(f'{f / length * 100:.2f}%{{transform:{at(i)}}}' for i, f in enumerate(frames)) + '}'
    body = (f'<g transform="translate(560 0) scale({640 / fw})"><svg width="{fw}" height="{fh}" viewBox="0 0 {fw} {fh}">'
            f'<image class="film" width="{fw * cols}" height="{fh * rows}" href="data:image/webp;base64,{data}"/></svg></g>')
    body += '<path d="M552 0h16v520h-16z"/>'  # hides the hairline along the film's edge
    body += anek('Quickstart', 58, 122, 72, BOT)
    for i, s in enumerate(('The framework our', 'robots start from')):
        body += anek(s, 58, 184 + i * 42, 33, BONE)
    # when each command runs, in frames, from the simulation behind the film
    x0, span = 196, 318
    for i, (name, bars) in enumerate(film['lanes'].items()):
        y = 330 + i * 62
        body += anek(name, 58, y + 30, 28, BONE, 110, 700) + f'<rect x="{x0}" y="{y}" width="{span}" height="42" rx="10" fill="#1D1C18"/>'
        for a, b in bars:
            box = f'x="{x0 + a / length * span:.1f}" y="{y}" width="{(b - a) / length * span:.1f}" height="42" rx="10"'
            body += f'<rect {box} fill="{BURGUNDY}"/><rect {box} fill="{BOT}" class="l{i}{a}"/>'
            css += f'.l{i}{a}{{animation:l{i}{a} {dur}s step-end infinite}}@keyframes l{i}{a}{{0%{{opacity:0}}{a / length * 100:.2f}%{{opacity:1}}{b / length * 100:.2f}%,100%{{opacity:0}}}}'
    css += f'.head{{animation:head {dur}s linear infinite}}@keyframes head{{to{{transform:translateX({span}px)}}}}'
    body += f'<path class="moving head" d="M{x0} 314V512" stroke="{BONE}" stroke-width="5" stroke-linecap="round"/>'
    save('quickstart', h, '#000', body + EDGE.replace('height="477"', f'height="{h - 3}"'), css)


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


# --- Top 10: the rank races down from 8,000 and lands, next to the robot that did it --------------------------
def top10():
    h, dur, land = 480, 16, 11  # land: when the count stops, in % of the loop
    film = json.loads((HERE / 'turntable.json').read_text())
    data = base64.b64encode((HERE / 'turntable.webp').read_bytes()).decode()
    fw, fh, cols, n = film['width'], film['height'], film['columns'], film['frames']
    at = lambda i: f'translate({-(i % cols) * fw}px,{-(i // cols) * fh}px)'
    css = f'.film{{transform:{at(0)};animation:film {dur / 2}s step-end infinite}}@keyframes film{{'
    css += ''.join(f'{i / n * 100:.2f}%{{transform:{at(i)}}}' for i in range(n)) + '}'
    body = (f'<g transform="translate(560 0) scale({640 / fw})"><svg width="{fw}" height="{fh}" viewBox="0 0 {fw} {fh}">'
            f'<image class="film" width="{fw * cols}" height="{fh * -(-n // cols)}" href="data:image/webp;base64,{data}"/></svg></g>')
    size = 520 / width('Top 10', 1, 125, 800, 'AnekLatin')
    ranks = (8000, 7461, 6630, 5574, 4402, 3247, 2235, 1443, 879, 512, 287, 156, 84, 46, 27, 17, 12)
    for i, rank in enumerate(ranks):
        # each number stays a little longer than the last, so the count brakes
        a, b = (land * (k / len(ranks)) ** 1.6 for k in (i, i + 1))
        body += f'<g opacity="0" class="n{i}">{anek(f"{rank:,}", 54, 222, size, BONE)}</g>'
        css += f'.n{i}{{animation:n{i} {dur}s step-end infinite}}@keyframes n{i}{{0%{{opacity:{int(i == 0)}}}{f"{a:.2f}%{{opacity:1}}" if i else ""}{b:.2f}%,100%{{opacity:0}}}}'
    body += f'<g class="top">{anek("Top 10", 54, 222, size, BOT)}</g>'
    css += (f'.top{{transform-origin:54px 222px;animation:top {dur}s infinite}}@keyframes top{{0%,{land - .01}%{{opacity:0;transform:scale(1.16)}}'
            f'{land}%{{opacity:1;transform:scale(1.16);animation-timing-function:cubic-bezier(.16,1,.3,1)}}{land + 3}%,100%{{opacity:1;transform:none}}}}')
    line = f'fill="none" stroke="{BOT}" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"'
    globe = 'M22 3a19 19 0 1 0 0 38a19 19 0 1 0 0-38zM22 3c-11 10-11 28 0 38c11-10 11-28 0-38zM3 22h38'
    trophy = 'M12 5h20v12a10 10 0 0 1-20 0zM12 9H4c0 8 3 12 9 12M32 9h8c0 8-3 12-9 12M22 27v8M13 39h18M16 39c0-3 3-4 6-4s6 1 6 4'
    for y, icon, label in ((282, globe, 'of 8,000+ teams worldwide'), (346, trophy, 'First World Championship')):
        body += f'<path transform="translate(58 {y})" d="{icon}" {line}/>' + anek(label, 122, y + 33, 31, BONE, 105, 700)
    save('top10', h, '#000', body + EDGE, css)


# --- Stack: a grid of logos; a wave lights each one up in its own colour ------------------------------------
def stack():
    ink, bg, dur = '#160B3A', '#8A6BFF', 7
    x0, across, gap, tall = 48, 1104, 12, 128
    lum = lambda c: sum(int(c[i:i + 2], 16) * k for i, k in ((1, .299), (3, .587), (5, .114)))
    body, css = '', f'.lit{{animation:lit {dur}s ease-in-out infinite backwards}}@keyframes lit{{0%,30%,100%{{opacity:0}}6%,20%{{opacity:1}}}}'
    y = 44
    for r, (title, icons) in enumerate(json.loads((HERE / 'icons.json').read_text()).items()):
        body += anek(title, x0, y + 26, 32, ink)
        y += 46
        wide = (across - gap * (len(icons) - 1)) / len(icons)
        for i, icon in enumerate(icons):
            x, k = x0 + i * (wide + gap), 56 / icon['box']
            color = '#FFFFFF' if lum(icon['color']) < 25 else icon['color']  # black logos light up white
            def tile(fill, on):
                return (f'<rect x="{x:.1f}" y="{y}" width="{wide:.1f}" height="{tall}" rx="18" fill="{fill}"/>'
                        f'<path transform="translate({x + wide / 2 - 28:.1f} {y + 18}) scale({k:.4f})" fill="{on}" fill-rule="evenodd" d="{icon["path"]}"/>'
                        + anek(icon['name'], x + wide / 2, y + 108, 20, on, 88, 650, .5))
            delay = (x + wide / 2) / W * 2.6 + r * .35
            body += tile(ink, '#fff') + f'<g class="lit" style="animation-delay:{delay:.2f}s">{tile(color, ink if lum(color) > 120 else "#fff")}</g>'
        y += tall + 26
    save('stack', y + 18, bg, body, css)


def button(name, label, bg, ink):
    body = text(label, 44, 98, 56, ink, 125, 900)
    body += f'<path class="a" d="M480 100L528 52M490 52h38v38" fill="none" stroke="{ink}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>'
    save(name, 150, bg, body, '.a{animation:a 2.8s ease-in-out infinite}@keyframes a{0%,60%,100%{transform:none}30%{transform:translate(9px,-9px)}}', 590)


if __name__ == '__main__':
    for draw in (hero, pallow, brickdocs, brickweb, quickstart, agent, top10, stack):
        draw()
    button('linkedin', 'LinkedIn', '#1F57E0', '#fff')
    button('email', 'Email', ORANGE, '#2B0F04')
