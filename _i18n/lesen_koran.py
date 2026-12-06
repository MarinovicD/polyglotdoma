#!/usr/bin/env python3
"""Sucht für jedes Wort aus _i18n/lesen_kandidaten.tsv eine Stelle im Koran und übernimmt das Wort
genau so, wie es dort steht (Mushaf-Schreibweise, mit Endung), ohne vorangestellte و ف ب ك ل.
Schreibt _i18n/lesen_woerter.tsv (Wort im Vers · DMG-Umschrift · Bedeutung · Sure:Vers).
Korantext: npm-Paket quran-json (Text in KFGQPC-Hafs-Kodierung):
  cd /tmp && npm pack quran-json && tar xzf quran-json-*.tgz   ->  /tmp/package/dist/quran.json
"""
import json, re, sys, os, unicodedata as u
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QJ = sys.argv[1] if len(sys.argv) > 1 else '/tmp/package/dist/quran.json'
Q = json.load(open(QJ, encoding='utf8'))

FATHA, DAMMA, KASRA, SHADDA = 'َ', 'ُ', 'ِ', 'ّ'
SUKUN = {'ۡ', 'ْ'}
TAN_A, TAN_U, TAN_I = {'ً', 'ٗ'}, {'ٌ', 'ٞ'}, {'ٍ', 'ٖ'}
HAMZA_M = {'ٔ', 'ٕ'}
MADDA, SMALL_ALIF, WASL = 'ٓ', 'ٰ', 'ٱ'
OK_MARKS = {FATHA, DAMMA, KASRA, SHADDA, MADDA, SMALL_ALIF} | SUKUN | TAN_A | TAN_U | TAN_I | HAMZA_M
LETTERS = set('ءابتثجحخدذرزسشصضطظعغفقكلمنهويةى') | {WASL}

def norm(s):
    s = s.replace(WASL, 'ا').replace(SMALL_ALIF, 'ا').replace('ۡ', 'ْ')
    s = s.replace('ٗ', 'ً').replace('ٞ', 'ٌ').replace('ٖ', 'ٍ')
    s = re.sub('[ۖ-ۭ]', '', s)
    return u.normalize('NFD', s)

M = '[ً-ْٕٔ]'
V = '[َِْ]*'
PRE = '(?P<pre>(?:[\u0648\u0641]' + V + ')?(?:(?:[\u0628\u0643\u0644]' + V + ')?(?P<art>\u0627\u0644' + V + '))?)'
def pats(word):
    w = u.normalize('NFD', word)
    cl = re.findall('[^ً-ٰٟ]' + '[ً-ٟ]*', w); out = []
    for final in [cl[-1][0]] + (['ت'] if cl[-1][0] == 'ة' else []):
        parts = []
        for i, c in enumerate(cl[:-1]):
            e = re.escape(c).replace('ْ', 'ْ?')
            if i == 0 and SHADDA not in c: e += SHADDA + '?'
            parts.append(e + MADDA + '?')
        out.append(re.compile('^' + PRE + ''.join(parts) + re.escape(final) + '(?P<end>' + M + '*)' + MADDA + '?(?P<suf>ا?)$'))
    return out

toks = [(t, norm(t), f"{c['id']}:{v['id']}") for c in Q for v in c['verses'] for t in v['text'].split()]

def strip_prefix(orig, n):
    """entfernt n Grundbuchstaben (mit ihren Zeichen) am Anfang"""
    cl = re.findall('.[ً-ٰٟۖ-ۭ]*', orig)
    return ''.join(cl[n:])

# ---------- DMG-Umschrift aus dem vokalisierten Wort ----------
CONS = {'ب':'b','ت':'t','ث':'ṯ','ج':'ǧ','ح':'ḥ','خ':'ḫ','د':'d','ذ':'ḏ','ر':'r','ز':'z','س':'s','ش':'š','ص':'ṣ','ض':'ḍ','ط':'ṭ','ظ':'ẓ','ع':'ʿ','غ':'ġ','ف':'f','ق':'q','ك':'k','ل':'l','م':'m','ن':'n','ه':'h','و':'w','ي':'y','ء':'ʾ','ة':'t'}
SUN = set('تثدذرزسشصضطظلن')
def dmg(word):
    s = u.normalize('NFD', word)
    cl = [(c[0], set(c[1:])) for c in re.findall('[^ً-ٰٟ]' + '[ً-ٰٟ]*', s)]
    out = []; i = 0
    if cl and cl[0][0] == WASL:
        if len(cl) > 1 and cl[1][0] == 'ل':
            nxt = cl[2] if len(cl) > 2 else None
            if nxt and nxt[0] in SUN and SHADDA in nxt[1] and not (cl[1][1] & SUKUN):
                out.append('a' + CONS[nxt[0]] + '-'); i = 2; cl[2] = (nxt[0], nxt[1] - {SHADDA})
            else:
                out.append('al-'); i = 2
        else:
            out.append('i'); i = 1
    prev_v = None
    while i < len(cl):
        b, m = cl[i]; nb = cl[i + 1] if i + 1 < len(cl) else (None, set())
        hamza = bool(m & HAMZA_M)
        if b == 'ا' and not hamza:
            if prev_v == 'a' and out and out[-1].endswith('a'): out[-1] = out[-1][:-1] + 'ā'; prev_v = 'ā'
            # sonst stummes Alif (z. B. nach Tanwīn)
            i += 1; continue
        if b == 'ى':
            if prev_v == 'a' and out and out[-1].endswith('a'): out[-1] = out[-1][:-1] + 'ā'; prev_v = 'ā'
            i += 1; continue
        if b in 'وي' and not hamza and not (m - {MADDA}) and prev_v in ('u' if b == 'و' else 'i',):
            out[-1] = out[-1][:-1] + ('ū' if b == 'و' else 'ī'); prev_v = 'long'; i += 1; continue
        c = 'ʾ' if (hamza or b == 'ء') else CONS.get(b, '')
        if b == 'ا' and hamza: c = 'ʾ'
        if b == 'ئ': c = 'ʾ'
        if SHADDA in m:
            if b in 'وي' and prev_v in ('a', 'i', 'u'):
                if prev_v == 'a': out.append('i' if b == 'ي' else 'u')
                elif out: out[-1] = out[-1][:-1] + ('ī' if prev_v == 'i' else 'ū')
            elif out: c = c + c
        if not out and c == 'ʾ': c = ''   # Hamza am Wortanfang schreibt die DMG nicht
        vowel = ''
        if FATHA in m: vowel = 'a'
        elif KASRA in m: vowel = 'i'
        elif DAMMA in m: vowel = 'u'
        if m & TAN_A: vowel = 'an'
        elif m & TAN_U: vowel = 'un'
        elif m & TAN_I: vowel = 'in'
        if SMALL_ALIF in m: vowel = 'ā'
        out.append(c + vowel); prev_v = vowel[:1] if vowel and len(vowel) == 1 else ('ā' if vowel == 'ā' else None)
        i += 1
    r = ''.join(out)
    r = re.sub('([ai])(y)(?![aiuāīū])', lambda x: x.group(1) + 'i' if x.group(1) == 'a' else x.group(0), r)  # ay -> ai
    r = re.sub('aw(?![aiuāīū])', 'au', r)
    return r

ART_FORM = {'Suchender': 'Suchende', 'Blick, Sehen': 'Blick', 'Fisch, Wal': 'Fisch'}
ART = {'m': 'der', 'f': 'die', 'n': 'das', 'pl': 'die'}
rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(ROOT, '_i18n/lesen_kandidaten.tsv'), encoding='utf8') if l.strip() and not l.startswith('#')]
res, fehlt = [], []
for lemma, mean, gen in rows:
    best = None
    for orig, tok, ref in toks:
        for p in pats(lemma):
            m = p.match(tok)
            if not m: continue
            pre = re.sub(M, '', m['pre']); art = bool(m['art'])
            tan = bool(re.search('[ً-ٍ]', m['end']))
            if m['suf'] and not tan: continue
            if art and gen == 'a': continue
            n_pre = len(pre) - (2 if art else 0)
            disp = strip_prefix(orig, n_pre)
            disp = re.sub('[\u06D6-\u06DC\u06DE\u06E9]', '', disp)
            disp = disp.replace(MADDA, '')   # Madda als Tajwīd-Verlängerung (z. B. مَآءٗ) – für Leseanfänger weglassen (Wunsch des Gründers)
            bad = {ch for ch in u.normalize('NFD', disp) if 0x064B <= ord(ch) <= 0x06ED and ch not in OK_MARKS and ch != WASL}
            if bad: continue
            first = re.match('.[\u064B-\u065F\u0670]*', u.normalize('NFD', disp)).group(0)
            sc = (0 if tan else 1 if art else 2) + (0.5 if n_pre else 0) + (3 if (not art and SHADDA in first) else 0)
            if best is None or sc < best[0]: best = (sc, disp, ref, art)
    if not best: fehlt.append(lemma); continue
    sc, disp, ref, art = best
    if not art:  # Shadda am Wortanfang kommt nur vom vorigen Wort (Idġām) – für das einzelne Wort weglassen
        nf = u.normalize('NFD', disp); k = re.match('.[\u064B-\u065F\u0670]*', nf).group(0)
        disp = u.normalize('NFC', k.replace(SHADDA, '') + nf[len(k):]) if SHADDA in k else disp
    d = (ART[gen] + ' ' + ART_FORM.get(mean, mean.split(',')[0])) if art else mean
    res.append((disp, dmg(disp), d, ref))
with open(os.path.join(ROOT, '_i18n/lesen_woerter.tsv'), 'w', encoding='utf8') as f:
    f.write('# Wort wie im Vers\tDMG-Umschrift\tBedeutung\tSure:Vers – erzeugt von _i18n/lesen_koran.py, nicht von Hand ändern\n')
    for r in res: f.write('\t'.join(r) + '\n')
print(len(res), 'Wörter; ohne passende Stelle:', ' '.join(fehlt))
