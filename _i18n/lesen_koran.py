#!/usr/bin/env python3
"""Sucht für jedes Wort aus _i18n/lesen_kandidaten.tsv eine Stelle im Koran und übernimmt das Wort
genau so, wie es dort steht (Mushaf-Schreibweise, mit Endung), ohne vorangestellte و ف ب ك ل.
Schreibt _i18n/lesen_woerter.tsv (Wort im Vers · DMG-Umschrift · Bedeutung · Sure:Vers).
Aufruf: python3 _i18n/lesen_koran.py quran.json [wortfuerwort.json]\nKorantext: npm-Paket quran-json (Text in KFGQPC-Hafs-Kodierung):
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

def strip_madda(t):
    """Tajwīd-Madda (Verlängerung vor Hamza/Sukūn) entfernen; die Madda auf Alif mit Hamza bzw. am Wortanfang
    (ʾā wie in ءَادَم / لِأٓدَمَ) bleibt – sie zeigt einfach ein langes ā"""
    nf = u.normalize('NFD', t); out = []; base = ''; first = True
    for ch in nf:
        if ch == MADDA:
            if base == 'ا' and (has_hamza or first_base): out.append(ch)
            continue
        if not ('\u064B' <= ch <= '\u065F' or ch == SMALL_ALIF):
            first_base = first; first = False; base = ch; has_hamza = False
        elif ch in HAMZA_M: has_hamza = True
        out.append(ch)
    return u.normalize('NFC', ''.join(out))

def add_sukun(t):
    """Wo der Mushaf das Sukūn aus Tajwīd-Gründen weglässt (Nūn vor Iḫfāʾ-Buchstaben, Dāl/Ṭāʾ vor Tāʾ …),
    für Leseanfänger wieder einsetzen (Wunsch des Gründers, 7.12.). Auch am Wortende (مِن vor dem nächsten Wort). Ausnahmen: lange Vokale (ا و ي ى),
    Waṣl und das Lām des Artikels vor Sonnenbuchstaben (nicht gesprochen)."""
    nf = u.normalize('NFD', t)
    cl = re.findall('[^\u064B-\u065F\u0670\u06E1][\u064B-\u065F\u0670\u06E1]*', nf)
    out = []
    for i, c in enumerate(cl):
        if len(c) == 1 and c not in 'اويىٱ' and not (c == 'ل' and i > 0 and cl[i - 1][0] == WASL):
            c += '\u06E1'
        out.append(c)
    return u.normalize('NFC', ''.join(out))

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
        if len(cl) > 1 and cl[1][0] == 'ل' and SHADDA in cl[1][1]:   # ٱلَّذِي: nur ein Lām mit Šadda geschrieben
            out.append('a'); i = 1
        elif len(cl) > 1 and cl[1][0] == 'ل':
            nxt = cl[2] if len(cl) > 2 else None
            if nxt and nxt[0] in SUN and SHADDA in nxt[1] and not (cl[1][1] & SUKUN):
                out.append('al' if nxt[0] == 'ل' else 'a' + CONS[nxt[0]] + '-'); i = 2; cl[2] = (nxt[0], nxt[1] - {SHADDA})
            else:
                out.append('al-'); i = 2
        else:
            out.append('i'); i = 1
    prev_v = None
    while i < len(cl):
        b, m = cl[i]; nb = cl[i + 1] if i + 1 < len(cl) else (None, set())
        hamza = bool(m & HAMZA_M)
        if b == WASL:   # Hamzat al-waṣl im Wort (nach و ف ب ل ك): nicht gesprochen
            if nb[0] == 'ل' and SHADDA in nb[1]: out.append('-'); i += 1; continue
            if nb[0] == 'ل':
                n2 = cl[i + 2] if i + 2 < len(cl) else None
                if n2 and n2[0] in SUN and SHADDA in n2[1] and not (nb[1] & SUKUN):
                    out.append('-l' if n2[0] == 'ل' else '-' + CONS[n2[0]] + '-'); cl[i + 2] = (n2[0], n2[1] - {SHADDA}); i += 2; continue
                out.append('-l-'); i += 2; continue
            out.append('-'); i += 1; continue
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
            if b in 'وي' and prev_v == 'a':
                out.append('i' if b == 'ي' else 'u')                     # aiy / auw
            elif out and ((b == 'ي' and prev_v == 'i') or (b == 'و' and prev_v == 'u')):
                out[-1] = out[-1][:-1] + ('ī' if b == 'ي' else 'ū')      # īy / ūw (DMG)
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
        if b == 'ا' and MADDA in m: vowel = 'ā'   # آ / أٓ = (ʾ)ā
        out.append(c + vowel); prev_v = vowel[:1] if vowel and len(vowel) == 1 else ('ā' if vowel == 'ā' else None)
        i += 1
    r = ''.join(out)
    if 'لله' in re.sub('[\u064B-\u065F\u0670\u06E1]', '', word):   # Allāh
        r = re.sub('(l-?l)ah', r'\1āh', r).replace('al-lāh', 'allāh').replace('-l-lāh', '-llāh')
    r = re.sub('([ai])(y)(?![aiuāīū])', lambda x: x.group(1) + 'i' if x.group(1) == 'a' else x.group(0), r)  # ay -> ai
    r = re.sub('aw(?![aiuāīū])', 'au', r)
    return r

def main():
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
                disp = add_sukun(strip_madda(disp))   # Madda als Tajwīd-Verlängerung (z. B. مَآءٗ) – für Leseanfänger weglassen (Wunsch des Gründers)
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
    res = [r + ('k',) for r in res]          # k = Grundwortschatz (ausgewählte Wörter)
    if len(sys.argv) > 2:
        res += [r + ('',) for r in pool(sys.argv[2], [r[0] for r in res])]
    with open(os.path.join(ROOT, '_i18n/lesen_woerter.tsv'), 'w', encoding='utf8') as f:
        f.write('# Wort wie im Vers\tDMG-Umschrift\tBedeutung\tSure:Vers\tk = Grundwortschatz – erzeugt von _i18n/lesen_koran.py, nicht von Hand ändern\n')
        for r in res: f.write('\t'.join(r) + '\n')
    print(len(res), 'Wörter; ohne passende Stelle:', ' '.join(fehlt))


STOP = {'has', 'have', 'had', 'is', 'are', 'was', 'were', 'will', 'be', 'and', 'then', 'so', 'it', 'he', 'they', 'we', 'you', 'i', 'the', 'of', 'that', 'not', 'to', 'in', 'for', 'with', 'by', 'from', 'on', 'at', 'did', 'do', 'does'}

def pool(wbw_path, have):
    """Alle weiteren Wörter des Korans mit höchstens 4 Buchstaben, Bedeutung aus der Wort-für-Wort-Übersetzung
    von quran.com (npm @kmaslesa/holy-quran-word-by-word-full-data), ins Deutsche übertragen in _i18n/lesen_bedeutungen.tsv"""
    import collections
    d = json.load(open(wbw_path, encoding='utf8'))
    W = collections.defaultdict(dict)
    for pg in d:
        for a in pg['ayahs'] or []:
            for w in a['words']:
                if w['char_type_name'] == 'word': W[w['parentAyahVerseKey']][w['position']] = w['translation']['text']
    DE = {}
    for l in open(os.path.join(ROOT, '_i18n/lesen_bedeutungen.tsv'), encoding='utf8'):
        if l.startswith('#') or not l.strip(): continue
        k, v = l.rstrip('\n').split('\t'); DE[k] = v
    def key(g):
        g = re.sub(r'\([^)]*\)|\[[^\]]*\]', '', g); g = re.sub(r'\s+', ' ', g).strip(' ,;"\'')
        return re.sub(r'^(a|an)\s+', '', g, flags=re.I).lower()
    OKC = OK_MARKS | LETTERS | set('أإؤئ')
    out, seen = [], set(have)
    for c in Q:
        for v in c['verses']:
            ref = f"{c['id']}:{v['id']}"; toks = v['text'].split()
            if len(W[ref]) != len(toks): continue
            for k, t in enumerate(toks):
                t = add_sukun(strip_madda(re.sub('[\u06D6-\u06DC\u06DE\u06E9]', '', t)))
                if not t or any(ch not in OKC for ch in t): continue
                if not re.search('[\u064B-\u0650\u0656\u0657\u065E]', t): continue      # z. B. الم ohne Vokale
                nf = u.normalize('NFD', t); f = re.match('.[\u064B-\u065F\u0670]*', nf).group(0)
                if SHADDA in f and f[0] != WASL: t = u.normalize('NFC', f.replace(SHADDA, '') + nf[len(f):])
                nb = sum(1 for ch in u.normalize('NFC', t) if ch in LETTERS or ch in 'أإؤئ')
                if nb < 2 or nb > 4 or t in seen: continue
                en = W[ref][k + 1]; kk = key(en); de = DE.get(kk)
                if not de: continue
                if kk in STOP: continue      # nur ein Hilfswort der englischen Übersetzung – unbrauchbar
                tr = dmg(t)
                # DMG: angehängte Partikel mit Bindestrich (wa-, fa-, li-, bi-, ka-)
                if re.match('^(and|then|so) ', kk) and tr[:2] in ('wa', 'fa') and len(tr) > 2 and tr[2] not in 'āīū': tr = tr[:2] + '-' + tr[2:].lstrip('-')
                elif re.match('^(to|for|with|by|in|like|as) ', kk) and tr[:2] in ('li', 'la', 'bi', 'ka') and len(tr) > 2 and tr[2] not in 'āīū': tr = tr[:2] + '-' + tr[2:].lstrip('-')
                seen.add(t); out.append((t, tr, de, ref))
    return out

if __name__ == '__main__':
    main()
