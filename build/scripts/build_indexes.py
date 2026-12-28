"""Build indexes.html for Whitney's Indexes (sections I-VII, pp 226-257).
Reads idx/p-*.json (plus idx/p240.json) and emits a page whose hierarchy mirrors Whitney's own:
  Section -> Subcategory -> Bucket -> Stems.
Stems and buckets carrying an llm_note surface it visibly.
Devanagari and IAST shown side-by-side for every stem, with checkbox toggles.
"""
import json, glob, re, html, os, unicodedata
from iast import to_deva

ROOT = os.path.dirname(os.path.abspath(__file__))
IDX = os.path.join(ROOT, 'idx')
OUT = os.path.join(ROOT, '..', 'whitney-roots', 'indexes.html')

# ---- load all per-page JSONs ----
records = []
for f in sorted(glob.glob(os.path.join(IDX, 'p-*.json')) + [os.path.join(IDX, 'p240.json')]):
    try:
        d = json.load(open(f))
        pg = d.get('pdf_page')
        for s in d.get('stems', []):
            if pg and not s.get('pdf_page'): s['pdf_page'] = pg
            records.append(s)
    except Exception as e:
        print(f'WARN could not load {f}: {e}')

print(f'Loaded {len(records)} stem records.')

# ---- Load stem→root mappings (LLM-generated) ----
# Build keyed lookup: (stem_text, section_number, subcat_number, bucket_letter) → predicted_root
stem_root_map = {}
try:
    for f in [os.path.join(IDX, 'stem-roots-III.json'), os.path.join(IDX, 'stem-roots-rest.json')]:
        if not os.path.exists(f): continue
        for m in json.load(open(f)):
            key = (m.get('stem'), m.get('section_number'), m.get('subcategory_number'), m.get('bucket_letter'))
            # Section III file may lack section_number; fill in
            if key[1] is None:
                key = (key[0], 'III', key[2], key[3])
            if m.get('predicted_root') and m.get('confidence') != 'no-match':
                stem_root_map[key] = (m['predicted_root'], m.get('predicted_hom'), m.get('confidence', 'medium'))
    print(f'Loaded {len(stem_root_map)} stem→root mappings.')
except Exception as e:
    print(f'WARN could not load stem-roots: {e}')

# ---- load Index of Roots (reverse-alphabetical) ----
root_records = []
for f in sorted(glob.glob(os.path.join(IDX, 'roots-[0-9]*.json'))):
    try:
        d = json.load(open(f))
        pg = d.get('pdf_page')
        for r in d.get('roots', []):
            if pg and not r.get('pdf_page'): r['pdf_page'] = pg
            root_records.append(r)
    except Exception as e:
        print(f'WARN could not load {f}: {e}')
try:
    roots_intro = json.load(open(os.path.join(IDX, 'roots-intro.json')))
except Exception:
    roots_intro = {'title': 'INDEX OF ROOTS', 'subtitle': 'Arranged in reversed alphabetical order', 'intro_paragraph': ''}
print(f'Loaded {len(root_records)} reverse-index root entries.')

# ---- convert stem string to Devanagari for display ----
def stem_deva(stem):
    """Whitney's stems are tense/conjugation stems, not finished words. Strip leading '+' sigil for conversion."""
    s = stem.strip()
    sigil = ''
    if s.startswith('+ '):
        sigil = '+ '; s = s[2:]
    elif s.startswith('+'):
        sigil = '+ '; s = s[1:]
    # convert Whitney's ç to IAST ś for the converter
    s_iast = s.replace('ç','ś').replace('Ç','Ś')
    try:
        d = to_deva(s_iast)
    except Exception:
        d = s
    return sigil + d, sigil + s  # (deva, iast_as_whitney_prints)

def esc(s): return html.escape(str(s or ''), quote=False)

# ---- Vedic period markers (same set as build.py) ----
VEDIC = {
  'V','RV','AV','AVP','SV',
  'VS','TS','MS','KS','K','M',
  'B',
  'SB','ÇB','AB','TB','JB','PB','GB','KB','ṢB','SHB',
  'AA','TA','ṢA','ÇA',
  'S','AGS','GGS','MGS','LÇS','ÇGS','ÇÇS',
  'U','BU','CU','KU','MU','ÇU','KEU','PRU','TU','MAU','AU','BAU','KBU','JUB','PU',
}
def is_vedic(markers):
    """True if the stem has any Vedic period marker; also true if no markers at all (unknown → not faded)."""
    if not markers: return True
    toks = []
    for m in markers:
        for t in str(m).rstrip('+').upper().split('.'):
            if t: toks.append(t)
    if not toks: return True
    return any(t in VEDIC for t in toks)

# ---- group records into Section -> Subcategory -> Bucket -> Appendix -> stems ----
# Preserve order of first appearance.
from collections import OrderedDict
sections = OrderedDict()  # section_number -> OrderedDict of (subcat_number -> sub)
for r in records:
    sn = r.get('section_number') or '??'
    sname = r.get('section_name') or ''
    sec = sections.setdefault(sn, {'name': sname, 'subs': OrderedDict()})
    if sname and not sec['name']: sec['name'] = sname

    subn = r.get('subcategory_number')
    subname = r.get('subcategory_name') or ''
    subcount = r.get('subcategory_count')
    subkey = (subn, subname)
    sub = sec['subs'].setdefault(subkey, {'num': subn, 'name': subname, 'count': subcount, 'buckets': OrderedDict()})
    if subcount is not None and sub['count'] is None: sub['count'] = subcount

    bl = r.get('bucket_letter') or ''
    bname = r.get('bucket_name') or ''
    bcount = r.get('bucket_count')
    appendix = r.get('appendix')
    bkey = (bl, appendix)
    buc = sub['buckets'].setdefault(bkey, {'letter': bl, 'name': bname, 'count': bcount, 'appendix': appendix, 'stems': []})
    if bcount is not None and buc['count'] is None: buc['count'] = bcount

    buc['stems'].append(r)

# ---- emit HTML ----
BUCKET_NAMES = {
    'A': 'Earlier Language',
    'B': 'Earlier and Later Language',
    'C': 'Later Language',
}

# Sanskrit equivalents for section headings and Section-V secondary-conjugation subcategories.
SECTION_SKT = {
    'I':   'वर्तमान · लट्/लङ्/लोट्/विधिलिङ्',
    'II':  'परोक्ष · लिट्',
    'III': 'लुङ्/आशीर्लिङ्',
    'IV':  'लृट्/लुट्/लृङ्',
    'V':   'यक्/यङ्/सन्/णिच्',
    'VI':  'यक्/यङ्/सन्/णिच् — परे (from V)',
    'VII': 'प्रकीर्ण',
}
# Devanagari labels for subcategories across all sections.
# Each entry: (section_number, substring_to_match_in_subname, devanagari_label)
SUBCAT_SKT = [
    # Section III — Aorist-stems.
    # Order matters: longer / more specific first. 'sa-aorist' contains 'a-aorist',
    # 'siṣ-aorist' contains 'iṣ-aorist' — more specific keys must come first.
    ('III', 'root-aorist',    'मूल-लुङ्'),
    ('III', 'reduplicated',   'चङ्-लुङ्'),
    ('III', 'siṣ-aorist',     'सिष्-लुङ्'),
    ('III', 'iṣ-aorist',      'सेट्-सिच्-लुङ्'),
    ('III', 'sa-aorist',      'क्स-लुङ्'),
    ('III', 's-aorist',       'सिच्-लुङ्'),
    ('III', 'a-aorist',       'अङ्-लुङ्'),
    # Section IV — Future-stems
    ('IV',  'without i',      'अनिट्-लृट्'),
    ('IV',  'with i',         'सेट्-लृट्'),
    ('IV',  'periphrastic',   'लुट्'),
    # Section V — Secondary conjugation-stems
    ('V',   'passive',          'कर्मणि · यक्'),
    ('V',   'intensive',        'यङन्त'),
    ('V',   'causative',        'णिच् · णिजन्त'),
    ('V',   'stems without i',  'सन्नन्त — इट्-रहित'),
    ('V',   'stems with i',     'सन्नन्त — इट्-सहित'),
    ('V',   'desiderative',     'सन् · सन्नन्त'),
    # Section VI — Tertiary (stacked suffixes, base first)
    ('VI',  'passives from desid',   'सन् + यक्'),
    ('VI',  'passives from caus',    'णिच् + यक्'),
    ('VI',  'desideratives from',    'णिच् + सन्'),
    ('VI',  'causatives from intens','यङ् + णिच्'),
    ('VI',  'causatives from desid', 'सन् + णिच्'),
    # Section VII — Sundries
    ('VII', 'passive aorist',   'कर्मणि · लुङ्'),
    ('VII', 'active stems',     'आशीर्लिङ् · परस्मैपद'),
    ('VII', 'middle stems',     'आशीर्लिङ् · आत्मनेपद'),
    ('VII', 'periphrastic perf','आम्-परोक्ष · लिट्'),
    ('VII', 'vedic sibilant',   'वैदिक -स- लट्'),
]
def subcat_skt(section_num, subname):
    if not subname: return ''
    low = subname.lower()
    for sn, key, skt in SUBCAT_SKT:
        if sn == section_num and key in low: return skt
    return ''

# One-line editorial gloss for each subcategory, explaining Whitney's English label
# in Pāṇinian / Sanskrit grammatical terms. Keyed by (section_number, substring_in_subname).
# Matched by first substring hit.
SUBCAT_GLOSS = [
    # Section I - Present-stems (गण)
    ('I', 'root-class',          'Present stem is the bare root, no vikaraṇa. = गण २ · अदादि.'),
    ('I', 'reduplicating',       'Present stem = reduplicated root. = गण ३ · जुहोत्यादि.'),
    ('I', 'nasal',               'Nasal (न/ण) infixed before the root-final consonant. = गण ७ · रुधादि.'),
    ('I', 'nu-class',            'Root + नु / नो. = गण ५ · स्वादि.'),
    ('I', 'u-class',             'Root + उ / ओ. = गण ८ · तनादि.'),
    ('I', 'nā-class',            'Root + ना / नी (strong / weak). = गण ९ · क्र्यादि.'),
    ('I', 'unaccented',          'Root + unaccented अ, with guṇa. = गण १ · भ्वादि.'),
    ('I', 'accented',            'Root + accented á, no guṇa. = गण ६ · तुदादि.'),
    ('I', 'ya-class',            'Root + य. Active गण ४ · दिवादि, plus the passive कर्मणि · यक्.'),
    # Section III - Aorists
    ('III', 'root-aorist',       'Aorist on the bare root, no suffix.'),
    ('III', 'a-aorist',          'Stem = root + अ.'),
    ('III', 'reduplicated',      'Reduplicated root + अ. Mostly causative-flavoured.'),
    ('III', 's-aorist',          'Stem = root + स्. अनिट् aorist.'),
    ('III', 'iṣ-aorist',         'Stem = root + इष्. सेट् aorist.'),
    ('III', 'siṣ-aorist',        'Rare. Stem = root + सिष्.'),
    ('III', 'sa-aorist',         'Very rare. Stem = root + स.'),
    # Section IV - Futures
    ('IV', 'without i',          'अनिट् future: root + स्य. लृट्.'),
    ('IV', 'with i',             'सेट् future: root + इष्य. लृट्.'),
    ('IV', 'periphrastic',       'Compound future: root-derived agent noun + copula. लुट्.'),
    # Section V - Secondary conjugations
    ('V', 'passive',             'Root + य, आत्मनेपद. कर्मणि · यक्.'),
    ('V', 'intensive',           'Reduplication expressing repetition / intensity. यङन्त.'),
    ('V', 'without i',           'Desideratives, अनिट् stems. सन्नन्त.'),
    ('V', 'with i',              'Desideratives, सेट् stems. सन्नन्त.'),
    ('V', 'causative',           '"Causes to …": root + अय. णिच् · णिजन्त.'),
    # Section VI - Tertiary (derived from Section V)
    ('VI', 'passives from desid', 'Passive built on a desiderative stem.'),
    ('VI', 'passives from caus',  'Passive built on a causative stem.'),
    ('VI', 'desideratives from',  'Desiderative built on a causative stem.'),
    ('VI', 'causatives from intens', 'Causative built on an intensive stem.'),
    ('VI', 'causatives from desid',  'Causative built on a desiderative stem.'),
    # Section VII - Sundries
    ('VII', 'passive aorists',   '3rd-person-singular passive aorist (the classical -i / ri-aorist).'),
    ('VII', 'active stems',      'Aorist Optatives, active. आशीर्लिङ्.'),
    ('VII', 'middle stems',      'Aorist Optatives, middle. आशीर्लिङ्.'),
    ('VII', 'periphrastic perf', 'Perfect built with an auxiliary (कृ, भू, अस्). Periphrastic लिट्.'),
    ('VII', 'vedic sibilant',    'Vedic 1st-person-singular -sa presents. A rare archaic formation.'),
]
def subcat_gloss(section_num, subname):
    if not subname: return ''
    low = subname.lower()
    for sn, needle, gloss in SUBCAT_GLOSS:
        if sn == section_num and needle in low:
            return gloss
    return ''

# Precompute which sections contain stems with Whitney's lowercase `p.` qualifier
sections_with_p = set()
for r in records:
    if (r.get('notes') or '') == 'p.':
        sn = r.get('section_number')
        if sn: sections_with_p.add(sn)

def is_generic_p_note(lnote):
    if not lnote: return False
    low = lnote.lower()
    return "qualifier 'p.'" in low and 'preface' in low

SECTION_ANCHORS = []
body_parts = []

# ---- Build Index-of-Roots HTML content ----
def rootkey_ri(s):
    """ASCII-folded root key, same shape as the lookup uses internally."""
    s = (s or '').lower().replace('ç','ś')
    s = unicodedata.normalize('NFD', s)
    s = ''.join(c for c in s if unicodedata.category(c)!='Mn')
    return re.sub(r'[^a-z]', '', s)

def parse_xref(x):
    """Parse Whitney's parenthetical cross-ref.
    '1 vṛ' → (1, 'vṛ') ; 'khan' → (None, 'khan') ; '1, 2 kṛ' → (1, 'kṛ') (we take first for linking).
    Returns (homonym_number_or_None, root_string_or_None)."""
    if not x: return (None, None)
    s = x.strip()
    m = re.match(r'^(\d+)\s*(?:,\s*\d+)*\s+(.+)$', s)
    if m:
        return (int(m.group(1)), m.group(2).strip())
    return (None, s)

def root_deva(r):
    s = r.strip()
    sigil = ''
    if s.startswith('+ '):
        sigil = '+ '; s = s[2:]
    elif s.startswith('+'):
        sigil = '+ '; s = s[1:]
    s_iast = s.replace('ç','ś').replace('Ç','Ś')
    try:
        d = to_deva(s_iast)
    except Exception:
        d = s
    return sigil + d, sigil + s

# Build an id for each root entry in the Index of Roots: root-<rootkey>[-hom]
# This lets parenthetical cross-refs link into another entry on the same page.
from urllib.parse import quote as _urlq
def root_anchor_id(root_text, hom):
    rk = rootkey_ri(root_text)
    return f'root-{rk}-{hom}' if hom else f'root-{rk}'

roots_html_parts = []
for r in root_records:
    raw_root = r.get('root') or ''
    hom = r.get('homonym_number')
    markers = r.get('period_markers') or []
    xref = r.get('cross_reference')
    page = r.get('pdf_page')
    deva, iast = root_deva(raw_root)
    anchor_id = root_anchor_id(raw_root, hom)
    hom_html = f'<span class=hom>{esc(hom)}</span>' if hom else ''
    mk_html = ' <span class=mk>' + ' '.join(esc(m) for m in markers) + '</span>' if markers else ''
    # Root label is a link to the main lookup page for this root.
    # If this is a pure cross-reference (no markers of its own, just xref) → point the lookup link at the referenced root instead,
    # since Whitney's own entry for this surface form is empty.
    link_root, link_hom = raw_root.strip(), hom
    pure_xref = (not markers) and xref
    if pure_xref:
        xh, xr = parse_xref(xref)
        if xr:
            link_root, link_hom = xr, xh
    lookup_q = _urlq(link_root)
    lookup_href = f'index.html?root={lookup_q}' + (f'&n={link_hom}' if link_hom else '')
    if pure_xref:
        # Pass the surface form too so the lookup can show the xref banner
        lookup_href += f'&from={_urlq(raw_root.strip())}'
        if hom: lookup_href += f'&fromn={hom}'
    link_title = (f'Opens {esc(xref)} (Whitney cross-reference)' if pure_xref else f'Open {esc(iast)} in the dhātu lookup')
    root_label_html = (
        f'<a class=root-link href="{lookup_href}" title="{link_title}">'
        f'<span class=d>{esc(deva)}</span><span class=i>{esc(iast)}</span></a>'
    )
    # Parenthetical cross-reference → link to that root's entry in this Index of Roots.
    xref_html = ''
    if xref:
        xref_deva, xref_iast = root_deva(xref)
        xhom, xroot = parse_xref(xref)
        if xroot:
            xanchor = root_anchor_id(xroot, xhom)
            xref_html = (
                f' <span class=xref-root>(<a href="#{xanchor}" class=xref-link>'
                f'<span class=d>{esc(xref_deva)}</span><span class=i>{esc(xref_iast)}</span></a>)</span>'
            )
        else:
            xref_html = f' <span class=xref-root>({esc(xref)})</span>'
    page_html = f'<a class=pg href="whitney-roots-1885.pdf#page={page}" target="_blank" rel="noopener" title="Open page {page} in Whitney 1885">p.{page}</a>' if page else ''
    search_text = (iast + ' ' + deva + ' ' + (xref or '')).lower()
    roots_html_parts.append(
        f'<div class="root-entry" id="{anchor_id}" data-txt="{esc(search_text)}">'
        f'{hom_html}{root_label_html}{mk_html}{xref_html} {page_html}</div>'
    )
roots_html = '\n'.join(roots_html_parts)
roots_intro_para = esc(roots_intro.get('intro_paragraph', ''))

for sn, sec in sections.items():
    anchor = f'sec-{sn}'
    SECTION_ANCHORS.append((sn, sec['name'], anchor))
    body_parts.append(f'<section class=sect id="{anchor}" data-sec="{esc(sn)}">')
    skt = SECTION_SKT.get(sn, '')
    skt_html = f' <span class=secskt>{esc(skt)}</span>' if skt else ''
    body_parts.append(f'<h2 class=secth>{esc(sn)}. {esc(sec["name"])}{skt_html}</h2>')

    # Section-level A/B/C totals: sum across all subcategories in this section.
    sec_tot = {'A':0,'B':0,'C':0}
    for _sk, _sv in sec['subs'].items():
        for (_bl, _ap), _b in _sv['buckets'].items():
            if _bl in sec_tot:
                sec_tot[_bl] += _b.get('count') or 0
    _total_all = sec_tot['A'] + sec_tot['B'] + sec_tot['C']
    if _total_all > 0:
        _a, _b, _c = sec_tot['A'], sec_tot['B'], sec_tot['C']
        if _a > _c * 2 and _a > _b:
            _trend = 'predominantly Vedic'
        elif _c > _a * 2 and _c > _b:
            _trend = 'predominantly post-Vedic'
        elif _b > _a and _b > _c:
            _trend = 'persistent across periods'
        else:
            _trend = 'mixed'
        _section_notes = {
            'I':   'ऋग्वेद has a richer present system (reduplicating-class, nu-class, nasal-class, nā-class — गण ३/५/७/९); classical Sanskrit retains mostly the a-class and ya-class (गण १/४/६/१०).',
            'II':  'लिट् is a core narrative past tense across all periods.',
            'III': 'लुङ् is the main narrative past in Vedic; by classical, लिट् and the a-aorist take over and other aorist types become rare.',
            'IV':  'Simple future (-स्य) and periphrastic future (-तृ) coexist across both periods; no clear dominance.',
            'V':   'Causative, desiderative and passive stems explode in productivity in classical prose.',
            'VI':  'Nested derivations (passive of causative, etc.) are mostly a later development; Vedic rarely stacks.',
            'VII': "Whitney's catch-all for archaic and irregular formations; Vedic has more exotic morphology.",
        }
        _note = _section_notes.get(sn, '')
        _note_html = (
            f'<details class=sectotals-why><summary>why</summary>'
            f'<div class=secnote>{esc(_note)}</div></details>'
        ) if _note else ''
        body_parts.append(
            f'<div class=sectotals>'
            f'<b>Section totals</b> &nbsp;·&nbsp; '
            f'<b>A</b>: {_a} Earlier &nbsp;·&nbsp; '
            f'<b>B</b>: {_b} Both &nbsp;·&nbsp; '
            f'<b>C</b>: {_c} Later '
            f'<span class=sectrend>→ {esc(_trend)}</span>'
            f'{_note_html}'
            f'</div>'
        )

    # one-time legend for `p.` qualifier if this section contains any such stems
    if sn in sections_with_p:
        body_parts.append('<div class=seclegend><b>Note:</b> Several stems in this section carry Whitney\'s lowercase qualifier <code>p.</code> after the stem. Whitney\'s preface does not explain what <code>p.</code> stands for; it is preserved verbatim.</div>')

    # per-section sub-nav: narrow-to-subcategory chips
    subnav_chips = []
    sub_idx = 0
    sub_ids = {}  # (subn, subname) -> html id
    for (subn, subname), sub in sec['subs'].items():
        sub_idx += 1
        sid = f'sub-{sn}-{sub_idx}'
        sub_ids[(subn, subname)] = sid
        if subname and subname != '-':
            heading_num = f'{sub["num"]}.' if sub.get('num') is not None else ''
            label = f'{heading_num} {subname}'.strip()
            subnav_chips.append(f'<a href="#{sid}" class=subnav-chip data-subnav="{sid}">{esc(label)}</a>')
    if len(subnav_chips) > 0:
        body_parts.append('<div class=subnav>' + ' · '.join(subnav_chips) + f' <button class=reset data-sub-reset="{esc(sn)}" style="visibility:hidden">× show all subs</button></div>')

    for (subn, subname), sub in sec['subs'].items():
        count_txt = f' <span class=cnt>[{sub["count"]}]</span>' if sub.get('count') is not None else ''
        # subcat heading: show integer + verbatim subname (may itself start with "1a.", "a.", etc.)
        heading_num = f'{sub["num"]}.' if sub.get('num') is not None else ''
        sid = sub_ids.get((subn, subname), '')
        sub_skt = subcat_skt(sn, subname)
        sub_skt_html = f' <span class=subskt>{esc(sub_skt)}</span>' if sub_skt else ''
        # Open wrapper. Heading, gloss and count line are all OUTSIDE the collapsible content
        # so they remain visible when the subcategory is collapsed.
        body_parts.append(f'<div class=sub id="{sid}">')
        body_parts.append('<div class=sub-head>')
        body_parts.append(
            f'<div class=subh data-toggle="{sid}-content">'
            f'<span class=caret>▾</span> {esc(heading_num)} {esc(subname)}{sub_skt_html}{count_txt}'
            '</div>'
        )
        gloss = subcat_gloss(sn, subname)
        if gloss:
            body_parts.append(f'<div class=subgloss>{esc(gloss)}</div>')

        # Per-subcategory count line: A: X Earlier · B: Y Both · C: Z Later  (each is a jump link)
        bucket_short = {'A': 'Earlier', 'B': 'Both', 'C': 'Later'}
        buc_chips = []
        buc_counter = 0
        buc_ids = {}  # (letter, appendix) -> html id
        for (bl, appendix), buc in sub['buckets'].items():
            buc_counter += 1
            bid = f'{sid}-buc-{buc_counter}'
            buc_ids[(bl, appendix)] = bid
            count = len(buc['stems'])
            short = bucket_short.get(bl, '')
            app_mark = ' <span class=appmark>(appendix)</span>' if appendix else ''
            buc_chips.append(f'<a href="#{bid}" class=buchip data-bucfilter="{bid}"><b>{esc(bl)}</b>: {count} {esc(short)}{app_mark}</a>')
        if len(buc_chips) >= 2:
            body_parts.append('<div class=buccounts>' + ' · '.join(buc_chips) + f' <button class=reset data-buc-reset="{sid}" style="visibility:hidden">× show all</button></div>')

        body_parts.append('</div>')  # .sub-head

        # Begin collapsible content area (holds the buckets + stems)
        body_parts.append(f'<div class=sub-content id="{sid}-content">')

        for (bl, appendix), buc in sub['buckets'].items():
            bname = buc.get('name') or BUCKET_NAMES.get(bl, '')
            bcount_txt = f' <span class=cnt>[{buc["count"]}]</span>' if buc.get('count') is not None else ''
            app_txt = f' — <em>{esc(appendix)}</em>' if appendix else ''
            bid = buc_ids.get((bl, appendix), '')
            body_parts.append(f'<div class=buc id="{bid}">')
            body_parts.append(f'<h4 class=buch>{esc(bl)}. {esc(bname)}{bcount_txt}{app_txt}</h4>')

            # bucket-level llm_note: appears on the first stem's llm_note where that note talks about the bucket count.
            # Surface it as a banner above the stem grid.
            first_stem = buc['stems'][0] if buc['stems'] else None
            if first_stem and first_stem.get('llm_note') and 'bucket' in first_stem['llm_note'].lower() and 'count' in first_stem['llm_note'].lower():
                body_parts.append(f'<div class=bucknote><b>Editor&rsquo;s note:</b> {esc(first_stem["llm_note"])}</div>')

            body_parts.append('<div class=stems>')
            for st in buc['stems']:
                raw_stem = st.get('stem') or ''
                hom = st.get('homonym_number')
                variants = st.get('variants') or []
                markers = st.get('period_markers') or []
                note = st.get('notes')
                lnote = st.get('llm_note')
                page = st.get('pdf_page')

                deva, iast = stem_deva(raw_stem)
                hom_html = f'<span class=hom>{esc(hom)}</span>' if hom else ''
                var_html = ''
                if variants:
                    vdeva = []
                    for v in variants:
                        d2, i2 = stem_deva(v)
                        vdeva.append(f'<span class=d>{esc(d2)}</span><span class=i>{esc(i2)}</span>')
                    var_html = ', ' + ', '.join(vdeva)
                mk_html = ''
                if markers:
                    mk_html = ' <span class=mk>' + ' '.join(esc(m) for m in markers) + '</span>'
                note_html = f' <span class=wn>{esc(note)}</span>' if note else ''

                # llm_note marker + hidden detail div
                marker_html = ''
                detail_html = ''
                if lnote and not ('bucket' in lnote.lower() and 'count' in lnote.lower() and buc['stems'][0] is st) and not is_generic_p_note(lnote):
                    # Skip when: (a) it's the bucket-count note already shown as a banner above this bucket, or
                    # (b) it's the generic Whitney `p.` explanation which is covered once per section in the legend.
                    marker_html = ' <span class=lmark title="Editor&apos;s note">&#x24D8;</span>'
                    detail_html = f'<div class=lnote>{esc(lnote)}</div>'

                page_html = f'<a class=pg href="whitney-roots-1885.pdf#page={page}" target="_blank" rel="noopener" title="Open page {page} in Whitney 1885">p.{page}</a>' if page else ''

                # data-txt: lowercase, no diacritics stripped (user may type IAST diacritics or plain), union of Deva + IAST + variants
                search_text = ' '.join([iast, deva] + [v for v in variants]).lower()
                vedic_class = '' if is_vedic(markers) else ' nv'
                # Lookup predicted root for this stem (keyed by stem text + section + subcat + bucket)
                map_key = (raw_stem, sn, subn, bl)
                mapping = stem_root_map.get(map_key)
                if mapping:
                    pred_root, pred_hom, conf = mapping
                    rlookup_q = _urlq(pred_root.strip())
                    rlookup_href = f'index.html?root={rlookup_q}' + (f'&n={pred_hom}' if pred_hom else '')
                    stem_label_html = (
                        f'<a class=stem-link href="{rlookup_href}" title="Opens √{esc(pred_root)} in the dhātu lookup">'
                        f'<span class=d>{esc(deva)}</span><span class=i>{esc(iast)}</span></a>'
                    )
                else:
                    stem_label_html = f'<span class=d>{esc(deva)}</span><span class=i>{esc(iast)}</span>'
                body_parts.append(
                    f'<div class="stem{vedic_class}" data-txt="{esc(search_text)}">'
                    f'{hom_html}{stem_label_html}{var_html}{mk_html}{note_html}{marker_html} {page_html}{detail_html}</div>'
                )
            body_parts.append('</div>')  # .stems
            body_parts.append('</div>')  # .buc

        body_parts.append('</div>')  # .sub-content
        body_parts.append('</div>')  # .sub
    body_parts.append('</section>')

# ---- Section jump list (with Sanskrit label) ----
def _jlink(n, nm, a):
    skt = SECTION_SKT.get(n, '')
    skt_html = f' <span class=jskt>{esc(skt)}</span>' if skt else ''
    return f'<a href="#{a}" data-secnav="{esc(n)}" title="Click to narrow page to this section only">{esc(n)}. {esc(nm)}{skt_html}</a>'
jumplist = ' · '.join(_jlink(n,nm,a) for n,nm,a in SECTION_ANCHORS)
jumplist += ' <button id=jmpreset class=reset title="Show all sections" style="visibility:hidden">× show all</button>'

HTML = r'''<!DOCTYPE html><html lang=en><head><meta charset=UTF-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Indexes · Whitney's Roots</title>
<meta name="description" content="Whitney's Indexes of Sanskrit tense- and conjugation-stems (sections I–VII) from The Roots, Verb-Forms and Primary Derivatives of the Sanskrit Language (1885), in Devanāgarī and IAST, with editorial notes where Whitney's text is inconsistent.">
<script data-goatcounter="https://prithvi.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
<style>
@font-face{font-family:'Sanskrit 2020';src:url('Sanskrit2020.otf') format('opentype');unicode-range:U+0900-097F,U+1CD0-1CFF,U+A8E0-A8FF,U+200C-200D;font-display:swap}
body{font-family:-apple-system,"Noto Sans","Sanskrit 2020",sans-serif;margin:0;background:#faf8f3;color:#2a2a2a;line-height:1.55}
.wrap{max-width:1100px;margin:0 auto;padding:12px}
h1{color:#6b1e1e;font-size:1.5em;margin:0 0 4px}
.topnav{margin:0 0 14px;padding:8px 0;border-bottom:1px solid #e8dfc9;font-size:.9em}
.topnav a{color:#6b1e1e;margin-right:16px;text-decoration:none}
.topnav a:hover{text-decoration:underline}
.topnav a.dim{color:#c0b58e;cursor:not-allowed}
.topnav a.dim:hover{text-decoration:none}
.topnav a.here{font-weight:600;border-bottom:2px solid #6b1e1e;padding-bottom:3px}
.intro{background:#fff;border:1px solid #e8dfc9;border-radius:6px;padding:10px 14px;margin-bottom:12px;font-size:.9em;color:#444}
.intro p{margin:.3em 0}
.introlist{margin:.3em 0 .5em 0;padding-left:20px}
.introlist li{margin:.15em 0}
.iskt{color:#998866;font-size:.95em}
.jumps{background:#fff;border:1px solid #c9b892;border-radius:6px;padding:8px 12px;margin-bottom:14px;font-size:.85em;position:sticky;top:0;z-index:5}
.jumps a{color:#6b1e1e;margin:0 4px;text-decoration:none}
.jumps a:hover{text-decoration:underline}
.jskt{color:#998866;font-size:.85em;font-weight:400;margin-left:3px}
.ctl{display:flex;gap:16px;align-items:center;margin-bottom:12px;padding:8px 12px;background:#fff;border:1px solid #c9b892;border-radius:6px;font-size:.9em;flex-wrap:wrap}
.ctl label{display:flex;align-items:center;gap:5px;cursor:pointer}
.sect{margin-bottom:24px}
.secth{color:#6b1e1e;font-size:1.15em;margin:20px 0 6px;padding-bottom:4px;border-bottom:2px solid #c9b892}
.sectotals{background:#fff8e1;border-left:3px solid #d4a017;padding:7px 12px;margin:0 0 12px;font-size:.88em;color:#555;border-radius:4px;line-height:1.5}
.sectotals b{color:#6b1e1e}
.sectrend{color:#8b6e35;font-style:italic;margin-left:6px}
.sectotals-why{display:inline;margin-left:10px}
.sectotals-why summary{display:inline;cursor:pointer;color:#8b6e35;font-style:italic;font-size:.9em;text-decoration:underline dotted;list-style:none}
.sectotals-why summary::-webkit-details-marker{display:none}
.sectotals-why[open] summary{color:#6b1e1e}
.secnote{margin-top:6px;padding:6px 10px;background:#fff;border-left:2px solid #d4a017;color:#333;font-size:.95em;line-height:1.55;border-radius:3px;font-style:normal}
.subnav{background:#f5efe0;border:1px solid #e8dfc9;border-radius:6px;padding:8px 12px;margin:8px 0 14px;font-size:.85em;line-height:1.7;position:sticky;top:var(--nav-h,160px);z-index:3}
.subnav a{color:#6b1e1e;text-decoration:none;margin:0 2px}
.subnav a:hover{text-decoration:underline}
.seclegend{background:#fff8e1;border-left:3px solid #d4a017;padding:7px 12px;margin:6px 0 10px;font-size:.85em;color:#555;border-radius:4px;line-height:1.5}
.seclegend code{background:#f3ede0;padding:0 4px;border-radius:3px;font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.95em}
.secskt{color:#998866;font-size:.78em;font-weight:400;margin-left:8px;font-style:normal}
.subskt{color:#998866;font-size:.85em;font-weight:400;margin-left:6px;font-style:normal}
.sub{margin:8px 0;background:#fff;border:1px solid #e8dfc9;border-radius:6px;padding:8px 12px;scroll-margin-top:0}
.sub-head{}
.subh{color:#6b1e1e;font-size:1.0em;cursor:pointer;font-weight:500;padding:4px 0;user-select:none}
.subh:hover{color:#8b2e2e}
.subh .caret{display:inline-block;color:#b08860;font-size:.85em;width:14px;text-align:center;transition:transform .15s}
.sub.collapsed .subh .caret{transform:rotate(-90deg)}
.sub.collapsed .sub-content{display:none}
.subgloss{color:#776655;font-size:.82em;font-style:italic;margin:2px 0 6px 18px;line-height:1.45}
.buccounts{margin:4px 0 8px 18px;font-size:.84em;color:#555}
.buccounts .buchip{color:#6b1e1e;text-decoration:none;padding:1px 2px}
.buccounts .buchip:hover{text-decoration:underline}
.buccounts .appmark{font-size:.75em;color:#999;font-style:italic;margin-left:2px}
.buc{scroll-margin-top:0}
.buc{margin:10px 0 14px;padding-left:18px;border-left:3px solid #e8dfc9}
.buch{color:#444;font-size:.9em;margin:8px 0 6px;font-weight:500}
.cnt{color:#888;font-size:.85em;font-weight:400}
.bucknote{background:#fff8e1;border-left:3px solid #d4a017;padding:6px 10px;margin:6px 0;font-size:.85em;color:#555;border-radius:4px}
.stems{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:4px 12px;margin-top:6px}
.stem{padding:3px 4px 3px 18px;font-size:.92em;line-height:1.4;border-radius:3px;position:relative}
.stem:hover{background:#faf6ea}
.stem .d{color:#6b1e1e;font-size:1.05em;margin-right:4px}
.stem .i{font-style:italic;color:#555;font-size:.9em}
.stem .hom{position:absolute;left:2px;top:4px;font-size:.78em;color:#888;width:14px;text-align:right}
.stem .mk{font-size:.75em;color:#888;margin-left:3px}
.stem .wn{font-size:.75em;color:#b08;margin-left:3px;font-style:italic}
.stem .lmark{color:#d4a017;cursor:help;font-size:.95em;margin-left:3px}
.stem .pg{font-size:.7em;color:#b4a068;text-decoration:none;margin-left:4px}
.stem .pg:hover{color:#6b1e1e;text-decoration:underline}
.lnote{background:#fff8e1;border-left:2px solid #d4a017;padding:4px 8px;margin:3px 0 3px;font-size:.78em;color:#555;border-radius:3px;line-height:1.5}
body.hd-deva .stem .d,body.hd-deva .stem .d{display:none}
body.hd-iast .stem .i,body.hd-iast .stem .i{display:none}
/* Vedic-only filter: non-Vedic stems fade */
body.hd-ved .stem.nv{opacity:.35}
body.hd-ved .stem.nv .d{color:#c9bfa6}body.hd-ved .stem.nv .i{color:#bab09a}body.hd-ved .stem.nv .mk{color:#c9bfa6}
/* Hidden by filter */.stem.hide,.buc.hide,.sub.hide,section.sect.hide,section.sect.conthide,section.sect.secthide{display:none}
.stem .stem-link{color:inherit;text-decoration:none;border-bottom:1px dotted #d9cba6}
.stem .stem-link:hover{border-bottom-color:#8b4e4e}
.stem .stem-link:hover .d,.stem .stem-link:hover .i{color:#8b2e2e}
.sub.subhide{display:none}
.buc.buchide{display:none}
.subnav-chip.active{background:#f0e8d2;padding:1px 6px;border-radius:4px;font-weight:600}
.buchip.active{background:#f0e8d2;padding:1px 4px;border-radius:4px}
/* Active jump-nav section */
.jumps a.active{background:#f0e8d2;padding:2px 6px;border-radius:4px;font-weight:600}
.jumps a.current{background:#f8f3e5;padding:2px 6px;border-radius:4px;font-weight:600;box-shadow:inset 0 -2px 0 #c9b892}
.breadcrumb{position:sticky;top:var(--nav-h,160px);background:#f5efe0;border:1px solid #c9b892;border-top:none;border-radius:0 0 6px 6px;padding:5px 12px;font-size:.82em;color:#555;z-index:4;display:none;line-height:1.4;margin:-10px 0 10px}
.breadcrumb.show{display:block}
.breadcrumb a{color:#6b1e1e;text-decoration:none}
.breadcrumb a:hover{text-decoration:underline}
.breadcrumb .sep{color:#aaa;margin:0 5px}
.breadcrumb .clear{color:#aaa;margin-left:4px;font-size:.9em;cursor:pointer}
.breadcrumb .clear:hover{color:#6b1e1e}
.jumps .reset{margin-left:4px;padding:2px 8px;border-radius:4px;color:#888;cursor:pointer;background:none;border:1px solid #c9b892;font-size:.9em}
.jumps .reset:hover{color:#6b1e1e}
.foot{margin-top:24px;padding:10px 12px;background:#f5efe0;border-left:3px solid #c9b892;border-radius:4px;font-size:.82em;color:#555;line-height:1.55}
.foot b{color:#6b1e1e}
h1.pagetitle{color:#6b1e1e;font-size:1.6em;margin:4px 0 2px}
.pagehint{color:#888;font-size:.78em;font-style:italic;margin:0 0 10px}
.tabbar{display:flex;gap:4px;margin:12px 0 10px;border-bottom:2px solid #c9b892}
.tab{background:none;border:none;border-bottom:3px solid transparent;color:#888;font-size:1.2em;padding:8px 6px 4px;cursor:pointer;margin-bottom:-2px;font-weight:500;display:flex;flex-direction:column;align-items:flex-start;line-height:1.1;text-align:left}
.tab .hint{color:#aaa;font-size:.7em;font-style:italic;font-weight:400;margin-top:2px}
.tab.active .hint{color:#b08860}
.tab:hover{color:#6b1e1e}
.tab.active{color:#6b1e1e;border-bottom-color:#6b1e1e}
.tabpane{display:none}
.tabpane.active{display:block}
.roots-intro{background:#fff;border:1px solid #e8dfc9;border-radius:6px;padding:10px 14px;margin:8px 0 12px}
.roots-intro h2{color:#6b1e1e;font-size:1.15em;margin:0 0 2px}
.roots-sub{font-style:italic;color:#666;margin:0 0 6px;font-size:.9em}
.roots-intro p{font-size:.88em;color:#444;margin:4px 0;line-height:1.5}
.roots-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:4px 12px;margin-top:6px}
.root-entry{padding:3px 4px 3px 18px;font-size:.92em;line-height:1.4;border-radius:3px;position:relative}
.root-entry:hover{background:#faf6ea}
.root-entry .hom{position:absolute;left:2px;top:4px;font-size:.78em;color:#888;width:14px;text-align:right}
.root-entry .d{color:#6b1e1e;font-size:1.05em;margin-right:4px}
.root-entry .i{font-style:italic;color:#555;font-size:.9em}
.root-entry .mk{font-size:.75em;color:#888;margin-left:3px}
.root-entry .xref-root{font-size:.85em;color:#888;margin-left:3px}
.root-entry .xref-root .d{color:#8b4e4e;font-size:1em}
.root-entry .xref-root .i{color:#777}
.root-entry .root-link{color:inherit;text-decoration:none}
.root-entry .root-link:hover .d,.root-entry .root-link:hover .i{text-decoration:underline}
.root-entry .xref-link{color:inherit;text-decoration:none}
.root-entry .xref-link:hover .d,.root-entry .xref-link:hover .i{text-decoration:underline}
.root-entry:target{background:#fff8e1;outline:2px solid #d4a017;outline-offset:1px}
.root-entry .pg{font-size:.7em;color:#b4a068;text-decoration:none;margin-left:4px}
.root-entry .pg:hover{color:#6b1e1e;text-decoration:underline}
.root-entry.hide{display:none}
body.hd-deva-r .root-entry .d,body.hd-deva-r .root-entry .xref-root .d{display:none}
body.hd-iast-r .root-entry .i,body.hd-iast-r .root-entry .xref-root .i{display:none}
</style></head><body>
<div class=wrap>
<div class=topnav>
<a href="about.html">About</a>
<a href="index.html">The Roots</a>
<a class=here href="indexes.html">Indexes</a>
<a href="apparatus.html">Apparatus</a>
</div>
<h1 class=pagetitle>Indexes</h1>
<div class=pagehint>reverse views of the book</div>
<div class=intro>
<p><b>What this is.</b> Whitney's own appendix, pp. 211–247 of the book. The main part of the book lists every form root-by-root. These indexes do the opposite — they list every stem Whitney recorded, grouped by <i>what kind of stem it is</i>:</p>
<ul class=introlist>
<li>Present-stem · <span class=iskt>वर्तमान · लट्</span> — the stem from which the present and imperfect are formed</li>
<li>Perfect-stem · <span class=iskt>परोक्ष · लिट्</span></li>
<li>Aorist-stem · <span class=iskt>लुङ्</span></li>
<li>Future-stem · <span class=iskt>लृट्</span></li>
<li>Secondary conjugation-stems · <span class=iskt>सनाद्यन्त</span> — causative णिच्, desiderative सन्, intensive यङन्त, passive कर्मणि यक्</li>
<li>Tertiary conjugation-stems · <span class=iskt>सनाद्यन्त — परे</span> — derivatives of the above</li>
<li>Sundries · <span class=iskt>प्रकीर्ण</span></li>
</ul>
<p>Within each kind, stems are sorted by period of attestation: <b>A</b> earlier language only (Veda · Brāhmaṇa · Upaniṣad · Sūtra), <b>B</b> both earlier and later, <b>C</b> later language only (epic and classical). Every stem stays in the bucket Whitney prints it in. Counts in <span class=cnt>[brackets]</span> are Whitney's own.</p>
<p><span class=lmark>&#x24D8;</span> marks an editorial note where something in Whitney's text doesn't square with his preface rules. Hover or tap to read.</p>
</div>
<div class=tabbar>
<button class="tab active" data-tab="stems"><span>Stem indexes</span><span class=hint>attested stems</span></button>
<button class="tab" data-tab="roots"><span>Index of roots</span><span class=hint>all roots, alphabetical</span></button>
</div>
<div id=tab-stems class="tabpane active">
<div class=stemslinks-note style="background:#fff8e1;border-left:3px solid #d4a017;padding:7px 12px;margin:0 0 12px;font-size:.85em;color:#555;border-radius:4px;line-height:1.5"><b style="color:#6b1e1e">Note on stem &rarr; root links.</b> Each stem is auto-matched to its parent root using LLM morphological inference. Most are reliable; a small number are best-guesses. If a link opens a root that doesn\'t make sense for the stem, treat it as unverified and check the main entry.</div>
<div class=jumps>''' + jumplist + '''</div>
<div class=ctl>
<input type=search id=q placeholder="Search stem (IAST or Devanāgarī)…" style="flex:1 1 220px;padding:6px 10px;border:1px solid #c9b892;border-radius:4px;font-size:.95em">
<label><input type=checkbox id=fd checked> देवनागरी</label>
<label><input type=checkbox id=fi checked> IAST</label>
<label title="Fade non-Vedic stems"><input type=checkbox id=fv> Vedic only</label>
<span class=cnt id=matchcnt></span>
</div>
''' + '\n'.join(body_parts) + '''
</div>
<div id=tab-roots class=tabpane>
<div class=roots-intro>
<h2>''' + esc(roots_intro.get('title','INDEX OF ROOTS')) + '''</h2>
<p class=roots-sub>''' + esc(roots_intro.get('subtitle','Arranged in reversed alphabetical order')) + '''</p>
<p>''' + roots_intro_para + '''</p>
</div>
<div class=ctl>
<input type=search id=qr placeholder="Search root (IAST or Devanāgarī)…" style="flex:1 1 220px;padding:6px 10px;border:1px solid #c9b892;border-radius:4px;font-size:.95em">
<label><input type=checkbox id=fdr checked> देवनागरी</label>
<label><input type=checkbox id=fir checked> IAST</label>
<span class=cnt id=matchcntr></span>
</div>
<div class=roots-grid>''' + roots_html + '''</div>
</div>
<div class=foot>
<b>Source:</b> W. D. Whitney, <i>The Roots, Verb-Forms and Primary Derivatives of the Sanskrit Language</i> (Leipzig: Breitkopf &amp; Härtel, 1885). Stem indexes pp. 211–247; Index of Roots pp. 243–247 (PDF pp. 258–262).
Each entry links to the facsimile of the page in the hosted PDF.
</div>
</div>
<script>
const b=document.body;
const q=document.getElementById('q');
const fd=document.getElementById('fd');
const fi=document.getElementById('fi');
const fv=document.getElementById('fv');
const matchcnt=document.getElementById('matchcnt');

// Section narrowing: click a jump-nav link to toggle that section's visibility.
// With zero sections "active", all are shown; with any, only those are shown.
const activeSections=new Set();
const sectNodes=document.querySelectorAll('section.sect');
const jumpLinks=document.querySelectorAll('.jumps a[data-secnav]');

function updateSections(){
  const any=activeSections.size>0;
  sectNodes.forEach(s=>{
    const sn=s.getAttribute('data-sec');
    s.classList.toggle('secthide', any && !activeSections.has(sn));
  });
  jumpLinks.forEach(a=>a.classList.toggle('active',activeSections.has(a.getAttribute('data-secnav'))));
  document.getElementById('jmpreset').style.visibility = any ? 'visible' : 'hidden';
  if(typeof requestBreadcrumbUpdate==='function') requestBreadcrumbUpdate();
}
jumpLinks.forEach(a=>{
  a.addEventListener('click',e=>{
    e.preventDefault();
    const sn=a.getAttribute('data-secnav');
    // tab-like behavior: click the same section again to clear; click a different one to switch to just that one.
    if(activeSections.has(sn) && activeSections.size===1){
      activeSections.clear();
    } else {
      activeSections.clear();
      activeSections.add(sn);
    }
    updateSections();
    // defer scroll until after DOM reflow from display:none/display:block changes
    requestAnimationFrame(()=>{
      if(activeSections.size===0){
        window.scrollTo({top:0,behavior:'auto'});
        return;
      }
      const el=document.querySelector('section.sect[data-sec="'+sn+'"]');
      if(!el) return;
      scrollToWithStickyOffset(el);
    });
  });
});
document.getElementById('jmpreset').addEventListener('click',e=>{e.preventDefault();activeSections.clear();updateSections();});

// Search: filter stems by substring match on data-txt (which holds IAST + Devanāgarī + variants)
function normalize(s){ return (s||'').toLowerCase().trim(); }
function applyFilters(){
  const query=normalize(q.value);
  let shown=0;
  const stemNodes=document.querySelectorAll('.stem');
  stemNodes.forEach(st=>{
    let hide=false;
    if(query){
      const txt=st.getAttribute('data-txt')||'';
      if(txt.indexOf(query)===-1) hide=true;
    }
    st.classList.toggle('hide',hide);
    if(!hide) shown++;
  });
  // roll up: hide buckets with no visible stems, subs with no visible buckets, sections with no visible subs
  document.querySelectorAll('.buc').forEach(b=>{
    const anyStem=[...b.querySelectorAll('.stem')].some(s=>!s.classList.contains('hide'));
    b.classList.toggle('hide',!anyStem);
  });
  document.querySelectorAll('.sub').forEach(d=>{
    const anyBuc=[...d.querySelectorAll('.buc')].some(b=>!b.classList.contains('hide'));
    d.classList.toggle('hide',!anyBuc);
  });
  document.querySelectorAll('section.sect').forEach(s=>{
    const anySub=[...s.querySelectorAll('.sub')].some(d=>!d.classList.contains('hide'));
    s.classList.toggle('conthide',!anySub);
  });
  const total=stemNodes.length;
  matchcnt.textContent = query ? (shown+' / '+total) : '';

  // visibility toggles
  b.classList.toggle('hd-deva',!fd.checked);
  b.classList.toggle('hd-iast',!fi.checked);
  b.classList.toggle('hd-ved', fv.checked);
}
function updateNavH(){
  const sticky=document.querySelector('.jumps');
  const navH=sticky? sticky.getBoundingClientRect().height : 72;
  document.documentElement.style.setProperty('--nav-h', (navH+8)+'px');
  return navH;
}
window.addEventListener('resize',updateNavH);
updateNavH();
function scrollToWithStickyOffset(el){
  const navH=updateNavH();
  // If the target is INSIDE a section's content (not the section itself), the section's sub-nav
  // is sticky at the top too — add its height to the offset so the target lands below both stickies.
  let subnavH=0;
  const sec=el.closest('section.sect');
  if(sec && el!==sec){
    const subnav=sec.querySelector('.subnav');
    if(subnav && el!==subnav && !subnav.contains(el)){
      subnavH=subnav.getBoundingClientRect().height;
    }
  }
  const offset=navH + subnavH + 16;
  const top=el.getBoundingClientRect().top + window.scrollY - offset;
  window.scrollTo({top:Math.max(0,top),behavior:'auto'});
}
// --- Hierarchy of narrowing filters ---
// Level 2 (subcategory): clicking a sub-nav chip in a section narrows that section to that subcategory.
const activeSubBySection={};  // {sectionNumber: subcategoryId}  — one active per section
function updateSubNarrow(sn){
  const sec=document.querySelector('section.sect[data-sec="'+sn+'"]');
  if(!sec) return;
  const activeSid=activeSubBySection[sn];
  sec.querySelectorAll('.sub').forEach(s=>{
    s.classList.toggle('subhide', activeSid && s.id!==activeSid);
  });
  sec.querySelectorAll('.subnav-chip').forEach(a=>{
    a.classList.toggle('active', a.getAttribute('data-subnav')===activeSid);
  });
  const reset=sec.querySelector('[data-sub-reset]');
  if(reset) reset.style.visibility = activeSid ? 'visible' : 'hidden';
  if(typeof requestBreadcrumbUpdate==='function') requestBreadcrumbUpdate();
}
document.addEventListener('click',e=>{
  const chip=e.target.closest('.subnav-chip');
  if(!chip) return;
  e.preventDefault();
  const sid=chip.getAttribute('data-subnav');
  const sec=chip.closest('section.sect');
  const sn=sec.getAttribute('data-sec');
  if(activeSubBySection[sn]===sid){
    delete activeSubBySection[sn];
  } else {
    activeSubBySection[sn]=sid;
  }
  updateSubNarrow(sn);
  requestAnimationFrame(()=>{
    const el=document.getElementById(sid);
    if(el) scrollToWithStickyOffset(el);
  });
});
document.addEventListener('click',e=>{
  const reset=e.target.closest('[data-sub-reset]');
  if(!reset) return;
  e.preventDefault();
  const sn=reset.getAttribute('data-sub-reset');
  delete activeSubBySection[sn];
  updateSubNarrow(sn);
});

// Level 3 (bucket): clicking an A/B/C count chip in a subcategory narrows that subcategory to that bucket.
const activeBucBySub={};  // {subId: bucketId}
function updateBucNarrow(subId){
  const sub=document.getElementById(subId);
  if(!sub) return;
  const activeBid=activeBucBySub[subId];
  sub.querySelectorAll('.buc').forEach(b=>{
    b.classList.toggle('buchide', activeBid && b.id!==activeBid);
  });
  sub.querySelectorAll('.buchip').forEach(a=>{
    a.classList.toggle('active', a.getAttribute('data-bucfilter')===activeBid);
  });
  const reset=sub.querySelector('[data-buc-reset]');
  if(reset) reset.style.visibility = activeBid ? 'visible' : 'hidden';
  if(typeof requestBreadcrumbUpdate==='function') requestBreadcrumbUpdate();
}
document.addEventListener('click',e=>{
  const chip=e.target.closest('.buchip');
  if(!chip) return;
  e.preventDefault();
  const bid=chip.getAttribute('data-bucfilter');
  const sub=chip.closest('.sub');
  if(!sub) return;
  const subId=sub.id;
  if(activeBucBySub[subId]===bid){
    delete activeBucBySub[subId];
  } else {
    activeBucBySub[subId]=bid;
  }
  // make sure the subcategory is open so the filtered bucket is visible
  sub.classList.remove('collapsed');
  updateBucNarrow(subId);
  // Scroll to the subcategory heading so after hiding the siblings the heading,
  // gloss, counts and the kept bucket are all in view together.
  requestAnimationFrame(()=>scrollToWithStickyOffset(sub));
});
document.addEventListener('click',e=>{
  const reset=e.target.closest('[data-buc-reset]');
  if(!reset) return;
  e.preventDefault();
  const subId=reset.getAttribute('data-buc-reset');
  delete activeBucBySub[subId];
  updateBucNarrow(subId);
});

// Subcategory collapse/expand: clicking .subh toggles .collapsed on its parent .sub
document.addEventListener('click',e=>{
  const h=e.target.closest('.subh');
  if(!h) return;
  // ignore clicks on anchor elements inside the heading
  if(e.target.closest('a')) return;
  const wrap=h.closest('.sub');
  if(wrap) wrap.classList.toggle('collapsed');
});

// Intercept any in-page anchor so it respects the sticky-nav height. Skip anchors that have
// their own filter-level handlers (subnav-chip, buchip) because those should NOT scroll.
document.addEventListener('click',e=>{
  const a=e.target.closest('a[href^="#"]');
  if(!a) return;
  if(a.hasAttribute('data-secnav')) return;   // top-strip handled above
  if(a.classList.contains('subnav-chip')) return;  // subcategory filter handled above
  if(a.classList.contains('buchip')) return;        // bucket filter handled above
  const href=a.getAttribute('href');
  if(href==='#' || href.length<2) return;
  const el=document.getElementById(href.slice(1));
  if(!el) return;
  e.preventDefault();
  // Ensure the target is expanded so its content is visible
  if(el.tagName==='DETAILS' && !el.open) el.open=true;
  if(el.classList.contains('sub') && el.classList.contains('collapsed')) el.classList.remove('collapsed');
  // Also expand the subcategory a bucket belongs to, so the bucket is visible after the scroll
  const parentSub=el.closest('.sub');
  if(parentSub && parentSub !== el && parentSub.classList.contains('collapsed')) parentSub.classList.remove('collapsed');
  requestAnimationFrame(()=>scrollToWithStickyOffset(el));
});

// Scrollspy: as the user scrolls through content, highlight the current section's chip in the top strip
// so the section name is always visible even when the full section heading has scrolled off.
(function(){
  function currentSection(){
    const sticky=document.querySelector('.jumps');
    const navH=sticky? sticky.getBoundingClientRect().height : 60;
    const probe=navH + 40;  // a y-coordinate just under the sticky nav
    let best=null;
    sectNodes.forEach(s=>{
      if(s.classList.contains('secthide')||s.classList.contains('conthide')) return;
      const r=s.getBoundingClientRect();
      if(r.top <= probe && r.bottom > probe) best=s;
    });
    return best;
  }
  function updateScrollspy(){
    // if the user explicitly narrowed sections with a click, the top-strip highlighting is already correct
    if(activeSections.size>0) return;
    const sec=currentSection();
    const sn=sec? sec.getAttribute('data-sec'): null;
    jumpLinks.forEach(a=>{
      const match=(a.getAttribute('data-secnav')===sn);
      a.classList.toggle('current',match);
    });
  }
  let ticking=false;
  window.addEventListener('scroll',()=>{
    if(!ticking){ requestAnimationFrame(()=>{updateScrollspy();ticking=false;}); ticking=true; }
  },{passive:true});
  updateScrollspy();
})();

// Breadcrumb: shows section > subcategory > bucket. Uses filter state when any filter is active,
// otherwise falls back to scrollspy position. Each segment is clickable to un-filter that level.
function textContent(el){ return el ? el.textContent.replace(/\s+/g,' ').trim() : ''; }
function findSubInView(){
  const sticky=document.querySelector('.jumps');
  const bc=document.getElementById('breadcrumb');
  const bcH=bc && bc.classList.contains('show') ? bc.getBoundingClientRect().height : 0;
  const navH=sticky? sticky.getBoundingClientRect().height : 60;
  const probe=navH + bcH + 20;
  let best=null;
  document.querySelectorAll('.sub').forEach(s=>{
    if(s.classList.contains('subhide')||s.classList.contains('hide')) return;
    const r=s.getBoundingClientRect();
    if(r.top <= probe && r.bottom > probe) best=s;
  });
  return best;
}
function findBucInView(){
  const sticky=document.querySelector('.jumps');
  const bc=document.getElementById('breadcrumb');
  const bcH=bc && bc.classList.contains('show') ? bc.getBoundingClientRect().height : 0;
  const navH=sticky? sticky.getBoundingClientRect().height : 60;
  const probe=navH + bcH + 20;
  let best=null;
  document.querySelectorAll('.buc').forEach(b=>{
    if(b.classList.contains('buchide')||b.classList.contains('hide')) return;
    const r=b.getBoundingClientRect();
    if(r.top <= probe && r.bottom > probe) best=b;
  });
  return best;
}
function updateBreadcrumb(){
  const bc=document.getElementById('breadcrumb');
  if(!bc) return;
  const parts=[];
  let sec=null, sub=null, buc=null;
  // Section: filter > scrollspy
  if(activeSections.size>0){
    const sn=[...activeSections][0];
    sec=document.querySelector('section.sect[data-sec="'+sn+'"]');
  } else {
    sec=(function(){
      const sticky=document.querySelector('.jumps');
      const probeBc=document.getElementById('breadcrumb');
      const bcH=probeBc && probeBc.classList.contains('show') ? probeBc.getBoundingClientRect().height : 0;
      const navH=sticky? sticky.getBoundingClientRect().height : 60;
      const probe=navH + bcH + 20;
      let best=null;
      sectNodes.forEach(s=>{
        if(s.classList.contains('secthide')||s.classList.contains('conthide')) return;
        const r=s.getBoundingClientRect();
        if(r.top <= probe && r.bottom > probe) best=s;
      });
      return best;
    })();
  }
  if(sec){
    const secName=textContent(sec.querySelector('.secth'));
    parts.push({label:secName, href:'#'+sec.id, type:'sec'});
    // Subcategory: filter > scrollspy inside the section
    const sn=sec.getAttribute('data-sec');
    const activeSid=activeSubBySection[sn];
    if(activeSid){
      sub=document.getElementById(activeSid);
    } else {
      sub=findSubInView();
      // ensure sub is inside the active section
      if(sub && !sec.contains(sub)) sub=null;
    }
    if(sub){
      const subName=textContent(sub.querySelector('.subh'));
      parts.push({label:subName, href:'#'+sub.id, type:'sub', sn:sn});
      // Bucket: filter > scrollspy inside the sub
      const activeBid=activeBucBySub[sub.id];
      if(activeBid){
        buc=document.getElementById(activeBid);
      } else {
        buc=findBucInView();
        if(buc && !sub.contains(buc)) buc=null;
      }
      if(buc){
        const bucName=textContent(buc.querySelector('.buch'));
        parts.push({label:bucName, href:'#'+buc.id, type:'buc', subId:sub.id});
      }
    }
  }
  if(parts.length===0){
    bc.classList.remove('show');
    bc.innerHTML='';
    return;
  }
  const html=parts.map((p,i)=>{
    const sep=i>0 ? '<span class=sep>›</span>' : '';
    return sep + '<a href="'+p.href+'" data-bc-type="'+p.type+'"'+
           (p.sn ? ' data-bc-sn="'+p.sn+'"' : '')+
           (p.subId ? ' data-bc-sub="'+p.subId+'"' : '')+
           '>'+p.label+'</a>';
  }).join('');
  bc.innerHTML=html;
  bc.classList.add('show');
}
// Breadcrumb link clicks: when a user clicks a breadcrumb segment, clear filters at and below that level
document.addEventListener('click',e=>{
  const a=e.target.closest('#breadcrumb a');
  if(!a) return;
  e.preventDefault();
  const type=a.getAttribute('data-bc-type');
  if(type==='sec'){
    // scroll to section; don't change filters
    const el=document.getElementById(a.getAttribute('href').slice(1));
    if(el) scrollToWithStickyOffset(el);
  } else if(type==='sub'){
    const el=document.getElementById(a.getAttribute('href').slice(1));
    if(el) scrollToWithStickyOffset(el);
  } else if(type==='buc'){
    const el=document.getElementById(a.getAttribute('href').slice(1));
    if(el) scrollToWithStickyOffset(el);
  }
});
// Rebuild breadcrumb whenever the view changes
let bcTick=false;
function requestBreadcrumbUpdate(){
  if(bcTick) return;
  bcTick=true;
  requestAnimationFrame(()=>{updateBreadcrumb(); bcTick=false;});
}
window.addEventListener('scroll',requestBreadcrumbUpdate,{passive:true});
requestBreadcrumbUpdate();
q.addEventListener('input',applyFilters);
fd.addEventListener('change',applyFilters);
fi.addEventListener('change',applyFilters);
fv.addEventListener('change',applyFilters);
applyFilters();

// Tab switcher — Stem indexes vs Index of roots
document.querySelectorAll('.tab').forEach(tabBtn=>{
  tabBtn.addEventListener('click',e=>{
    const tgt=tabBtn.getAttribute('data-tab');
    // No-op if already on this tab
    if(tabBtn.classList.contains('active')) return;
    document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('active',x.getAttribute('data-tab')===tgt));
    document.querySelectorAll('.tabpane').forEach(p=>p.classList.toggle('active',p.id==='tab-'+tgt));
    // Scroll to the tab-bar so the user sees the tabs and the start of the new pane
    const bar=document.querySelector('.tabbar');
    if(bar){
      const y=bar.getBoundingClientRect().top + window.scrollY - 8;
      if(window.scrollY > y) window.scrollTo({top:y,behavior:'auto'});
    }
  });
});

// Index of Roots: search + deva/iast toggle
const qr=document.getElementById('qr');
const fdr=document.getElementById('fdr');
const fir=document.getElementById('fir');
const matchcntr=document.getElementById('matchcntr');
function applyRootsFilters(){
  const query=(qr.value||'').toLowerCase().trim();
  let shown=0;
  const nodes=document.querySelectorAll('.root-entry');
  nodes.forEach(n=>{
    const txt=n.getAttribute('data-txt')||'';
    const hide = query && txt.indexOf(query)===-1;
    n.classList.toggle('hide',hide);
    if(!hide) shown++;
  });
  matchcntr.textContent = query ? (shown+' / '+nodes.length) : '';
  document.body.classList.toggle('hd-deva-r',!fdr.checked);
  document.body.classList.toggle('hd-iast-r',!fir.checked);
}
qr.addEventListener('input',applyRootsFilters);
fdr.addEventListener('change',applyRootsFilters);
fir.addEventListener('change',applyRootsFilters);
applyRootsFilters();
</script>
</body></html>
'''

open(OUT, 'w', encoding='utf-8').write(HTML)
print(f'Wrote {OUT}  ({len(HTML)//1024} KB)')
