#!/usr/bin/env python3
"""Ergänzt Instrument Serif (kursiv) und Bricolage Grotesque um die Zeichen der DMG-Umschrift, die ihnen fehlen
(ḥ ṣ ḍ ṭ ẓ ḫ ṯ ḏ ǧ ʿ ʾ und Großbuchstaben). Die neuen Zeichen werden aus den Formen derselben Schrift
zusammengesetzt (Grundbuchstabe + Punkt/Strich/Bogen/Hatschek der Schrift), damit sie im Schriftbild nicht herausstechen.
Ergebnis: assets/fonts/instrument-serif-dmg-400-italic.woff2 und assets/fonts/bricolage-grotesque-dmg.woff2
(SIL OFL 1.1 wie die Ausgangsschriften; keine reservierten Namen). Einbindung per @font-face mit unicode-range.
Braucht: pip install --break-system-packages fonttools brotli skia-pathops
"""
import math, os
import pathops
from fontTools.ttLib import TTFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = lambda n: os.path.join(ROOT, 'assets/fonts', n)

# Zeichen: (Grundbuchstabe, Akzent, Lage)  Lage: below/above
PLAN = {
    'ḥ': ('h', 'dot', 'below'), 'ṣ': ('s', 'dot', 'below'), 'ḍ': ('d', 'dot', 'below'), 'ṭ': ('t', 'dot', 'below'), 'ẓ': ('z', 'dot', 'below'),
    'ḫ': ('h', 'breve', 'below'), 'ṯ': ('t', 'macron', 'below'), 'ḏ': ('d', 'macron', 'below'), 'ǧ': ('g', 'caron', 'above'),
    'Ḥ': ('H', 'dot', 'below'), 'Ṣ': ('S', 'dot', 'below'), 'Ḍ': ('D', 'dot', 'below'), 'Ṭ': ('T', 'dot', 'below'), 'Ẓ': ('Z', 'dot', 'below'),
    'Ḫ': ('H', 'breve', 'below'), 'Ṯ': ('T', 'macron', 'below'), 'Ḏ': ('D', 'macron', 'below'), 'Ǧ': ('G', 'caron', 'above'),
}

def load(files, inst=None):
    """mehrere Teildateien einer Schrift -> {Glyphenname: Pfad (pathops), Breite}"""
    fonts = []
    for fn in files:
        f = TTFont(F(fn))
        if inst and 'fvar' in f: f = instantiateVariableFont(f, inst)
        fonts.append(f)
    return fonts

def path_of(fonts, name=None, char=None):
    for f in fonts:
        gs = f.getGlyphSet(); cmap = f.getBestCmap()
        n = cmap.get(ord(char)) if char else name
        if n and n in gs:
            rp = DecomposingRecordingPen(gs); gs[n].draw(rp)
            p = pathops.Path(); pen = p.getPen(); rp.replay(pen)
            return p, f['hmtx'][n][0]
    return None, None

def mark(fonts, kind):
    names = {'dot': ['uni0307', 'dotaccent'], 'breve': ['uni0306', 'breve'], 'macron': ['uni0304', 'macron'], 'caron': ['uni030C', 'caron'], 'ring': ['uni030A', 'ring']}[kind]
    for n in names:
        p, _ = path_of(fonts, name=n)
        if p is not None and len(list(p.segments)) > 0: return p
    if kind == 'caron':   # aus š minus s gewinnen
        a, _ = path_of(fonts, char='š'); b, _ = path_of(fonts, char='s')
        return pathops.op(a, b, pathops.PathOp.DIFFERENCE)
    raise SystemExit('Akzent fehlt: ' + kind)

def moved(p, dx, dy, s=1.0):
    out = pathops.Path(); pen = TransformPen(out.getPen(), (s, 0, 0, s, dx, dy)); p.draw(pen); return out

def build(files, out_name, family, inst=None, below_gap=70):
    fonts = load(files, inst)
    f0 = fonts[0]
    slant = math.tan(math.radians(-f0['post'].italicAngle))
    xh = f0['OS/2'].sxHeight or 500; cap = f0['OS/2'].sCapHeight or 700
    glyphs, adv, cmap = {}, {}, {}
    def add(ch, p, w):
        n = 'uni%04X' % ord(ch)
        tp = TTGlyphPen(None); p.draw(tp); glyphs[n] = tp.glyph(); adv[n] = w; cmap[ord(ch)] = n
    for ch, (base, kind, where) in PLAN.items():
        bp, w = path_of(fonts, char=base)
        b = bp.bounds; m = mark(fonts, kind); mb = m.bounds
        cx = (b[0] + b[2]) / 2; ymid = (b[1] + b[3]) / 2
        mw, mh = mb[2] - mb[0], mb[3] - mb[1]
        if where == 'below':
            # Mitte des Buchstabens an der Grundlinie (Streifen 0–120), damit der Punkt mittig unter dem Fuß sitzt
            band = pathops.Path(); pn = band.getPen()
            pn.moveTo((b[0] - 50, -5)); pn.lineTo((b[2] + 50, -5)); pn.lineTo((b[2] + 50, 120)); pn.lineTo((b[0] - 50, 120)); pn.closePath()
            fb_ = pathops.op(bp, band, pathops.PathOp.INTERSECTION).bounds
            ty = -below_gap - mh                      # Oberkante des Akzents unter der Grundlinie
            mx = (fb_[0] + fb_[2]) / 2 + slant * ((ty + mh / 2) - 57)   # Kursive: unten weiter links
        else:
            top = cap if base.isupper() else xh
            ty = top + 60 + (40 if base.isupper() else 0)
            mx = cx + slant * ((ty + mh / 2) - ymid)
        mm = moved(m, mx - (mb[0] + mb[2]) / 2, ty - mb[1])
        add(ch, pathops.op(bp, mm, pathops.PathOp.UNION), w)
    # ʿ (ʿAin) und ʾ (Hamza): linke bzw. rechte Hälfte des Rings, hochgestellt
    ring = mark(fonts, 'ring'); rb = ring.bounds; rcx = (rb[0] + rb[2]) / 2
    s = 1.15
    for ch, keep_left in (('ʿ', True), ('ʾ', False)):
        rect = pathops.Path(); pen = rect.getPen()
        x0, x1 = (rb[0] - 10, rcx) if keep_left else (rcx, rb[2] + 10)
        pen.moveTo((x0, rb[1] - 10)); pen.lineTo((x1, rb[1] - 10)); pen.lineTo((x1, rb[3] + 10)); pen.lineTo((x0, rb[3] + 10)); pen.closePath()
        half = pathops.op(ring, rect, pathops.PathOp.INTERSECTION)
        hb = half.bounds
        y = xh + 20                                   # Unterkante etwa an der x-Höhe
        half = moved(half, 0, 0, s); hb = half.bounds
        half = moved(half, 40 - hb[0], y - hb[1])
        add(ch, half, round(half.bounds[2] + 40))
    order = ['.notdef'] + sorted(glyphs)
    fb = FontBuilder(f0['head'].unitsPerEm, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    nd = TTGlyphPen(None); glyphs['.notdef'] = nd.glyph(); adv['.notdef'] = 500
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (adv[n], glyphs[n].xMin if hasattr(glyphs[n], 'xMin') and glyphs[n].numberOfContours else 0) for n in order})
    hh = f0['hhea']; fb.setupHorizontalHeader(ascent=hh.ascent, descent=hh.descent)
    fb.setupNameTable({'familyName': family, 'styleName': 'Regular',
                       'copyright': 'Zeichen zusammengesetzt aus ' + family.replace(' DMG', '') + ' – ' + str(f0['name'].getDebugName(0)),
                       'licenseDescription': 'SIL Open Font License 1.1', 'licenseInfoURL': 'https://openfontlicense.org'})
    fb.setupOS2(sTypoAscender=hh.ascent, sTypoDescender=hh.descent, usWinAscent=hh.ascent, usWinDescent=-hh.descent, sxHeight=xh, sCapHeight=cap)
    fb.setupPost(italicAngle=f0['post'].italicAngle)
    fb.font.flavor = 'woff2'
    fb.save(F(out_name))
    print(out_name, os.path.getsize(F(out_name)), 'Bytes,', len(cmap), 'Zeichen')

build(['instrument-serif-latin-400-italic.woff2', 'instrument-serif-latin-ext-400-italic.woff2'], 'instrument-serif-dmg-400-italic.woff2', 'Instrument Serif DMG')
build(['bricolage-grotesque-latin-opsz-normal.woff2', 'bricolage-grotesque-latin-ext-opsz-normal.woff2'], 'bricolage-grotesque-dmg.woff2', 'Bricolage Grotesque DMG',
      inst={'wght': 450, 'opsz': 14})
build(['instrument-serif-latin-400-normal.woff2', 'instrument-serif-latin-ext-400-normal.woff2'], 'instrument-serif-dmg-400-normal.woff2', 'Instrument Serif DMG Upright')
