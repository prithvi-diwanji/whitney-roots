"""IAST → Devanagari converter (Whitney: ç=श, ḷ=ळ retroflex).

Vedic accents in IAST are mapped to Devanagari accent marks:
  acute (U+0301)  → udatta sign    (U+0951, vertical line above)
  grave (U+0300)  → anudatta sign  (U+0952, horizontal line below)

The accent mark is emitted immediately after the Devanagari vowel/mātrā it
belongs to, so it combines visually with that vowel's syllable.
"""
import re, unicodedata

VOWELS_INDEP = {'a':'अ','ā':'आ','i':'इ','ī':'ई','u':'उ','ū':'ऊ','ṛ':'ऋ','ṝ':'ॠ','ḷ':'ऌ','e':'ए','ai':'ऐ','o':'ओ','au':'औ'}
VOWELS_MATRA = {'a':'','ā':'ा','i':'ि','ī':'ी','u':'ु','ū':'ू','ṛ':'ृ','ṝ':'ॄ','ḷ':'ॢ','e':'े','ai':'ै','o':'ो','au':'ौ'}
CONSONANTS = {'k':'क','kh':'ख','g':'ग','gh':'घ','ṅ':'ङ','c':'च','ch':'छ','j':'ज','jh':'झ','ñ':'ञ',
'ṭ':'ट','ṭh':'ठ','ḍ':'ड','ḍh':'ढ','ṇ':'ण','t':'त','th':'थ','d':'द','dh':'ध','n':'न',
'p':'प','ph':'फ','b':'ब','bh':'भ','m':'म','y':'य','r':'र','l':'ल','v':'व',
'ś':'श','ç':'श','ṣ':'ष','s':'स','h':'ह','ḻ':'ळ'}
TOKEN_RE = re.compile(r'ai|au|kh|gh|ch|jh|ṭh|ḍh|th|dh|ph|bh|[aāiīuūṛṝḷeoṃḥkgṅcçjñṭḍṇtdnpbmyrlvśṣshḻ]')

UDATTA   = '॑'  # Devanagari stress sign udatta (vertical line above)
ANUDATTA = '॒'  # Devanagari stress sign anudatta (horizontal line below)

def to_deva(iast):
    if not iast: return ''
    lead = iast.startswith('-'); trail = iast.endswith('-')
    core = iast.strip('-')
    nfd = unicodedata.normalize('NFD', core)

    # Walk NFD chars, merging each letter with its modifying combining marks.
    # Pitch marks (acute/grave) are separated out and recorded as the accent
    # for that base character; other combining marks (macron, dot, etc.) stay
    # attached to the base letter so NFC recomposition works.
    chars = []  # list of (recomposed_base_char, accent_mark)
    i = 0
    while i < len(nfd):
        c = nfd[i]
        if unicodedata.category(c) == 'Mn':
            i += 1
            continue
        merged = c
        accent = ''
        j = i + 1
        while j < len(nfd) and unicodedata.category(nfd[j]) == 'Mn':
            cm = nfd[j]
            if cm == '́':
                accent = UDATTA
            elif cm == '̀':
                accent = ANUDATTA
            else:
                # macron, breve, dot above/below, line below, diaeresis below, …
                merged += cm
            j += 1
        merged = unicodedata.normalize('NFC', merged)
        # Normalise rare / Whitney-specific combos that NFC leaves decomposed:
        #   r̥ (r + ring below)       → ṛ  (ISO 15919 syllabic r)
        #   r̥̄ / r̥̄ (r + ring + macron) → ṝ
        #   l̥                        → ḷ
        #   m̐ (m + chandrabindu)     → ṁ  (Whitney's assimilated-m anusvāra; mapped to ṃ further down)
        #   å / ǻ (a + ring above)   → a  (strip stray ring)
        merged = (merged
            .replace('r̥̄', 'ṝ').replace('r̥̄', 'ṝ')
            .replace('r̥', 'ṛ')
            .replace('l̥', 'ḷ')
            .replace('m̐', 'ṃ')
            .replace('å', 'a').replace('ā̊', 'ā').replace('å','a'))
        chars.append((merged, accent))
        i = j

    base = ''.join(c for c, _ in chars)
    accent_at = {idx: a for idx, (_, a) in enumerate(chars) if a}

    # Apply the cch-doubling rule: a 'ch' after a short vowel a/i/u is
    # romanised as a single c but the Devanagari needs च्छ (double c + h).
    new_base, new_accent_at = [], {}
    j = 0
    while j < len(base):
        if j + 2 < len(base) and base[j] in 'aiu' and base[j+1] == 'c' and base[j+2] == 'h':
            if j in accent_at: new_accent_at[len(new_base)] = accent_at[j]
            new_base.append(base[j])
            new_base.append('c')              # inserted — no accent
            new_base.append('c')              # original c
            new_base.append('h')              # original h
            j += 3
        else:
            if j in accent_at: new_accent_at[len(new_base)] = accent_at[j]
            new_base.append(base[j])
            j += 1
    base = ''.join(new_base)
    accent_at = new_accent_at

    # Tokenize and emit, carrying the accent onto the corresponding vowel.
    out, prev = [], False
    for m in TOKEN_RE.finditer(base):
        t = m.group(0)
        # the accent is on any vowel char inside the token; look across its span
        acc = ''
        for k in range(m.start(), m.end()):
            if k in accent_at:
                acc = accent_at[k]
                break
        if t == 'ṃ':
            out.append('ं'); prev = False
        elif t == 'ḥ':
            out.append('ः'); prev = False
        elif t in CONSONANTS:
            if prev: out.append('्')
            out.append(CONSONANTS[t]); prev = True
        elif t in VOWELS_INDEP:
            out.append(VOWELS_MATRA[t] if prev else VOWELS_INDEP[t])
            if acc:
                out.append(acc)
            prev = False
    if prev:
        out.append('्')
    r = ''.join(out)
    if lead:  r = '-' + r
    if trail: r = r + '-'
    return r
