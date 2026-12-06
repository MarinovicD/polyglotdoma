#!/usr/bin/env python3
# Erzeugt arabisch/lesen/woerter.js aus _i18n/lesen_woerter.tsv
# Braucht: pip install --break-system-packages uharfbuzz fonttools brotli
# Jedes Wort als Vektorgrafik aus Markazi Text (wght 500), damit Safari Vokalzeichen und Farben nicht verschiebt.
# Farben je Glyphe: n = normaler Buchstabe, d = dunkler (emphatischer) Buchstabe, v = Vokalzeichen
import io, json, os, unicodedata
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tt = instantiateVariableFont(TTFont(os.path.join(ROOT, 'assets/fonts/markazi-text-arabic-wght-normal.woff2')), {'wght': 500})
tt.flavor = None
buf = io.BytesIO(); tt.save(buf); raw = buf.getvalue()
tt = TTFont(io.BytesIO(raw)); gs = tt.getGlyphSet(); order = tt.getGlyphOrder()
font = hb.Font(hb.Face(raw))
MARKS = set(chr(c) for c in range(0x064B, 0x0653)) | {'ٰ'}
DARK = set('خصضغطقظ')
NAMES = {}

def shape(text):
    b = hb.Buffer(); b.add_str(text); b.guess_segment_properties()
    b.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
    hb.shape(font, b, {})
    x = 0; out = []
    for inf, pos in zip(b.glyph_infos, b.glyph_positions):
        ch = text[inf.cluster]
        cls = 'v' if ch in MARKS else ('d' if ch in DARK else 'n')
        out.append((order[inf.codepoint], x + pos.x_offset, pos.y_offset, cls))
        x += pos.x_advance
    return out, x

def paths(glyphs):
    pens = {k: SVGPathPen(gs, ntos=lambda v: str(round(v))) for k in 'ndv'}
    bp = BoundsPen(gs)
    for g, x, y, cls in glyphs:
        t = (1, 0, 0, -1, x, -y)
        gs[g].draw(TransformPen(pens[cls], t)); gs[g].draw(TransformPen(bp, t))
    return {k: p.getCommands() for k, p in pens.items() if p.getCommands()}, bp.bounds

def fold(t):
    t = t.replace('ʿ', '').replace('ʾ', '')
    return ''.join(c for c in unicodedata.normalize('NFD', t) if c.isascii() and c.isalpha())

words, ids, top, bot, G = [], set(), 0, 0, {}
for line in open(os.path.join(ROOT, '_i18n/lesen_woerter.tsv'), encoding='utf8'):
    if not line.strip() or line.startswith('#'): continue
    a, t, d, ref = line.rstrip('\n').split('\t')
    gl, adv = shape(a); p, bb = paths(gl)
    top, bot = max(top, bb[3]), min(bot, bb[1])
    seps = []
    base = ''
    for ch in a:
        if ch in MARKS: base += ch
        else:
            if base: seps.append(base)
            base = ch
    seps.append(base)
    for c in seps:
        if c in G: continue
        g2, adv2 = shape(c); p2, b2 = paths(g2)
        top, bot = max(top, b2[3]), min(bot, b2[1])
        G[c] = {'x': [round(b2[0]), round(b2[2])], 'p': p2}
    i = fold(t); n = 2
    while i in ids: i = fold(t) + str(n); n += 1
    ids.add(i)
    letters = sorted({c for c in a if c not in MARKS})
    words.append({'id': i, 'a': a, 't': t, 'd': d, 'r': ref, 'set': letters, 'x': [round(bb[0]), round(bb[2])], 'p': p, 'sep': seps})
meta = {'y0': round(bot) - 40, 'y1': round(top) + 40}
with open(os.path.join(ROOT, 'arabisch/lesen/woerter.js'), 'w', encoding='utf8') as f:
    f.write('// erzeugt von _i18n/lesen_build.py – nicht von Hand ändern\n')
    f.write('window.LESEN=' + json.dumps({'meta': meta, 'words': words, 'letters': G}, ensure_ascii=False, separators=(',', ':')) + ';\n')
print(len(words), 'Wörter', meta, os.path.getsize(os.path.join(ROOT, 'arabisch/lesen/woerter.js')) // 1024, 'KB')
