#!/usr/bin/env python3
# Erzeugt arabisch/lesen/woerter.js aus _i18n/lesen_woerter.tsv (die wiederum von _i18n/lesen_koran.py kommt).
# Braucht: pip install --break-system-packages uharfbuzz fonttools
# Schrift: KFGQPC HAFS Uthmanic Script (Medina-Mushaf), _i18n/fonts/ – Lizenz liegt daneben.
# Alles wird als Vektorgrafik gezeichnet, damit Safari Zeichen und Farben nicht verschiebt.
# Farben je Glyphe: n = Buchstabe, d = dunkler (emphatischer) Buchstabe, v = Vokal- und Lesezeichen
import io, json, os, re, unicodedata
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, '_i18n/fonts/UthmanicHafs1Ver18.ttf')
raw = open(FONT, 'rb').read()
tt = TTFont(io.BytesIO(raw)); gs = tt.getGlyphSet(); order = tt.getGlyphOrder()
font = hb.Font(hb.Face(raw))
S = 0.25

# Zeichen → Gruppe für die Auswahl
SIGN = {'َ': 'fatha', 'ِ': 'kasra', 'ُ': 'damma', 'ۡ': 'sukun', 'ْ': 'sukun', 'ّ': 'shadda',
        'ً': 'tanwin', 'ٌ': 'tanwin', 'ٍ': 'tanwin', 'ٖ': 'tanwin', 'ٗ': 'tanwin', 'ٞ': 'tanwin',
        'ٔ': 'hamza', 'ٕ': 'hamza', 'ء': 'hamza', 'ٱ': 'wasl', 'ٓ': 'madda', 'ٰ': 'alif'}
COLOR_V = set(SIGN) - {'ء', 'ٔ', 'ٕ', 'ٱ'}   # Hamza und Waṣl gehören zum Buchstaben
BASE = {'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ؤ': 'و', 'ئ': None, 'ء': None}
DARK = set('خصضغطقظ')

def shape(text):
    b = hb.Buffer(); b.add_str(text); b.guess_segment_properties()
    b.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
    hb.shape(font, b, {})
    x = 0; out = []
    for inf, pos in zip(b.glyph_infos, b.glyph_positions):
        ch = text[inf.cluster]
        cls = 'v' if ch in COLOR_V else ('d' if ch in DARK else 'n')
        out.append((order[inf.codepoint], x + pos.x_offset, pos.y_offset, cls))
        x += pos.x_advance
    return out

GLY, GIDX = [], {}
def gid(g):
    if g not in GIDX:
        pen = SVGPathPen(gs, ntos=lambda v: str(round(v)))
        gs[g].draw(TransformPen(pen, (S, 0, 0, -S, 0, 0)))
        GIDX[g] = len(GLY); GLY.append(pen.getCommands())
    return GIDX[g]

def paths(glyphs):
    """Liste [Glyphe, x, y, Farbe] – die Umrisse stehen nur einmal in GLY"""
    bp = BoundsPen(gs); out = []
    for g, x, y, cls in glyphs:
        gs[g].draw(TransformPen(bp, (S, 0, 0, -S, x * S, -y * S)))
        out.append([gid(g), round(x * S), round(-y * S), 'ndv'.index(cls)])
    return out, bp.bounds or (0, 0, 0, 0)

def fold(t):
    t = t.replace('ʿ', '').replace('ʾ', '').replace('-', '')
    return ''.join(c for c in unicodedata.normalize('NFD', t) if c.isascii() and c.isalpha())

MARKS = re.compile('[ً-ٰٟۡ]')
Y = [0, 0]
def track(b):
    Y[0] = min(Y[0], b[1]); Y[1] = max(Y[1], b[3])

def glyph(text):
    p, b = paths(shape(text)); track(b)
    return {'x': [round(b[0]), round(b[2])], 'y': [round(b[1]), round(b[3])], 'p': p}

words, ids, G = [], set(), {}
for line in open(os.path.join(ROOT, '_i18n/lesen_woerter.tsv'), encoding='utf8'):
    if not line.strip() or line.startswith('#'): continue
    a, t, d, ref = line.rstrip('\n').split('\t')
    w = glyph(a)
    # einzelne Buchstaben: Grundbuchstabe + seine Zeichen
    seps = re.findall('[^ً-ٰٟۡ][ً-ٰٟۡ]*', a)
    for c in seps:
        if c not in G: G[c] = glyph(c)
    letters, signs = set(), set()
    for ch in unicodedata.normalize('NFC', a):
        if ch in SIGN: signs.add(SIGN[ch])
        if ch in BASE:
            if BASE[ch]: letters.add(BASE[ch])
            if ch in 'أإؤئء': signs.add('hamza')
            if ch == 'آ': signs.add('madda')
        elif not MARKS.match(ch) and ch not in SIGN:
            letters.add(ch)
    i = fold(t); n = 2
    while i in ids: i = fold(t) + str(n); n += 1
    ids.add(i)
    words.append({'id': i, 'a': a, 't': t, 'd': d, 'r': ref, 'set': sorted(letters), 'sg': sorted(signs), 'x': w['x'], 'p': w['p'], 'sep': seps})

# Kacheln der Auswahl, ebenfalls in der Mushaf-Schrift
CHIPS = {g: glyph(g) for g in 'ابتثجحخدذرزسشصضطظعغفقكلمنهويةى'}
for k, s in {'fatha': 'بَ', 'kasra': 'بِ', 'damma': 'بُ', 'sukun': 'بۡ', 'shadda': 'بّ', 'tanwin': 'بٌ', 'hamza': 'ء', 'wasl': 'ٱ', 'madda': 'آ', 'alif': 'لَٰ'}.items():
    CHIPS[k] = glyph(s)
# Yāʾ allein ist im Mushaf punktlos – für die Kachel mit Punkten (Wunsch des Gründers): ى + zwei Punkte der Schrift
p_, b_ = paths([('afii57449', 0, 0, 'n'), ('d2', 450, -600, 'n')]); track(b_)
CHIPS['ي'] = {'x': [round(b_[0]), round(b_[2])], 'y': [round(b_[1]), round(b_[3])], 'p': p_}
used = {c for w in words for c in w['set']}
used_s = {c for w in words for c in w['sg']}
meta = {'y0': round(Y[0]) - 15, 'y1': round(Y[1]) + 15, 'cy0': min(c['y'][0] for c in CHIPS.values()) - 12, 'cy1': max(c['y'][1] for c in CHIPS.values()) + 12}
out = os.path.join(ROOT, 'arabisch/lesen/woerter.js')
with open(out, 'w', encoding='utf8') as f:
    f.write('// erzeugt von _i18n/lesen_build.py – nicht von Hand ändern\n')
    f.write('window.LESEN=' + json.dumps({'meta': meta, 'glyphs': GLY, 'words': words, 'letters': G, 'chips': CHIPS, 'used': sorted(used), 'usedS': sorted(used_s)}, ensure_ascii=False, separators=(',', ':')) + ';\n')
print(len(words), 'Wörter', meta, os.path.getsize(out) // 1024, 'KB; Buchstaben:', ''.join(sorted(used)))
