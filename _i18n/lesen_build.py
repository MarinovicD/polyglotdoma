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
GDEF = tt['GDEF'].table.GlyphClassDef.classDefs
CMAP = tt.getBestCmap()
HAMZA_G = {CMAP[c] for c in (0x0654, 0x0655) if c in CMAP}
S = 0.25
# keine gestapelten Ligaturen (z. B. نخ, بج übereinander) – für Anfänger jeder Buchstabe in seiner Grundform (Wunsch des Gründers);
# Lām-Alif (rlig) bleibt
# Die Lām-Alif-Ligatur steckt in dieser Schrift in `calt` – deshalb `calt` nur an den Stellen ل + (Zeichen) + Alif einschalten
LAM_ALIF = re.compile('ل[\u064B-\u065F\u0670\u06E1]*[اأإآٱ]')
def feats(text):
    r = [(m.start(), m.end(), True) for m in LAM_ALIF.finditer(text)]
    return {'liga': False, 'calt': r or False}

# Zeichen → Gruppe für die Auswahl
SIGN = {'َ': 'fatha', 'ِ': 'kasra', 'ُ': 'damma', 'ۡ': 'sukun', 'ْ': 'sukun', 'ّ': 'shadda',
        'ً': 'tanwin', 'ٌ': 'tanwin', 'ٍ': 'tanwin', 'ٖ': 'tanwin', 'ٗ': 'tanwin', 'ٞ': 'tanwin',
        'ٔ': 'hamza', 'ٕ': 'hamza', 'ء': 'hamza', 'ٱ': 'wasl', 'ٓ': 'madda', 'ٰ': 'alif'}
COLOR_V = set(SIGN) - {'ء', 'ٔ', 'ٕ', 'ٱ'}   # Hamza und Waṣl gehören zum Buchstaben
BASE = {'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ؤ': 'و', 'ئ': None, 'ء': None}
DARK = set('خصضغطقظ')

HEAVY = set('خصضغطقظ')
CL = re.compile('[^\u064B-\u065F\u0670\u06E1][\u064B-\u065F\u0670\u06E1]*')
def vowel(marks):
    if set(marks) & {'\u064E', '\u064F', '\u064B', '\u064C', '\u0657', '\u065E'}: return 'a'   # Fatḥa/Ḍamma (auch Tanwīn)
    if set(marks) & {'\u0650', '\u064D', '\u0656'}: return 'i'
    if '\u0670' in marks: return 'a'
    return None
def heavy_r(text):
    """Stellen der Rāʾ, die nach Tajwīd (Ḥafṣ) dunkel gesprochen werden"""
    cls = [(m.start(), m.group(0)[0], m.group(0)[1:]) for m in CL.finditer(text)]
    out = set()
    for k, (pos, b, mk) in enumerate(cls):
        if b != 'ر': continue
        v = vowel(mk)
        if v: (out.add(pos) if v == 'a' else None); continue
        # Rāʾ mit Sukūn: nach dem Vokal davor
        j = k - 1
        while j >= 0:
            pb, pm = cls[j][1], cls[j][2]
            if pb == '\u0671': out.add(pos); break            # Kasra nur durch Hamzat al-waṣl -> dunkel
            pv = vowel(pm)
            if pv == 'a': out.add(pos); break
            if pv == 'i':
                nxt = cls[k + 1][1] if k + 1 < len(cls) else ''
                if nxt in HEAVY: out.add(pos)                 # dunkler Buchstabe folgt im selben Wort
                break
            if pb in 'اى' and not pm: out.add(pos); break   # langes ā davor
            if pb == 'و' and not pm and j > 0 and vowel(cls[j - 1][2]) == 'a' and '\u064F' in cls[j - 1][2]: out.add(pos); break
            if pb == 'ي' and not pm: break                    # langes ī davor -> hell
            j -= 1
    return out

def shape(text, heavy=frozenset()):
    b = hb.Buffer(); b.add_str(text); b.guess_segment_properties()
    b.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
    hb.shape(font, b, feats(text))
    marks = sum(1 for c in text if c in COLOR_V)
    if sum(2 if order[i.codepoint].startswith('afii57457_') else 1 for i in b.glyph_infos if GDEF.get(order[i.codepoint]) == 3) < marks:
        # die Schrift hat ein Zeichen in den Buchstaben eingebaut (z. B. رۡ) – dann ohne Kontextformen setzen
        b = hb.Buffer(); b.add_str(text); b.guess_segment_properties()
        b.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
        hb.shape(font, b, {'calt': False})
    x = 0; out = []
    for inf, pos in zip(b.glyph_infos, b.glyph_positions):
        ch = text[inf.cluster]; g = order[inf.codepoint]
        if GDEF.get(g) == 3: cls = 'n' if g in HAMZA_G else 'v'      # Zeichen nach Glyphenart, nicht nach Cluster
        else: cls = 'd' if (ch in DARK or inf.cluster in heavy) else 'n'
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

DAGGER = CMAP.get(0x0670)
def gbox(g, x, y):
    bp = BoundsPen(gs); gs[g].draw(TransformPen(bp, (1, 0, 0, 1, x, y))); return bp.bounds

def lift_dagger(gl, always=True):
    """Einzeln gesetzt legt die Schrift das kleine Alif in die Fatḥa – dann darüber anheben"""
    gl = list(gl)
    for k, (g, x, y, c) in enumerate(gl):
        if g != DAGGER: continue
        db = gbox(g, x, y)
        for j, (g2, x2, y2, c2) in enumerate(gl):
            if j == k or GDEF.get(g2) != 3 or g2 == DAGGER: continue
            ob = gbox(g2, x2, y2)
            hit = ob and db and ob[0] < db[2] and db[0] < ob[2] and ob[1] < db[3] and db[1] < ob[3]
            if ob and db and ob[1] > 0 and (always or hit):   # einzeln: immer mittig über das obere Zeichen; im Wort nur bei Überschneidung
                gl[k] = (g, x2 + ((ob[0] + ob[2]) / 2 - x2) - (db[0] + db[2]) / 2 + x, y + (ob[3] - db[1]) + 60, c)
    return gl

YEH_ISO, YEH_DOTLESS = CMAP.get(0x064A), 'afii57449'
def dot_yeh(gl):
    """Einzeln gesetztes Yāʾ ist im Mushaf punktlos – in der getrennten Ansicht mit zwei Punkten (Wunsch des Gründers);
    Zeichen unter dem Buchstaben (Kasra) rutschen dafür nach unten"""
    out = []
    for g, x, y, c in gl:
        if g == YEH_ISO:
            out += [(YEH_DOTLESS, x, y, c), ('d2', x + 450, y - 600, c)]
        else:
            out.append((g, x, y, c))
    if len(out) != len(gl):
        out = [(g, x, y - 330, c) if GDEF.get(g) == 3 and gbox(g, x, y) and gbox(g, x, y)[3] < 100 else (g, x, y, c) for g, x, y, c in out]
    return out

def glyph(text, heavy=frozenset(), single=False):
    gl = shape(text, heavy)
    gl = dot_yeh(lift_dagger(gl)) if single else lift_dagger(gl, False)
    p, b = paths(gl); track(b)
    return {'x': [round(b[0]), round(b[2])], 'y': [round(b[1]), round(b[3])], 'p': p}

# Kacheln der Auswahl, ebenfalls in der Mushaf-Schrift (zuerst, damit ihre Glyphen in der ersten Datei liegen)
CHIPS = {g: glyph(g) for g in 'ابتثجحخدذرزسشصضطظعغفقكلمنهويةى'}
for k, s_ in {'fatha': 'بَ', 'kasra': 'بِ', 'damma': 'بُ', 'sukun': 'بۡ', 'shadda': 'بّ', 'tanwin': 'بٞ', 'hamza': 'ء', 'wasl': 'ٱ', 'madda': 'آ', 'alif': 'مَٰ', 'madd': 'بَا'}.items():
    CHIPS[k] = glyph(s_, single=True)
# Yāʾ allein ist im Mushaf punktlos – für die Kachel mit Punkten (Wunsch des Gründers): ى + zwei Punkte der Schrift
p_, b_ = paths([('afii57449', 0, 0, 'n'), ('d2', 450, -600, 'n')]); track(b_)
CHIPS['ي'] = {'x': [round(b_[0]), round(b_[2])], 'y': [round(b_[1]), round(b_[3])], 'p': p_}
SIGNS = ['fatha', 'kasra', 'damma', 'sukun', 'shadda', 'tanwin', 'hamza', 'wasl', 'madda', 'alif', 'madd']

def has_madd(a):
    """lange Vokale (Madd): ا nach Fatḥa, و nach Ḍamma, ي nach Kasra (jeweils ohne eigenes Zeichen), ى, kleines Alif, Madda.
    Nicht: stummes Alif nach Fatḥatān (ثَمَنٗا)."""
    cl = CL.findall(a)
    for i, c in enumerate(cl):
        b, m = c[0], c[1:]
        if '\u0670' in m or '\u0653' in m or b == 'آ': return True
        if i == 0 or m: continue
        pm = cl[i - 1][1:]
        if b in 'اى' and '\u064E' in pm and not set(pm) & {'\u064B', '\u0657'}: return True
        if b == 'و' and '\u064F' in pm: return True
        if b == 'ي' and '\u0650' in pm: return True
    return False


def flat(p): return [v for q in p for v in q]
# vom Gründer geprüfte Bedeutungen (nur diese sehen die Schüler): Wort wie im Vers \t Bedeutung
GEPRUEFT = {}
_gp = os.path.join(ROOT, '_i18n/lesen_geprueft.tsv')
if os.path.exists(_gp):
    for l in open(_gp, encoding='utf8'):
        if l.strip() and not l.startswith('#'):
            k_, v_ = l.rstrip('\n').split('\t')[:2]; GEPRUEFT[k_] = v_
words, G, GK = {'k': [], '': []}, [], {}
used, used_s = set(), set()
for line in open(os.path.join(ROOT, '_i18n/lesen_woerter.tsv'), encoding='utf8'):
    if not line.strip() or line.startswith('#'): continue
    a, t, d, ref, kern = line.rstrip('\n').split('\t')
    a0 = a
    ok = 1 if a in GEPRUEFT else 0
    if ok: d = GEPRUEFT[a]
    # Tanwīn einheitlich wie im Anfängerunterricht (Wunsch des Gründers): Ḍammatān als zwei Ḍammas nebeneinander,
    # Fatḥatān/Kasratān übereinander – keine Tajwīd-Varianten
    a = a.replace('\u064C', '\u065E').replace('\u0657', '\u064B').replace('\u0656', '\u064D')
    hr = heavy_r(a)
    w = glyph(a, hr)
    # einzelne Buchstaben: Grundbuchstabe + seine Zeichen; dunkles Rāʾ bekommt eigenen Eintrag
    seps = []
    for m in CL.finditer(a):
        c = m.group(0); key = c + '*' if m.start() in hr else c
        if key not in GK:
            GK[key] = len(G); g = glyph(c, frozenset({0}) if key.endswith('*') else frozenset(), True)
            G.append([c[0], g['x'][0], g['x'][1], flat(g['p'])])
        seps.append(GK[key])
    letters, signs = set(), set()
    for ch in unicodedata.normalize('NFC', a):
        if ch in SIGN: signs.add(SIGN[ch])
        if ch in BASE:
            if BASE[ch]: letters.add(BASE[ch])
            if ch in 'أإؤئء': signs.add('hamza')
            if ch == 'آ': signs.add('madda')
        elif not MARKS.match(ch) and ch not in SIGN:
            letters.add(ch)
    if has_madd(a): signs.add('madd')
    used |= letters; used_s |= signs
    mask = sum(1 << SIGNS.index(x) for x in signs)
    # kompakt: [Wort, Umschrift, Bedeutung, Stelle, Buchstaben, Zeichen-Bitmaske, x0, x1, Glyphen (je 4 Zahlen), getrennte Buchstaben, geprüft, Wort wie in der TSV]
    words[kern].append([a, t, d, ref, ''.join(sorted(letters)), mask, w['x'][0], w['x'][1], flat(w['p']), seps, ok, a0])
    if kern == 'k': n_gly, n_g = len(GLY), len(G)

meta = {'y0': round(Y[0]) - 15, 'y1': round(Y[1]) + 15, 'cy0': min(c['y'][0] for c in CHIPS.values()) - 12, 'cy1': max(c['y'][1] for c in CHIPS.values()) + 12, 'signs': SIGNS}
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'))
for name, data in (('woerter.js', {'meta': meta, 'chips': CHIPS, 'used': sorted(used), 'usedS': sorted(used_s), 'glyphs': GLY[:n_gly], 'letters': G[:n_g], 'words': words['k']}),
                   ('woerter-mehr.js', {'glyphs': GLY[n_gly:], 'g0': n_gly, 'letters': G[n_g:], 'l0': n_g, 'words': words['']})):
    out = os.path.join(ROOT, 'arabisch/lesen', name)
    with open(out, 'w', encoding='utf8') as f:
        f.write('// erzeugt von _i18n/lesen_build.py – nicht von Hand ändern\n')
        f.write(('window.LESEN=' if name == 'woerter.js' else 'window.LESEN_MEHR=') + J(data) + ';\n')
    print(name, len(data['words']), 'Wörter', os.path.getsize(out) // 1024, 'KB')
print(meta, 'Buchstaben:', ''.join(sorted(used)), 'Zeichen:', sorted(used_s))
