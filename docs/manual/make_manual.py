#!/usr/bin/env python3
"""Build docs/ULS-03GW_manual.pdf.

    uv run --with reportlab --with pillow --with svglib python docs/manual/make_manual.py

Art (docs/manual/art/) comes from the Wai dashboard: brand-mark.svg and icons/*.svg are its SVG symbols,
scene.png is its landscape scene rendered at 2x (tank at 73 %, alarms at 90 % and 20 %).
Fonts: Fraunces (headings, fonts/, SIL OFL) and Lato (body, system font, DejaVu Sans as fallback).

setup_page.png is a screenshot of the real setup page (firmware/apps/uls03gw/web/index.html) served by
mock_server.py with example settings. Retake it with headless Firefox if the page changes:

    python3 docs/manual/mock_server.py firmware/apps/uls03gw/web/index.html &
    firefox --headless --window-size=460,2900 --screenshot docs/manual/setup_page.png http://127.0.0.1:8765/
"""
import io
import os

from PIL import Image
from reportlab.graphics.shapes import Circle, Drawing, Group, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (CondPageBreak, Flowable, Image as RLImage, KeepTogether, PageBreakIfNotEmpty,
                                Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)
from svglib.svglib import svg2rlg

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'docs', 'ULS-03GW_manual.pdf')
ART = os.path.join(HERE, 'art')
FW = '0.2.3'
REPO = 'github.com/NzLHD/uls03gw-firmware'

# --------------------------------------------------------------------------- fonts

def _font(name, *paths):
    for p in paths:
        if os.path.exists(p):
            pdfmetrics.registerFont(TTFont(name, p))
            return
    raise SystemExit('font not found: %s' % name)

LATO = '/usr/share/fonts/truetype/lato'
DEJAVU = '/usr/share/fonts/truetype/dejavu'
_font('Body', LATO + '/Lato-Regular.ttf', DEJAVU + '/DejaVuSans.ttf')
_font('Body-B', LATO + '/Lato-Bold.ttf', DEJAVU + '/DejaVuSans-Bold.ttf')
_font('Body-I', LATO + '/Lato-Italic.ttf', DEJAVU + '/DejaVuSans-Oblique.ttf')
_font('Body-BI', LATO + '/Lato-BoldItalic.ttf', DEJAVU + '/DejaVuSans-BoldOblique.ttf')
_font('Head', os.path.join(HERE, 'fonts', 'Fraunces-SemiBold.ttf'), DEJAVU + '/DejaVuSerif-Bold.ttf')
_font('Mono', DEJAVU + '/DejaVuSansMono.ttf')
_font('Sym', DEJAVU + '/DejaVuSans.ttf')          # for glyphs like ● in text
pdfmetrics.registerFontFamily('Body', normal='Body', bold='Body-B', italic='Body-I', boldItalic='Body-BI')

# --------------------------------------------------------------------------- palette (Wai dashboard)

C = colors.HexColor
PAPER, PAPER2, SURFACE2 = C('#f3f0e8'), C('#ebe7dc'), C('#f8f5ee')
INK, INK2, MUTED = C('#1b2620'), C('#47554c'), C('#7a857d')
LINE, LINE2 = C('#e2ddd1'), C('#d4cebf')
BRAND, BRAND2, BRAND_SOFT = C('#1f5a3d'), C('#2f7350'), C('#e1ecdf')
WATER, WATER_SOFT = C('#1f84b8'), C('#ddeef6')
ALARM, ALARM_SOFT = C('#c8372d'), C('#f8e1dc')
WARN, WARN_SOFT = C('#c98a07'), C('#f8eccb')
OK = C('#2f8a4f')

S = {
    'kicker': ParagraphStyle('kicker', fontName='Body-B', fontSize=9, leading=12, textColor=BRAND2),
    'title': ParagraphStyle('title', fontName='Head', fontSize=34, leading=38, textColor=INK),
    'sub': ParagraphStyle('sub', fontName='Body', fontSize=12, leading=16, textColor=INK2),
    'lead': ParagraphStyle('lead', fontName='Body', fontSize=10.6, leading=15.5, textColor=INK),
    'h1': ParagraphStyle('h1', fontName='Head', fontSize=19, leading=23, textColor=BRAND),
    'h2': ParagraphStyle('h2', fontName='Body-B', fontSize=11.5, leading=15, textColor=INK, spaceBefore=9,
                         spaceAfter=4),
    'body': ParagraphStyle('body', fontName='Body', fontSize=9.8, leading=14, textColor=INK, spaceAfter=5),
    'small': ParagraphStyle('small', fontName='Body', fontSize=8.4, leading=11.4, textColor=MUTED),
    'cell': ParagraphStyle('cell', fontName='Body', fontSize=8.8, leading=11.6, textColor=INK),
    'cellm': ParagraphStyle('cellm', fontName='Body', fontSize=8.4, leading=11, textColor=INK2),
    'head': ParagraphStyle('head', fontName='Body-B', fontSize=8.6, leading=11, textColor=colors.white),
    'li': ParagraphStyle('li', fontName='Body', fontSize=9.8, leading=14, textColor=INK, leftIndent=15,
                         bulletIndent=2, spaceAfter=3, bulletFontName='Body-B', bulletColor=BRAND2),
    'note': ParagraphStyle('note', fontName='Body', fontSize=9.2, leading=13, textColor=INK),
    'code': ParagraphStyle('code', fontName='Mono', fontSize=7.8, leading=11, textColor=INK),
    'card_t': ParagraphStyle('card_t', fontName='Body-B', fontSize=10, leading=13, textColor=INK),
    'card_b': ParagraphStyle('card_b', fontName='Body', fontSize=8.8, leading=12.2, textColor=INK2),
    'toc': ParagraphStyle('toc', fontName='Body', fontSize=10.5, leading=14, textColor=INK),
    'tocn': ParagraphStyle('tocn', fontName='Body-B', fontSize=10.5, leading=14, textColor=MUTED,
                           alignment=2),
}

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
FULL_W = PAGE_W - 2 * MARGIN


def P(text, style='body'):
    return Paragraph(text, S[style])


def mono(text):
    return '<font name="Mono" size="8.4">%s</font>' % text


def bullets(items):
    return [Paragraph(t, S['li'], bulletText='•') for t in items]


def numbered(items):
    return [Paragraph(t, S['li'], bulletText='%d' % (i + 1)) for i, t in enumerate(items)]


# --------------------------------------------------------------------------- art

def icon(name, size, color):
    """Dashboard icon (24x24 stroke symbol) as a vector Drawing of `size` points."""
    svg = open(os.path.join(ART, 'icons', name + '.svg')).read().replace('currentColor', color)
    d = svg2rlg(io.StringIO(svg))
    s = size / d.width
    g = Group(*d.contents)
    g.transform = (s, 0, 0, s, 0, 0)
    out = Drawing(size, size)
    out.add(g)
    return out


def badge(name, size=26, bg=BRAND, fg='#ffffff'):
    """Icon in a rounded square, like the dashboard's section markers."""
    d = Drawing(size, size)
    d.add(Rect(0, 0, size, size, rx=size * 0.27, ry=size * 0.27, fillColor=bg, strokeColor=None))
    ic = icon(name, size * 0.62, fg)
    g = Group(*ic.contents)
    off = size * 0.19
    g.transform = (1, 0, 0, 1, off, off)
    d.add(g)
    return d


def brand_mark(size):
    d = svg2rlg(os.path.join(ART, 'brand-mark.svg'))
    s = size / d.width
    g = Group(*d.contents)
    g.transform = (s, 0, 0, s, 0, 0)
    out = Drawing(size, size)
    out.add(g)
    return out


# --------------------------------------------------------------------------- building blocks

def section(num, title, icon_name, key):
    """Section heading: icon badge + number and title (Fraunces). key is used for the contents page."""
    t = Table([[badge(icon_name, 26), Paragraph('<font color="#7a857d">%d</font>&nbsp;&nbsp;%s' % (num, title),
                                                 S['h1'])]],
              colWidths=[34, FULL_W - 34])
    t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 0), ('TOPPADDING', (0, 0), (-1, -1), 0),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 0)]))
    t._toc_key = key
    return [t, Rule(BRAND_SOFT, 1.2, 4, 8)]


class Rule(Flowable):
    def __init__(self, color, width, before, after):
        super().__init__()
        self.color, self.lw, self.before, self.after = color, width, before, after

    def wrap(self, aw, ah):
        self.w = aw
        return aw, self.before + self.after

    def draw(self):
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.lw)
        self.canv.line(0, self.after, self.w, self.after)


def callout(text, kind='info'):
    """Tinted note with an icon and a coloured left edge."""
    bg, edge, ic = {'info': (BRAND_SOFT, BRAND2, 'info'), 'warn': (WARN_SOFT, WARN, 'alert'),
                    'water': (WATER_SOFT, WATER, 'drop')}[kind]
    t = Table([[icon(ic, 14, edge.hexval().replace('0x', '#')), Paragraph(text, S['note'])]],
              colWidths=[24, FULL_W - 24])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), bg), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                           ('LINEBEFORE', (0, 0), (0, -1), 3, edge),
                           ('LEFTPADDING', (0, 0), (0, -1), 8), ('LEFTPADDING', (1, 0), (1, -1), 0),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 10), ('TOPPADDING', (0, 0), (-1, -1), 7),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 7)]))
    t.spaceBefore, t.spaceAfter = 3, 8
    return [t]


def code_block(text):
    t = Table([[Paragraph(text, S['code'])]], colWidths=[FULL_W])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), SURFACE2), ('BOX', (0, 0), (-1, -1), 0.6, LINE),
                           ('LEFTPADDING', (0, 0), (-1, -1), 9), ('RIGHTPADDING', (0, 0), (-1, -1), 9),
                           ('TOPPADDING', (0, 0), (-1, -1), 6), ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
    t.spaceBefore, t.spaceAfter = 2, 7
    return [t]


def table(rows, widths, head=True, first_bold=False):
    data = []
    for r, row in enumerate(rows):
        cells = []
        for c, v in enumerate(row):
            if head and r == 0:
                cells.append(Paragraph(str(v), S['head']))
            elif isinstance(v, (Flowable, Drawing)):
                cells.append(v)
            elif c == 0 and first_bold:
                cells.append(Paragraph('<b>%s</b>' % v, S['cell']))
            else:
                cells.append(Paragraph(str(v), S['cell']))
        data.append(cells)
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [('VALIGN', (0, 0), (-1, -1), 'TOP'),
          ('LINEBELOW', (0, 0), (-1, -1), 0.5, LINE),
          ('TOPPADDING', (0, 0), (-1, -1), 4.2), ('BOTTOMPADDING', (0, 0), (-1, -1), 4.2),
          ('LEFTPADDING', (0, 0), (-1, -1), 6), ('RIGHTPADDING', (0, 0), (-1, -1), 6)]
    if head:
        st += [('BACKGROUND', (0, 0), (-1, 0), BRAND), ('LINEBELOW', (0, 0), (-1, 0), 0, BRAND)]
    for r in range(1 if head else 0, len(rows)):
        if (r - (1 if head else 0)) % 2 == 1:
            st.append(('BACKGROUND', (0, r), (-1, r), SURFACE2))
    t.setStyle(TableStyle(st))
    return t


def led(color, text):
    return '<font name="Sym" color="%s">●</font>&nbsp;&nbsp;%s' % (color, text)


def cards(items, cols=2):
    """Grid of feature cards: (icon, title, text)."""
    cw = (FULL_W - (cols - 1) * 8) / cols
    rows, row = [], []
    for name, title, text in items:
        inner = Table([[icon(name, 18, '#2f7350'), Paragraph(title, S['card_t'])],
                       ['', Paragraph(text, S['card_b'])]], colWidths=[26, cw - 26 - 20])
        inner.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('VALIGN', (0, 1), (-1, 1), 'TOP'),
                                   ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                                   ('TOPPADDING', (0, 0), (-1, -1), 1), ('BOTTOMPADDING', (0, 0), (-1, -1), 1)]))
        row.append(inner)
        if len(row) == cols:
            rows.append(row)
            row = []
    if row:
        rows.append(row + [''] * (cols - len(row)))
    widths = []
    for i in range(cols):
        widths += [cw] + ([8] if i < cols - 1 else [])
    data = [[c for i, cell in enumerate(r) for c in ([cell] + ([''] if i < cols - 1 else []))] for r in rows]
    t = Table(data, colWidths=widths)
    st = [('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 10),
          ('RIGHTPADDING', (0, 0), (-1, -1), 10), ('TOPPADDING', (0, 0), (-1, -1), 9),
          ('BOTTOMPADDING', (0, 0), (-1, -1), 10)]
    for r in range(len(data)):
        for i in range(cols):
            col = i * 2
            st += [('BACKGROUND', (col, r), (col, r), SURFACE2), ('BOX', (col, r), (col, r), 0.6, LINE)]
    t.setStyle(TableStyle(st + [('TOPPADDING', (0, 0), (-1, -1), 9)]))
    return t


# --------------------------------------------------------------------------- tank diagram

def tank_diagram():
    """Side view of a tank with the measurements the settings refer to (example values)."""
    W, Hh = 470, 306
    d = Drawing(W, Hh)
    H_CM, FULL_CM, DIST_CM = 180.0, 25.0, 66.0         # example: matches the screenshot
    UP, LOW = 0.90, 0.20
    top, bottom = 274.0, 12.0                           # y of the sensor face and the tank bottom

    def y(cm_from_sensor):
        return top - cm_from_sensor / H_CM * (top - bottom)
    span = H_CM - FULL_CM
    y_full, y_surf = y(FULL_CM), y(DIST_CM)
    y_up, y_low = y(H_CM - UP * span), y(H_CM - LOW * span)
    tx0, tx1 = 155, 315

    # ground
    d.add(Rect(60, bottom - 8, 380, 8, fillColor=PAPER2, strokeColor=None))
    # water, with a lighter band at the surface
    d.add(Rect(tx0, bottom, tx1 - tx0, y_surf - bottom, fillColor=C('#cfe6f3'), strokeColor=None))
    d.add(Rect(tx0, y_surf - 8, tx1 - tx0, 8, fillColor=C('#b9dbee'), strokeColor=None))
    d.add(Line(tx0, y_surf, tx1, y_surf, strokeColor=WATER, strokeWidth=1.6))
    # blind zone
    y_blind = y(10)
    d.add(Rect(tx0, y_blind, tx1 - tx0, top - y_blind, fillColor=PAPER, strokeColor=None))
    d.add(String(tx0 + 6, y_blind + 3.5, 'blind zone (10 cm)', fontName='Body-I', fontSize=6.8,
                 fillColor=MUTED))
    # tank walls and roof
    d.add(Rect(tx0, bottom, tx1 - tx0, top + 4 - bottom, fillColor=None, strokeColor=INK, strokeWidth=1.8))
    d.add(Polygon([tx0 - 4, top + 4, (tx0 + tx1) / 2, top + 22, tx1 + 4, top + 4], fillColor=C('#dfe3e1'),
                  strokeColor=INK, strokeWidth=1.2))
    # sensor
    sx = (tx0 + tx1) / 2
    d.add(Rect(sx - 16, top, 32, 13, rx=3, ry=3, fillColor=BRAND, strokeColor=None))
    d.add(String(sx + 22, top + 26, 'sensor', fontName='Body-B', fontSize=8.5, fillColor=BRAND))
    for dx in (-7, 0, 7):
        d.add(Line(sx + dx, top, sx + dx * 1.6, y_surf, strokeColor=WATER, strokeWidth=0.7,
                   strokeDashArray=[2, 2.2]))

    def hline(yy, color, label, dash):
        d.add(Line(tx0, yy, tx1, yy, strokeColor=color, strokeWidth=1.1, strokeDashArray=dash))
        d.add(String(tx0 + 5, yy + 3.5, label, fontName='Body-B', fontSize=7, fillColor=color))

    hline(y_full, INK2, 'full line (100 %)', [4, 2])
    hline(y_up, ALARM, 'upper alarm 90 %', [3, 3])
    hline(y_low, WARN, 'lower alarm 20 %', [3, 3])
    d.add(String(tx0 + 5, y_surf - 11, 'liquid surface', fontName='Body-I', fontSize=7, fillColor=WATER))
    d.add(String(tx0 + 5, bottom + 5, 'tank bottom (0 %)', fontName='Body-I', fontSize=7, fillColor=INK2))

    def arrow(x, y0, y1, label, sub, color, side):
        d.add(Line(x, y0, x, y1, strokeColor=color, strokeWidth=1.1))
        for yy, s in ((y0, 1), (y1, -1)):
            d.add(Polygon([x, yy, x - 3, yy + 6 * s, x + 3, yy + 6 * s], fillColor=color, strokeColor=None))
        my = (y0 + y1) / 2
        dx, anchor = (7, 'start') if side == 'right' else (-7, 'end')
        d.add(String(x + dx, my + 3, label, fontName='Body-B', fontSize=8.6, fillColor=color, textAnchor=anchor))
        d.add(String(x + dx, my - 8, sub, fontName='Body', fontSize=7.4, fillColor=MUTED, textAnchor=anchor))
        near = tx0 if x < tx0 else tx1
        for yy in (y0, y1):
            d.add(Line(min(x, near), yy, max(x, near), yy, strokeColor=LINE2, strokeWidth=0.6))

    arrow(44, top, bottom, 'Install height', '180 cm (setting)', BRAND, 'right')
    arrow(140, top, y_full, 'Full distance', '25 cm (setting)', BRAND, 'left')
    arrow(342, top, y_surf, 'Distance', '66 cm (measured)', WATER, 'right')
    arrow(412, y_surf, bottom, 'Depth', '114 cm', C('#17658c'), 'right')
    k = 0.88
    d.scale(k, k)
    d.width, d.height = W * k, Hh * k
    d.hAlign = 'CENTER'
    return d


# --------------------------------------------------------------------------- screenshot

def screenshot_pair(width_total, max_h):
    """The (tall) setup page screenshot, split at a gap between cards into two columns."""
    im = Image.open(os.path.join(HERE, 'setup_page.png')).convert('RGB')
    w, h = im.size
    bg = im.getpixel((5, h - 5))
    rows = [yy for yy in range(h) if any(im.getpixel((x, yy)) != bg for x in range(0, w, 3))]
    end = rows[-1] + 12
    blank = [yy for yy in range(int(end * 0.4), int(end * 0.6))
             if all(im.getpixel((x, yy)) == bg for x in range(0, w, 2))]
    mid = min(blank, key=lambda yy: abs(yy - end / 2)) if blank else end // 2
    parts = []
    for i, (a, b) in enumerate(((0, mid), (mid, end))):
        p = os.path.join(HERE, '_part%d.png' % i)
        im.crop((0, a, w, b)).save(p)
        parts.append((p, b - a))
    col_w = (width_total - 10 * mm) / 2
    scale = min(col_w / w, max_h / max(hh for _, hh in parts))
    imgs = [RLImage(p, width=w * scale, height=hh * scale) for p, hh in parts]
    t = Table([imgs], colWidths=[width_total / 2, width_total / 2])
    t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                           ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0)]))
    return t, [p for p, _ in parts]


# --------------------------------------------------------------------------- pages

SECTIONS = [  # key, number, title, icon
    ('glance', 1, 'At a glance', 'tank'),
    ('install', 2, 'Installing and measuring your tank', 'ruler'),
    ('setup', 3, 'Setting it up', 'wifi'),
    ('settings', 4, 'Settings', 'gear'),
    ('mqtt', 5, 'Home Assistant and MQTT', 'trend'),
    ('power', 6, 'Power', 'battery'),
    ('trouble', 7, 'Troubleshooting', 'alert'),
]
SEC = {k: (n, t, i) for k, n, t, i in SECTIONS}
SCENE_ASPECT = 1.95
SCENE_H = PAGE_W / SCENE_ASPECT


class Doc(SimpleDocTemplate):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.pages_of = {}

    def afterFlowable(self, f):
        key = getattr(f, '_toc_key', None)
        if key:
            self.pages_of[key] = self.page


def cover_scene():
    """The dashboard scene cropped from the right (tank side) to the cover's aspect ratio."""
    out = os.path.join(HERE, '_scene.png')
    if not os.path.exists(out):
        im = Image.open(os.path.join(ART, 'scene.png'))
        w, h = im.size
        cw = int(h * SCENE_ASPECT)
        im.crop((w - cw, 0, w, h)).save(out)
    return out


def cover_page(canvas, doc):
    canvas.saveState()
    canvas.drawImage(cover_scene(), 0, PAGE_H - SCENE_H, width=PAGE_W, height=SCENE_H)
    canvas.setFillColor(BRAND)
    canvas.rect(0, PAGE_H - SCENE_H - 2.2 * mm, PAGE_W, 2.2 * mm, stroke=0, fill=1)
    canvas.setFillColor(PAPER)
    canvas.rect(0, 0, PAGE_W, 22 * mm, stroke=0, fill=1)
    canvas.setFont('Body', 7.8)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, 12 * mm, 'The firmware was built by Claude (Anthropic\'s AI model). The developer '
                                       'tested and verified it on hardware.')
    canvas.drawString(MARGIN, 8 * mm, 'Source, releases and the install guide: %s · MIT licence' % REPO)
    canvas.restoreState()


def later_page(canvas, doc):
    canvas.saveState()
    # header
    bm = brand_mark(12)
    bm.drawOn(canvas, MARGIN, PAGE_H - 12 * mm)
    canvas.setFont('Body-B', 8)
    canvas.setFillColor(INK2)
    canvas.drawString(MARGIN + 17, PAGE_H - 12 * mm + 3, 'ULS-03GW tank level sensor')
    canvas.setFont('Body', 8)
    canvas.setFillColor(MUTED)
    canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 12 * mm + 3, 'User manual · firmware %s' % FW)
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.6)
    canvas.line(MARGIN, PAGE_H - 14.5 * mm, PAGE_W - MARGIN, PAGE_H - 14.5 * mm)
    # footer
    canvas.setFillColor(BRAND)
    canvas.roundRect(PAGE_W - MARGIN - 9 * mm, 8 * mm, 9 * mm, 5.4 * mm, 2.4 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont('Body-B', 8)
    canvas.drawCentredString(PAGE_W - MARGIN - 4.5 * mm, 9.75 * mm, str(doc.page))
    canvas.restoreState()


def story(pages_of):
    st = []
    pg = lambda k: str(pages_of.get(k, ''))

    # ---------------- cover
    st.append(Spacer(1, SCENE_H - 16 * mm + 9 * mm))
    title = Table([[brand_mark(46), [P('ULS-03GW · CLEAN FIRMWARE %s' % FW, 'kicker'), Spacer(1, 2),
                                     P('Tank level sensor', 'title'), Spacer(1, 3),
                                     P('User manual', 'sub')]]], colWidths=[58, FULL_W - 58])
    title.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                               ('RIGHTPADDING', (0, 0), (-1, -1), 0), ('TOPPADDING', (0, 0), (0, 0), 6)]))
    st += [title, Spacer(1, 12)]
    st.append(P('This firmware replaces the Tuya software on the ULS-03GW ultrasonic tank sensor. The sensor '
                'measures the distance down to the liquid, works out the depth and fill level, and sends them to '
                'your own MQTT broker instead of the Tuya cloud. Home Assistant finds it automatically.', 'lead'))
    st.append(Spacer(1, 14))
    st.append(P('In this manual', 'h2'))
    toc = []
    for key, num, t, ic in SECTIONS:
        toc.append([icon(ic, 15, '#2f7350'), P('<font color="#7a857d">%d</font>&nbsp;&nbsp;%s' % (num, t), 'toc'),
                    P(pg(key), 'tocn')])
    tt = Table(toc, colWidths=[24, FULL_W - 24 - 30, 30])
    tt.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LINEBELOW', (0, 0), (-1, -1), 0.5, LINE),
                            ('LEFTPADDING', (0, 0), (-1, -1), 2), ('RIGHTPADDING', (0, 0), (-1, -1), 2),
                            ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
    st.append(tt)
    st.append(Spacer(1, 10))
    st += callout('Installing the firmware (wiring, backup and flashing) is explained in the README of the '
                  'project repository. Keep your backup of the original firmware: writing it back restores the '
                  'stock Tuya software.', 'info')

    # ---------------- 1 at a glance
    st.append(PageBreakIfNotEmpty())
    st += section(*SEC['glance'][:2], SEC['glance'][2], 'glance')
    st.append(cards([
        ('ruler', 'Measures', 'Distance from the sensor down to the liquid, from 10 cm to 3 m.'),
        ('trend', 'Reports', 'Distance, depth, fill level, volume, alarm, Wi-Fi signal and power source.'),
        ('report', 'Sends to', 'Your own MQTT broker, with or without TLS. Home Assistant discovery is built in.'),
        ('battery', 'On battery', 'Wakes every 30 min to read with Wi-Fi off. It sends when something changed, '
                                  'an alarm changed or the button was pressed, and every 6 h as a heartbeat. '
                                  'Asleep it draws about 52 µA: around 5 years on 3× 18650 cells (estimate).'),
        ('plug', 'On USB power', 'Stays connected, reads every 10 s and sends on change.'),
        ('wifi', 'Setup', 'Through its own Wi-Fi network and web page. You don\'t need an app or an account.'),
    ]))
    st.append(Spacer(1, 6))
    st.append(P('Button', 'h2'))
    st.append(table([
        ['Do this', 'What happens'],
        ['Short press', 'Takes a reading and sends it now. A blue flash means it was sent; three red flashes mean '
                        'it failed.'],
        ['Hold 4 s', 'The blue light stays on. Release to open the setup network again.'],
        ['Hold 15 s', 'Blue and red blink fast. Release to erase all settings (factory reset).'],
        ['Press in setup', 'Leaves setup.'],
    ], [36 * mm, FULL_W - 36 * mm], first_bold=True))
    st.append(P('Lights', 'h2'))
    st.append(table([
        ['Light', 'Meaning'],
        [led('#1f84b8', 'Blue, slow blink'), 'The setup network is open.'],
        [led('#1f84b8', 'Blue, fast blink'), 'Connecting (after a button press).'],
        [led('#c8372d', 'Red, steady'), 'Running on USB power.'],
        [led('#d4cebf', 'Both off'), 'Normal on battery: the sensor sleeps between readings.'],
    ], [36 * mm, FULL_W - 36 * mm]))

    # ---------------- 2 install
    st.append(PageBreakIfNotEmpty())
    st += section(*SEC['install'][:2], SEC['install'][2], 'install')
    st += bullets([
        'Mount the sensor on top of the tank, pointing straight down at the liquid. Keep it away from the inlet, '
        'ladders and side walls: anything in the beam gives false echoes.',
        'The sensor cannot see anything in the first 10 cm below its face, so the full line must be at least '
        '10 cm below the sensor.',
        'Measure everything from the <b>face of the sensor</b>, not from the tank lid.',
    ])
    st.append(Spacer(1, 2))
    st.append(KeepTogether([tank_diagram()]))
    st.append(P('Example values, the same as in the screenshot in section 3.', 'small'))
    st.append(P('The two settings you have to enter', 'h2'))
    st.append(table([
        ['Setting', 'Measure from the sensor face to…'],
        ['Install height', 'the bottom of the tank (empty). This is the 0 % point.'],
        ['Full distance', 'the level you call full, for example the overflow. This is the 100 % point. Tip: fill '
                          'the tank, press <i>Read sensor now</i> and then <i>Use current distance as full</i>.'],
    ], [36 * mm, FULL_W - 36 * mm], first_bold=True))
    st.append(P('How the numbers are worked out', 'h2'))
    st.append(table([
        ['Value', 'Formula', 'Example'],
        ['depth', 'install height − distance', '180 − 66 = 114 cm'],
        ['level', 'depth ÷ (install height − full distance) × 100', '114 ÷ 155 = 73 %'],
        ['volume', 'level × tank volume', '73 % of 1000 L = 730 L'],
        ['alarm', '<i>upper</i> when level ≥ upper alarm; <i>lower</i> when level &lt; lower alarm', 'normal'],
    ], [22 * mm, 88 * mm, FULL_W - 110 * mm], first_bold=True))
    st += callout('Until the install height is larger than the full distance, the sensor reports %s and no '
                  'level. Both are 10 cm out of the box. If the liquid is out of reach (distance larger than the '
                  'install height), depth reads 0 with the error %s.'
                  % (mono('configured: false'), mono('distance_gt_height')), 'water')

    # ---------------- 3 setup
    st.append(PageBreakIfNotEmpty())
    st += section(*SEC['setup'][:2], SEC['setup'][2], 'setup')
    st += numbered([
        'Power the sensor. If it has never been set up, it opens its own Wi-Fi network <b>ULS-03GW-XXXXXX</b> and '
        'the blue light blinks slowly. To open it later, hold the button for 4 s.',
        'Join that network with your phone or laptop. The password is <b>uls03gw-setup</b>. The setup page opens '
        'by itself; if it doesn\'t, go to <b>http://192.168.4.1/</b>.',
        'Fill in Wi-Fi, MQTT and the tank values (see section 4), then press <b>Test Wi-Fi + MQTT</b>. It checks '
        'each step and tells you which one failed and why.',
        'Press <b>Save</b>. Then press the button, or wait 5 minutes, to leave setup. The sensor restarts and '
        'starts reporting.',
    ])
    st += callout('Change the setup network password (Device section) during the first setup.', 'warn')
    st.append(P('The status card', 'h2'))
    st.append(P('The top of the setup page shows what the sensor knows right now.'))
    st.append(table([
        ['Line', 'Meaning'],
        [mono('fw, mac'), 'Firmware version and the sensor\'s Wi-Fi address.'],
        [mono('power'), '<i>battery</i> or <i>usb</i>, from the power-detect pin.'],
        [mono('rssi_last'), 'Wi-Fi signal at the last connection, in dBm. Above −70 is fine; below −80 is weak.'],
        [mono('distance_mm'), 'Last measured distance from the sensor face to the liquid.'],
        [mono('depth_cm, level_pct'), 'Depth and fill level, worked out from the tank settings (section 2).'],
        [mono('alarm'), '<i>normal</i>, <i>lower</i> or <i>upper</i>.'],
        [mono('temp_c'), 'Temperature reported by the sensor head.'],
        [mono('last_send, last_error'), 'Whether the last report reached the broker, and the reason if not.'],
        [mono('boot_count'), 'Number of starts, including every wake from sleep.'],
    ], [42 * mm, FULL_W - 42 * mm]))

    st.append(PageBreakIfNotEmpty())
    st.append(P('The setup page', 'h2'))
    shots, parts = screenshot_pair(FULL_W, PAGE_H - 38 * mm - 80)
    st.append(shots)
    st.append(Spacer(1, 4))
    st.append(P('The setup page with example settings. Passwords and the certificate are never shown again '
                'after saving.', 'small'))

    # ---------------- 4 settings
    st.append(PageBreakIfNotEmpty())
    st += section(*SEC['settings'][:2], SEC['settings'][2], 'settings')
    st.append(P('Every setting is on the setup page. Leave a password field empty to keep the stored one; tick '
                '<i>clear</i> in the Device section to remove it.'))
    W1, W2, W3 = 34 * mm, 27 * mm, 25 * mm
    W4 = FULL_W - W1 - W2 - W3

    def group(title, rows):
        st.append(CondPageBreak(60 * mm))
        st.append(P(title, 'h2'))
        st.append(table([['Setting', 'Default', 'Range', 'What it does']] + rows, [W1, W2, W3, W4],
                        first_bold=True))

    group('Wi-Fi', [
        ['Network', '—', 'up to 32 chars', 'Your Wi-Fi name. <i>Scan</i> lists the networks it can see.'],
        ['Password', '—', '8–63 chars', 'Your Wi-Fi password. Leave empty for an open network.'],
        ['Host name', 'uls03gw-xxxxxx', 'letters, digits, -', 'The name it gives your router.'],
        ['Static IP', 'off', '', 'Use a fixed address instead of DHCP (IP, netmask, gateway, DNS). Saves about '
                                 '1 s per send on battery.'],
    ])
    group('MQTT', [
        ['Broker host / IP', '—', '', 'Your MQTT broker. Leave empty to only measure and show readings.'],
        ['Port', '8883', '1–65535', '8883 for TLS, 1883 without. Changes with the TLS box.'],
        ['TLS', 'on', '', 'Encrypts the connection. Without TLS the password and data travel in the clear.'],
        ['CA certificate', '—', 'PEM, ≤ 4 KB', 'The certificate of the authority that signed your broker\'s '
                                                'certificate (your %s), never a private key. Paste it or upload '
                                                'the file.' % mono('ca.crt')],
        ['Check broker name', 'on', '', 'The broker\'s certificate must match the host name or IP you entered.'],
        ['User / Password', '—', '', 'Your broker login, if it needs one.'],
        ['Client ID', 'uls03gw-xxxxxx', '', 'Must be unique on your broker.'],
        ['Base topic', 'uls03gw/xxxxxx', '', 'Start of every topic this sensor uses (see section 5).'],
        ['HA discovery', 'on', '', 'Announces the sensor to Home Assistant automatically.'],
        ['Discovery prefix', 'homeassistant', '', 'Leave as is unless you changed it in Home Assistant.'],
    ])
    group('Tank', [
        ['Install height', '10 cm', '1–1000 cm', 'Sensor face to the tank bottom (section 2).'],
        ['Full distance', '10 cm', '0–999 cm', 'Sensor face to the full line (section 2).'],
        ['Upper alarm %', '0 (off)', '0–100', 'Alarm <i>upper</i> when the level reaches this.'],
        ['Lower alarm %', '0 (off)', '0–100', 'Alarm <i>lower</i> when the level drops below this. Must be below '
                                              'the upper alarm.'],
        ['Tank volume', '0 (off)', '0–100000 L', 'Litres at 100 %. Adds a volume reading.'],
    ])
    group('Schedule', [
        ['Battery: read every', '30 min', '5–1440 min', 'How often it wakes up to measure.'],
        ['Battery: heartbeat', '6 h', '1–24 h', 'Sends even when nothing changed, so you know it is alive.'],
        ['USB: read every', '10 s', '2–3600 s', 'Reading interval on USB power.'],
        ['USB: heartbeat', '30 min', '5–1440 min', 'Heartbeat on USB power.'],
        ['Change threshold', '2 cm', '1–50 cm', 'Sends when the depth moved by more than this.'],
    ])
    group('Sensor (advanced)', [
        ['Warm-up', '500 ms', '100–5000 ms', 'Wait after switching the sensor head on before the first request. '
                                             'Below about 500 ms that first measurement is invalid, so the '
                                             'reading takes longer.'],
        ['Poll', '500 ms', '450–2000 ms', 'Time between requests to the head. It needs at least about 450 ms '
                                          'per measurement.'],
        ['Samples', '1', '1–15', 'Readings averaged per measurement. The head already smooths its readings.'],
    ])
    group('Device', [
        ['Setup AP password', 'uls03gw-setup', '8–63 chars or empty', 'Password of the setup network. Leaving it '
                                                                      'empty makes the network open, which is not '
                                                                      'recommended.'],
        ['Setup AP timeout', '5 min', '1–30 min', 'The setup network closes after this long without use.'],
    ])
    st.append(CondPageBreak(45 * mm))
    st.append(P('Buttons on the page', 'h2'))
    st.append(table([
        ['Button', 'What it does'],
        ['Save', 'Checks and stores the settings. Nothing is stored if any value is invalid.'],
        ['Test Wi-Fi + MQTT', 'Tries the settings on the page, saved or not: Wi-Fi, time, TLS, login, and a test '
                              'message to %s.' % mono('&lt;base&gt;/test')],
        ['Read sensor now', 'Takes one reading and shows the result.'],
        ['Reboot', 'Restarts the sensor.'],
        ['Factory reset', 'Erases all settings (asks first).'],
    ], [36 * mm, FULL_W - 36 * mm], first_bold=True))

    # ---------------- 5 mqtt
    st.append(PageBreakIfNotEmpty())
    st += section(*SEC['mqtt'][:2], SEC['mqtt'][2], 'mqtt')
    st.append(P('With discovery on, the sensor appears in Home Assistant as <b>Tank level</b> with Level, Depth, '
                'Volume, Alarm, Problem, Wi-Fi signal, Power source and Distance. It also has number boxes to '
                'change the install height, full distance, alarms, heartbeat and read interval.'))
    st.append(table([
        ['Topic', 'Content'],
        [mono('&lt;base&gt;/state'), 'Latest reading as JSON (retained).'],
        [mono('&lt;base&gt;/config'), 'Current tank, schedule and sensor settings (retained).'],
        [mono('&lt;base&gt;/set'), 'Send settings to the sensor (see below).'],
        [mono('&lt;base&gt;/status'), '<i>online</i> / <i>offline</i>, on USB power only.'],
    ], [42 * mm, FULL_W - 42 * mm]))
    st.append(P('Example state message', 'h2'))
    st += code_block('{"distance_mm": 655, "depth_cm": 114, "level_pct": 73, "alarm": "normal", '
                     '"volume_l": 730, "configured": true, "sensor_ok": true, "err": null, "power": "battery", '
                     '"wake": "timer", "rssi": -62, "reads_since_send": 3, "boot_count": 412, "fw": "%s"}' % FW)
    st.append(P('Changing settings over MQTT', 'h2'))
    st.append(P('On battery the sensor is only online for a few seconds at a time. Publish your change as a '
                '<b>retained</b> message to %s; the sensor applies it at its next send and then clears it. Press '
                'the button to apply it straight away.' % mono('&lt;base&gt;/set')))
    st += code_block('{"install_height_cm": 180, "full_distance_cm": 25, "heartbeat_h": 3}')
    st.append(P('Only tank, schedule and sensor settings can be changed this way. Wi-Fi, MQTT and the setup '
                'password can only be changed on the setup page, so a wrong message cannot lock you out. '
                '%s asks for a full report, and %s restarts the sensor.'
                % (mono('{"cmd":"report"}'), mono('{"cmd":"reboot"}'))))

    # ---------------- 6 power
    st.append(Spacer(1, 6))
    st.append(CondPageBreak(70 * mm))
    st += section(*SEC['power'][:2], SEC['power'][2], 'power')
    st += bullets([
        'On battery (battery connector, switch SW2 on) it measures every 30 min with Wi-Fi off and connects only '
        'to send. It draws 52 µA asleep and 16 mA for about 1 s per reading; a send takes a few seconds.',
        'On USB power it stays connected. If you unplug USB with a battery fitted, it switches to battery mode by '
        'itself.',
        'For solar, use one 18650 with a small (1 W) panel and a charger board connected to the battery connector. '
        'Don\'t use the USB input: USB power keeps the sensor awake.',
    ])

    # ---------------- 7 troubleshooting
    st.append(Spacer(1, 6))
    st.append(CondPageBreak(95 * mm))
    st += section(*SEC['trouble'][:2], SEC['trouble'][2], 'trouble')
    st.append(table([
        ['What you see', 'What to do'],
        ['Setup page does not open', 'Go to http://192.168.4.1/ while connected to ULS-03GW-XXXXXX.'],
        [mono('configured: false'), 'Set the install height and full distance (section 2).'],
        [mono('distance_gt_height'), 'The distance is larger than the install height. Check the install height '
                                     'and that the sensor points at the liquid.'],
        [mono('sensor_timeout'), 'No echo: something is in the beam, the liquid is closer than 10 cm, or the '
                                 'sensor head is unplugged.'],
        ['Test: certificate rejected', 'The message says why: not signed by your CA, the name or IP does not match '
                                       '(use the name in the certificate), or it has expired.'],
        ['Test: broker refused', 'Wrong user or password, or not authorised on the broker.'],
        ['Red light flashes 3×', 'The last send or reading failed. Open setup and press Test.'],
        ['Restarts by itself on USB', 'A watchdog restarts it if the USB-mode loop or the setup page is stuck '
                                      'for 3 minutes. It reconnects on its own.'],
        ['Values look stuck on battery', 'This is normal: it only sends on change or every heartbeat (6 h).'],
    ], [48 * mm, FULL_W - 48 * mm], first_bold=True))
    st.append(Spacer(1, 10))
    st += callout('Still stuck? The debug log on pad 7 (115200 baud) shows every reading and why the sensor did or '
                  'didn\'t send. Passwords and keys are never printed. Wiring is in the README.', 'info')
    return st, parts


def build():
    pages = {}
    for _ in range(2):                      # pass 1 finds the section pages for the contents list
        doc = Doc(OUT if _ else io.BytesIO(), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                  topMargin=20 * mm, bottomMargin=18 * mm, title='ULS-03GW tank level sensor: user manual',
                  author='ULS-03GW clean firmware', subject='User manual, firmware %s' % FW)
        st, parts = story(pages)
        doc.build(st, onFirstPage=cover_page, onLaterPages=later_page)
        pages = doc.pages_of
        for p in parts:
            os.remove(p)
    os.remove(os.path.join(HERE, '_scene.png'))
    print('wrote', OUT, pages)


if __name__ == '__main__':
    build()
