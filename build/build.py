"""Build the complete Whitney browser from parsed (structured) + GRETIL (flat) data."""
import json, glob, re, unicodedata, html
from iast import to_deva

# ---- load ----
parsed = []
for f in sorted(glob.glob('parsed/p[0-9][0-9][0-9]_[0-9][0-9][0-9].json')) + ['parsed/pilot_16_18.json', 'parsed/batch00_part1.json']:
    try:
        d = json.load(open(f))
        if isinstance(d, list):
            # tag each entry with the PDF page range from the filename (pNNN_NNN or pilot_NN_NN or batchNN_partN)
            m = re.search(r'(?:p|pilot_)(\d+)_(\d+)', f)
            if m: pr = (int(m.group(1)), int(m.group(2)))
            else: pr = None
            for e in d:
                if isinstance(e, dict):
                    e['_pdf_page_range'] = pr
                    parsed.append(e)
    except: pass

blocks = [json.loads(l) for l in open('root_blocks.jsonl')]

# ---- load exact page per root (from scan page sweep) ----
# Each entry in root_pages.json is {"page": N, "roots": ["aṃh", "akṣ 1", ...]}.
# Build a queue of pages per rootkey so homonyms are consumed in order.
root_page_q = None
try:
    rp = json.load(open('root_pages.json'))
    from collections import defaultdict as _dd, deque as _dq
    root_page_q = _dd(_dq)
    import unicodedata as _u
    def _rk(s):
        s = s.lower().replace('ç','ś').split()[0]  # drop homonym number
        s = _u.normalize('NFD', s)
        s = ''.join(c for c in s if _u.category(c)!='Mn')
        return re.sub(r'[^a-zāīūṛṝḷṅñṭḍṇśṣ]', '', s)
    for pg in rp:
        for r in pg['roots']:
            root_page_q[_rk(r)].append(pg['page'])
except: pass

def rootkey(s):
    # Letter-spaced in GRETIL ("k a s" → "kas"); join all tokens into one word
    s = s.lower().replace('ç','ś')
    # nasal conflation BEFORE Mn-stripping: ṃ and ṅ both become "n"
    s = s.replace('ṃ','n').replace('ṅ','n')
    s = ''.join(s.split())  # collapse spaces, join letter-spaced forms
    s = unicodedata.normalize('NFD', s)
    s = ''.join(c for c in s if unicodedata.category(c)!='Mn')
    s = re.sub(r'[^a-zāīūṛṝḷñṭḍṇśṣ]', '', s)
    # c (OCR corruption of ç) at start before a vowel behaves as ś
    s = re.sub(r'^c(?=[aāiīuūṛeo])', 'ś', s)
    return s

# index parsed by (rootkey, occurrence) consuming in order
# Each parsed entry is indexed under ALL its root names (primary + alternates).
from collections import defaultdict, deque
import difflib
# entries_used: set of parsed entry ids already consumed
_entries_used = set()
# pq: key -> deque of (id, entry) tuples, in reading order
pq_raw = defaultdict(deque)
for idx, e in enumerate(parsed):
    rs = e.get('roots') or []
    for rn in rs:
        if rn:
            pq_raw[rootkey(rn)].append((idx, e))

class _PQ:
    """Wrapper: consumes an entry only once, even if it sits under multiple keys."""
    def get(self, k):
        if k not in pq_raw: return None
        # peek
        q = pq_raw[k]
        while q and q[0][0] in _entries_used:
            q.popleft()
        return q if q else None
    def popleft(self, k):
        q = pq_raw[k]
        while q and q[0][0] in _entries_used:
            q.popleft()
        if q:
            idx, e = q.popleft()
            _entries_used.add(idx)
            return e
        return None
    def items(self):
        for k, q in pq_raw.items():
            while q and q[0][0] in _entries_used:
                q.popleft()
            if q: yield k, q
pq = _PQ()

def fuzzy_consume(rk):
    """If pq has no entry for rk, find a close match from the remaining parsed queues."""
    if pq.get(rk): return pq[rk].popleft()
    leftover = [k for k,q in pq.items() if q]
    cand = difflib.get_close_matches(rk, leftover, n=1, cutoff=0.5)
    if cand and pq[cand[0]]:
        return pq[cand[0]].popleft()
    return None

VEDIC = {
  'V','RV','AV','AVP','SV',                       # Veda, Ṛg, Atharva (Śaunaka & Paippalāda), Sāma
  'VS','TS','MS','KS','K','M',                    # Yajur Saṃhitās and single-letter variants (K=Kāṭhaka, M=Maitrāyaṇī)
  'B',                                            # Brāhmaṇa (generic)
  'SB','ÇB','AB','TB','JB','PB','GB','KB','ṢB','SHB',   # Brāhmaṇas
  'AA','TA','ṢA','ÇA',                            # Āraṇyakas
  'S','AGS','GGS','MGS','LÇS','ÇGS','ÇÇS',        # Sūtras (generic + specific Gṛhya/Śrauta sūtras)
  'U','BU','CU','KU','MU','ÇU','KEU','PRU','TU','MAU','AU','BAU','KBU','JUB','PU'  # Upaniṣads
}
def is_vedic(m):
    if not m: return True
    toks=[x for x in m.rstrip('+').upper().split('.') if x]
    return (not toks) or any(t in VEDIC for t in toks)

CAT_SKT={'Present':'· वर्तमान · लट्','Perfect':'· परोक्ष · लिट्','Aorist':'· लुङ्',
'Future':'· भविष्यत् · लृट्','Verbal':'· कृदन्त','Secondary':'· सनाद्यन्त','Derivatives':'· प्रातिपदिक'}
PCLASS={'1':'गण १ · भ्वादि','2':'गण २ · अदादि','3':'गण ३ · जुहोत्यादि','4':'गण ४ · दिवादि','5':'गण ५ · स्वादि',
'6':'गण ६ · तुदादि','7':'गण ७ · रुधादि','8':'गण ८ · तनादि','9':'गण ९ · क्र्यादि','10':'गण १० · चुरादि'}
SEC_SKT={'Passive':'कर्मणि · यक्','Intensive':'यङन्त','Desiderative':'सन्नन्त · सन्','Causative':'णिजन्त · णिच्'}

def esc(s): return html.escape(str(s or ''), quote=False)

def ç(s):  # restore Whitney ç from GRETIL ś for flat text
    return s.replace('ś','ç').replace('Ś','Ç')

def clean_flat(text):
    # drop the heading line, injected page-headers, collapse letter-spacing lightly
    lines = text.split('\n')[1:]
    out=[]
    for ln in lines:
        s=ln.strip()
        if not s: continue
        if re.search(r'ROOTS,?\s*VERB|AND\s+PRIMARY\s+DERIVATIVE|Supplement|INDEXES', s, re.I): continue
        out.append(s)
    s=' '.join(out)
    s=re.sub(r'\s+',' ',s)
    # join single-letter gaps: "s p h ṛ" -> "sphṛ" (heuristic: letter space letter)
    for _ in range(4):
        s=re.sub(r'(?<=[a-zāīūṛṝḷṅñṭḍṇśṣç]) (?=[a-zāīūṛṝḷṅñṭḍṇśṣç]\b)', '', s)
    return ç(s).strip()

# strip OCR-glued trailing English tokens before Devanāgarī conversion
def _clean_form_for_deva(f):
    # drop everything from an " etc" / "etcc" / "etcv" / "etcs" onward
    f = re.sub(r'\s*etcc?[vsb]?.*$', '', f)
    # drop trailing stray marker-shape ("v.+" "V.+" "B." etc) that leaked into f
    f = re.sub(r'\s+[VvBbSsCcEeUu]\.?\+?$', '', f)
    return f.strip()

def forms_html(lst):
    out=[]
    for it in lst:
        if not isinstance(it,dict): continue
        f=it.get('f',''); m=it.get('m',''); n=it.get('n'); d=it.get('doubt'); pr=it.get('pr'); tag=it.get('tag')
        deva=to_deva(_clean_form_for_deva(f))
        sup = f'<span class=p>{esc(m)}</span>' if m else ''
        if n: sup+=f'<span class=n>{esc(n)}</span>'
        q='?' if d else ''
        body=f'<span class=d>{esc(deva)}</span><span class=i>{esc(f)}{q}</span>{sup}'
        if tag: body+=f'<span class=tag>({esc(tag)})</span>'
        cls='fm'+(' nv' if not is_vedic(m) else '')+(' pr' if pr else '')
        out.append(f'<span class="{cls}">{"["+body+"]" if pr else body}</span>')
    return ' '.join(out)

def section_html(name, data):
    skt=CAT_SKT.get(name,'')
    head=f'<div class=cn>{esc(name)} <span class=cs>{esc(skt)}</span></div>'
    section_cls = 'cat' + (' grid' if name=='Derivatives' else '')
    if isinstance(data,list):
        return f'<div class="{section_cls}">{head}<div class=flist>{forms_html(data)}</div></div>'
    body=''
    for k,forms in data.items():
        sub=''
        mm=re.match(r'class (\d+)',k)
        if name=='Present' and mm: sub=PCLASS.get(mm.group(1),'')
        elif name=='Secondary': sub=SEC_SKT.get(k,'')
        label=f'<span class=sn>{esc(k)}:</span> <span class=ss>{esc(sub)}</span> ' if k!='forms' else ''
        body+=f'<div class=sub>{label}{forms_html(forms)}</div>'
    return f'<div class="{section_cls}">{head}{body}</div>'

ORDER=['Present','Perfect','Aorist','Future','Verbal','Secondary','Derivatives']

# tokens containing any of these are treated as Sanskrit and transliterated
IAST_MARKS=set('āīūṛṝḷṃḥṅñṭḍṇśṣçĀĪŪṚṜḶṂḤṄÑṬḌṆŚṢÇáéíóúŕÁÉÍÓÚŔàèìòù')

def _skt_pair(w):
    return f'<span class=d>{to_deva(w)}</span>&nbsp;<span class=i>{html.escape(w)}</span>'

WORD_CHARS = r'A-Za-zāīūṛṝḷṅñṭḍṇśṣçṃḥÁ-Ǘáéíóúŕ̀́̂̃'

def convert_sanskrit_in_prose(text):
    # One pass: split into word tokens and separators, flag each word.
    tokens = re.findall(r'[' + WORD_CHARS + r']+|[^' + WORD_CHARS + r']+', text)
    out = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        is_word = bool(re.match(r'^[' + WORD_CHARS + r']+$', t))
        if not is_word:
            # separator — check if it ends with "√" (possibly followed by digit+space)
            m = re.match(r'(.*?)(√\s*(?:\d\s*)?)$', t, re.S)
            if m and i+1 < len(tokens) and re.match(r'^[' + WORD_CHARS + r']+$', tokens[i+1]):
                out.append(html.escape(m.group(1)))
                out.append(m.group(2).replace(' ', '&nbsp;').replace('√', '√'))
                out.append(_skt_pair(tokens[i+1]))
                i += 2
                continue
            out.append(html.escape(t))
        else:
            if any(c in IAST_MARKS for c in t):
                out.append(_skt_pair(t))
            else:
                out.append(html.escape(t))
        i += 1
    return ''.join(out)

def structured_html(e):
    parts=[]
    secs=e.get('sections',{})
    for nm in ORDER:
        if nm in secs: parts.append(section_html(nm,secs[nm]))
    notes=''.join(f'<div class=note>{convert_sanskrit_in_prose(n)}</div>' for n in (e.get('notes') or []))
    see = f'<div class=xref>see √&nbsp;<span class=d>{to_deva(e.get("see",""))}</span>&nbsp;<span class=i>{esc(e.get("see",""))}</span></div>' if e.get('see') else ''
    return see+''.join(parts)+notes

# ---- two-pass matching: exact first, then fuzzy on residue ----
# Pre-compute ALL candidate rootkeys per block (all roots named after √, before the gloss)
def extract_root_keys(heading):
    # Everything after √ up to the first quote-mark or period (the gloss)
    m = re.search(r'√\s*(.+?)(?=[\'‘’"].*?[\'‘’"]|$)', heading)
    if not m: return []
    s = m.group(1)
    # Strip "see √ X" tails and parenthetical see-refs
    s = re.sub(r'\bsee\s+√.*$', '', s)
    s = re.sub(r'\([^)]*\)', '', s)
    # Split on commas (incl. lookalike ‚)
    parts = re.split(r'[,‚]', s)
    keys = []
    for p in parts:
        p = re.sub(r'^\s*\d+\s*', '', p).strip()  # drop homonym number
        if not p: continue
        k = rootkey(p)
        if k and k not in keys: keys.append(k)
    return keys

def is_see_stub(heading):
    # A heading that is ONLY a cross-reference (no gloss, no entry body expected).
    # Body-check: text after heading is short and only contains "see" matter.
    return re.search(r'\bsee\s+√', heading) is not None and "'" not in heading and "‘" not in heading

block_keys_all = [extract_root_keys(b['heading']) for b in blocks]
block_is_see = [is_see_stub(b['heading']) for b in blocks]
block_rks = [ks[0] if ks else '' for ks in block_keys_all]  # primary key (for page-footer lookup etc.)

# Pass 1: exact matches only, in order; try each candidate key.
# Skip see-stubs — they are redirects, not entries.
block_entries = [None] * len(blocks)
for i, keys in enumerate(block_keys_all):
    if block_is_see[i]: continue
    for k in keys:
        if k and pq.get(k):
            block_entries[i] = pq.popleft(k)
            break

# Pass 2: fuzzy fallback for unmatched blocks (still skip see-stubs)
for i, keys in enumerate(block_keys_all):
    if block_entries[i] is not None or block_is_see[i]: continue
    if not keys: continue
    # Also extract the heading's gloss to help tie-break
    gm = re.search(r"['‘’]([^'‘’]+)['‘’]", blocks[i]['heading'])
    heading_gloss = (gm.group(1).strip().lower() if gm else '')
    leftover = [k for k,_ in pq.items()]
    for src_key in keys:
        cands = difflib.get_close_matches(src_key, leftover, n=8, cutoff=0.6)
        if not cands: continue
        # Prefer same-first-letter AND same-gloss
        def score(c):
            q = pq.get(c)
            if not q: return (-1,-1)
            ent = q[0][1]
            cand_gloss = (ent.get('gloss') or '').strip().lower()
            glm = 1 if (heading_gloss and cand_gloss and heading_gloss == cand_gloss) else 0
            first = 1 if (src_key and c and c[0]==src_key[0]) else 0
            return (glm, first)
        cands_sorted = sorted(cands, key=score, reverse=True)
        pick = cands_sorted[0]
        if pq.get(pick):
            block_entries[i] = pq.popleft(pick)
            break

# ---- assemble records for all 907 ----
records=[]
for i,b in enumerate(blocks):
    m=re.match(r"√\s*(?:(\d)\s*)?([^,‚'‘’]+)", b['heading'])
    idx=m.group(1) if m else ''
    rk=block_rks[i]
    gm=re.search(r"['‘’]([^'‘’]+)['‘’]", b['heading'])
    gloss=ç(gm.group(1)) if gm else ''
    page=None
    e = block_entries[i]
    roots_disp=[]
    page_range = None
    if e:
        roots_disp=e.get('roots') or []
        gloss=e.get('gloss') or gloss
        status='structured'
        inner=structured_html(e)
        page_range = e.get('_pdf_page_range')
    elif block_is_see[i]:
        # Pure see-ref stub — show as a clean cross-reference, not as flat text.
        see_m = re.search(r'see\s+√\s*(?:(\d)\s*)?([^,‚\'‘’."]+?)(?=[.,]|$)', b['heading'])
        if see_m:
            target = ç(re.sub(r'\s+','', see_m.group(2)).strip())
            tgt_idx = see_m.group(1) or ''
            tgt_label = (tgt_idx+' '+target).strip()
            status='see'
            inner=f'<div class=xref>see √&nbsp;<span class=d>{to_deva(tgt_label)}</span>&nbsp;<span class=i>{esc(tgt_label)}</span></div>'
        else:
            status='flat'
            inner=f'<div class=rawtext>{convert_sanskrit_in_prose(clean_flat(b["text"]))}</div>'
    else:
        status='flat'
        inner=f'<div class=rawtext>{convert_sanskrit_in_prose(clean_flat(b["text"]))}</div>'
    # append the Whitney page footer (link into the PDF at the exact page)
    exact_page = None
    if root_page_q is not None and rk and root_page_q.get(rk):
        exact_page = root_page_q[rk].popleft()
    if exact_page is not None:
        inner += f'<div class=pageref>Open in Whitney 1885: <a href="whitney-roots-1885.pdf#page={exact_page}" target="_blank" rel="noopener">page {exact_page}</a></div>'
    elif page_range:
        a, b_ = page_range
        if a == b_:
            inner += f'<div class=pageref>Open in Whitney 1885: <a href="whitney-roots-1885.pdf#page={a}" target="_blank" rel="noopener">page {a}</a></div>'
        else:
            inner += f'<div class=pageref>Open in Whitney 1885: <a href="whitney-roots-1885.pdf#page={a}" target="_blank" rel="noopener">pages {a}–{b_}</a></div>'
    # heading roots in deva
    if not roots_disp and m: roots_disp=[ç(m.group(2))]
    deva=to_deva(roots_disp[0]) if roots_disp else ''
    records.append({
        'seq':b['seq'],'idx':idx,'roots':roots_disp,'deva':deva,'gloss':gloss,
        'status':status,'html':inner
    })

structured=sum(1 for r in records if r['status']=='structured')
seeref=sum(1 for r in records if r['status']=='see')
flatct=sum(1 for r in records if r['status']=='flat')
print(f'Records: {len(records)} | structured: {structured} | see-refs: {seeref} | flat: {flatct}')

# ---- emit SPA ----
DATA=json.dumps([{
 'q':(' '.join(r['roots'])+' '+r['deva']).lower(),
 'd':r['deva'],'r':(r['roots'][0] if r['roots'] else ''),'ix':r['idx'],
 'g':r['gloss'],'s':r['status'],'h':r['html'],'seq':r['seq']
} for r in records], ensure_ascii=False, separators=(',',':'))

HTML=r'''<!DOCTYPE html><html lang=en><head><meta charset=UTF-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Vedic dhātu lookup</title>
<meta name="description" content="A Devanāgarī-first, searchable browser for W. D. Whitney's The Roots, Verb-Forms and Primary Derivatives of the Sanskrit Language (1885). Sanskrit and Vedic verb roots, forms, and periods of attestation — with a Vedic-only filter.">
<meta name="keywords" content="Sanskrit, Vedic, dhatu, dhātu, roots, verb forms, Whitney, Devanagari, Devanāgarī, Sanskrit grammar, Vedic grammar, Ṛgveda, Rigveda, Atharvaveda, Brāhmaṇa, Pāṇini, Sanskrit reference, Sanskrit dictionary, Indology, digital humanities">
<meta property="og:title" content="Vedic dhātu lookup — Whitney's Roots, Devanāgarī Browser">
<meta property="og:description" content="A Devanāgarī-first, searchable edition of Whitney's Roots (1885) — every Sanskrit verb root and attested form, with a Vedic-only filter.">
<meta property="og:type" content="website">
<meta property="og:url" content="https://prithvi-diwanji.github.io/whitney-roots/">
<meta name="twitter:card" content="summary">
<script data-goatcounter="https://prithvi.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
<style>
@font-face{font-family:'Sanskrit 2020';src:url('Sanskrit2020.otf') format('opentype');unicode-range:U+0900-097F,U+1CD0-1CFF,U+A8E0-A8FF,U+200C-200D;font-display:swap}
body{font-family:-apple-system,"Noto Sans","Sanskrit 2020",sans-serif;margin:0;background:#faf8f3;color:#2a2a2a;line-height:1.55}
body.locked{overflow:hidden}
.wrap{max-width:1100px;margin:0 auto;padding:12px}
h1{color:#6b1e1e;font-size:1.5em;margin:0 0 4px}
.sub{color:#666;font-size:.9em;margin-bottom:12px}
.ctl{display:flex;gap:12px;align-items:center;margin-bottom:12px;padding:10px 12px;background:#fff;border:1px solid #c9b892;border-radius:6px;flex-wrap:wrap;font-size:.9em;position:sticky;top:0;z-index:5}
.ctl input[type=search]{flex:1 1 220px;padding:6px 10px;border:1px solid #c9b892;border-radius:4px;font-size:1em}
.ctl label{display:flex;align-items:center;gap:5px;cursor:pointer}
.cnt{color:#888;font-size:.85em}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px}
.cell{background:#fff;border:1px solid #e8dfc9;border-radius:4px;padding:6px 8px;cursor:pointer;border-left:3px solid #6b1e1e}
.cell.flat{background:#faf6ea;border-left-color:#d9cba6}
.cell:hover{background:#f5efe0}
.cell .d{color:#6b1e1e;font-size:1.05em;font-weight:500}
.cell .i{font-style:italic;color:#666;font-size:.8em;margin-left:4px}
.cell .ix{font-size:.7em;color:#999;vertical-align:super;margin-left:2px}
body.hd-deva .cell .d,body.hd-deva .fm .d{display:none}
body.hd-iast .cell .i,body.hd-iast .fm .i{display:none}
.view{display:none;position:fixed;inset:0;overflow-y:auto;background:#faf8f3;z-index:10;padding:12px}
.view.on{display:block}.vw{max-width:800px;margin:0 auto}
.nav button{color:#6b1e1e;background:none;border:none;cursor:pointer;font-size:1em;padding:0;margin-bottom:8px}
.vh{color:#6b1e1e;font-size:1.25em}.vh .d{font-size:1.3em;margin-right:8px}
.vg{font-style:italic;color:#666;margin-bottom:4px}.vm{font-size:.78em;color:#888;margin-bottom:12px}
.cat{background:#fff;border:1px solid #e8dfc9;border-radius:6px;padding:10px 12px;margin-bottom:8px}
.cn{font-weight:bold;color:#6b1e1e;margin-bottom:4px}.cs{font-weight:400;color:#888;font-size:.85em}
.sub{margin:4px 0}.sn{font-style:italic;color:#666;font-size:.9em}.ss{color:#999;font-size:.8em}
.fm{display:inline-block;margin:2px 8px 2px 0;white-space:nowrap}
.fm .d{color:#6b1e1e;font-size:1.05em}.fm .i{font-style:italic;color:#444;font-size:.9em;margin-left:3px}
.fm .p{font-size:.7em;color:#888;vertical-align:super;margin-left:2px}
.fm .n{font-size:.65em;color:#b08;vertical-align:super;margin-left:1px}
.fm .tag{font-size:.7em;color:#888;margin-left:2px}
.fm.pr{opacity:.72}
body.hd-ved .fm.nv .d{color:#d3ccc0}body.hd-ved .fm.nv .i{color:#dad4c8}body.hd-ved .fm.nv .p,body.hd-ved .fm.nv .n{color:#ddd7cb}
.note{background:#f5efe0;border-left:3px solid #c9b892;padding:6px 10px;margin-top:8px;font-size:.82em;color:#555;border-radius:4px}
.pageref{margin-top:16px;padding-top:8px;border-top:1px solid #e8dfc9;font-size:.78em;color:#888;font-style:italic;text-align:right}
.xref{color:#6b1e1e;background:#f5efe0;border-left:3px solid #c9b892;padding:8px 12px;border-radius:4px;margin-bottom:8px}
.xrefbanner{background:#fff8e1;border-left:3px solid #d4a017;padding:8px 12px;margin:0 0 12px;font-size:.88em;color:#555;border-radius:4px;line-height:1.5}
.rawtext{background:#faf6ea;border:1px solid #ecdfbf;border-radius:6px;padding:10px 12px;font-size:.95em;color:#333;line-height:1.7}
.tier{font-size:.72em;color:#a88;margin-bottom:10px}
.foot{margin-top:18px;padding:10px 12px;background:#f5efe0;border-left:3px solid #c9b892;border-radius:4px;font-size:.82em;color:#555;line-height:1.55}
.foot b{color:#6b1e1e}
.intro{background:#fff;border:1px solid #e8dfc9;border-radius:6px;padding:12px 16px;margin-bottom:14px;font-size:.92em;color:#444;line-height:1.6}
.intro p{margin:.4em 0}
.help{margin-left:auto;width:26px;height:26px;border-radius:50%;border:1px solid #c9b892;background:#fff;color:#6b1e1e;font-weight:bold;cursor:pointer;font-size:1em}
.help:hover{background:#f5efe0}
.modal{display:none;position:fixed;inset:0;background:rgba(40,30,20,.45);z-index:20;padding:20px;overflow-y:auto}
.modal.on{display:block}
.mbox{max-width:620px;margin:30px auto;background:#faf8f3;border-radius:8px;padding:18px 22px;box-shadow:0 8px 40px rgba(0,0,0,.3)}
.mbox h2{color:#6b1e1e;margin:0 0 8px;font-size:1.2em}
.mbox ul{margin:6px 0;padding-left:18px}.mbox li{margin:5px 0;line-height:1.5}
.mbox .x{float:right;cursor:pointer;color:#888;font-size:1.3em;line-height:1;border:none;background:none}
.mbox .k{color:#6b1e1e;font-weight:600}
.topnav{margin:0 0 14px;padding:8px 0;border-bottom:1px solid #e8dfc9;font-size:.9em}
.topnav a{color:#6b1e1e;margin-right:16px;text-decoration:none}
.topnav a:hover{text-decoration:underline}
.topnav a.dim{color:#c0b58e;cursor:not-allowed}
.topnav a.dim:hover{text-decoration:none}
.topnav a.here{font-weight:600;border-bottom:2px solid #6b1e1e;padding-bottom:3px}
h1.pagetitle{color:#6b1e1e;font-size:1.3em;margin:4px 0 8px}
.statusline{color:#888;font-size:.9em;margin:0 0 12px}
</style></head><body>
<div id=ix class=wrap>
<div class=topnav><a href="about.html">About</a><a class=here href="index.html">The Roots</a><a href="indexes.html">Indexes</a><a href="apparatus.html">Apparatus</a></div>
<h1 class=pagetitle>Vedic dhātu lookup</h1>
<p class=statusline><span id=stat></span> &nbsp;·&nbsp; Tap <b style="color:#6b1e1e">?</b> for how to read an entry.</p>
<div class=ctl>
<input type=search id=q placeholder="Search IAST or Devanagari…" autofocus>
<label><input type=checkbox id=fd checked> देवनागरी</label>
<label><input type=checkbox id=fi checked> IAST</label>
<span class=cnt id=cnt></span>
<button class=help id=help1 title="How to read an entry">?</button></div>
<div class=grid id=grid></div>
<div class=foot>
<b>Sources &amp; status.</b> Base text: the GRETIL accented edition of Whitney, with the structured entries transcribed from the scanned page images and checked against them. Every root is browsable; an entry opens either to the full structured view (sections, dated forms, Pāṇinian labels, Vedic toggle) or, where transcription is still in progress, to its cleaned source text. The structured set grows as that work continues.
</div>
</div>
<div id=vw class=view><div class=vw>
<div class=nav><button id=back>← All roots</button></div>
<div class=ctl id=vctl>
<label><input type=checkbox id=vd checked> देवनागरी</label>
<label><input type=checkbox id=vi checked> IAST</label>
<label id=vvl><input type=checkbox id=vv> Vedic only</label>
<span id=vnote style="display:none;color:#888;font-size:.85em">(flat text — Vedic highlighting not available for this entry)</span>
<button class=help id=help2 title="How to read an entry">?</button></div>
<h1 class=vh id=vh></h1><div class=vg id=vg></div><div class=vm id=vm></div>
<div id=vc></div></div></div>
<div class=modal id=modal><div class=mbox>
<button class=x id=mx>×</button>
<h2>How to read an entry</h2>
<ul>
<li>Every form appears in <span class=k>देवनागरी</span> with its IAST beside it — switch either script off with the toggles.</li>
<li>The small raised tag after a form is Whitney's <span class=k>period of attestation</span>: V.&nbsp;= Veda, RV.&nbsp;= Ṛgveda, AV.&nbsp;= Atharvaveda, B.&nbsp;= Brāhmaṇa, S.&nbsp;= Sūtra, U.&nbsp;= Upaniṣad, E.&nbsp;= epic, C.&nbsp;= classical (and combinations; <b>+</b> means "and later").</li>
<li>A form in <span class=k>[square brackets]</span> is prescribed by the grammarians but not actually found in any text — Whitney's own distinction, preserved here.</li>
<li><span class=k>?</span> is Whitney's mark of doubt; a small raised number is how many times a form occurs.</li>
<li>The <span class=k>Vedic-only</span> toggle keeps the Vedic forms in red and greys the rest.</li>
<li>Section headings carry their Pāṇinian equivalents — लट्, लिट्, लुङ्, लृट्, गण, यक्, णिच् — added for orientation.</li>
<li><span class=k>ç</span> is Whitney's letter for श् (palatal <i>ś</i>); his spelling is kept as printed.</li>
</ul>
</div></div>
<script>
const D=__DATA__;
const g=document.getElementById('grid');
g.innerHTML=D.map((e,k)=>`<div class="cell ${e.s}" data-k=${k}><span class=d>${e.d}</span><span class=i>${e.r}</span>${e.ix?'<span class=ix>'+e.ix+'</span>':''}</div>`).join('');
const cells=[...g.children];
document.getElementById('stat').textContent=D.filter(x=>x.s=='structured').length+' of '+D.length+' roots in full structured view; all browsable.';
function open(k,opts){opts=opts||{};const e=D[k];document.getElementById('vh').innerHTML=`<span class=d>${e.d}</span>√${e.r}${e.ix?'<sup>'+e.ix+'</sup>':''}`;
document.getElementById('vg').textContent=e.g||'';document.getElementById('vm').textContent='Whitney entry #'+(e.seq+1);
let xrefBanner='';
if(opts.fromRoot){
  const fr=opts.fromRoot; const fn=opts.fromN?' '+opts.fromN:'';
  xrefBanner=`<div class=xrefbanner>Whitney's √${fn}${fr} is a cross-reference to √${e.r}${e.ix?' '+e.ix:''} — showing √${e.r}'s entry.</div>`;
}
document.getElementById('vc').innerHTML=xrefBanner+e.h;document.getElementById('vw').classList.add('on');document.body.classList.add('locked');document.getElementById('vctl').style.display='flex';const struct=e.s=='structured';document.getElementById('vvl').style.display=struct?'flex':'none';document.getElementById('vnote').style.display=struct?'none':'inline';document.getElementById('vw').scrollTop=0;
// Push a history entry so the Android back button closes this overlay instead of leaving the site.
if(!opts.noPush){history.pushState({view:'entry',k:k},'','#'+k);}}
function shut(){if(document.getElementById('vw').classList.contains('on')){document.getElementById('vw').classList.remove('on');document.body.classList.remove('locked');}}
// Close overlay/modal on browser back; don't leave the site until the grid itself is the top of history.
window.addEventListener('popstate',function(ev){
  const st=ev.state;
  const m=document.getElementById('modal');
  if(st && st.view==='entry'){ if(D[st.k]) open(st.k,{noPush:true}); if(m) m.classList.remove('on'); }
  else if(st && st.view==='modal'){ /* modal is the top; nothing to do */ }
  else { shut(); if(m) m.classList.remove('on'); }
});
g.onclick=ev=>{const c=ev.target.closest('.cell');if(c)open(+c.dataset.k)};
document.getElementById('back').onclick=shut;
const cnt=document.getElementById('cnt');
function filt(){const s=document.getElementById('q').value.toLowerCase().trim();
document.body.classList.toggle('hd-deva',!document.getElementById('fd').checked);
document.body.classList.toggle('hd-iast',!document.getElementById('fi').checked);
let n=0;cells.forEach((c,k)=>{const ok=!s||D[k].q.includes(s);c.style.display=ok?'':'none';if(ok)n++});cnt.textContent=n+' / '+cells.length}
document.getElementById('q').oninput=filt;['fd','fi'].forEach(i=>document.getElementById(i).onchange=filt);
document.getElementById('vv').onchange=e=>document.body.classList.toggle('hd-ved',e.target.checked);
['vd','vi'].forEach(i=>document.getElementById(i).onchange=e=>{const w=i=='vd'?'hd-deva':'hd-iast';document.body.classList.toggle(w,!e.target.checked)});
filt();
// If opened with ?root=X [&n=N], find and open that root.
function _rkey(s){s=(s||'').toLowerCase().replace(/ç/g,'ś');s=s.normalize('NFD').replace(/\p{M}/gu,'');return s.replace(/[^a-z]/g,'');}
(function(){
  const sp=new URLSearchParams(location.search);
  const rp=sp.get('root'); if(rp){
    const n=sp.get('n');
    const fromRoot=sp.get('from');
    const fromN=sp.get('fromn');
    const opts=fromRoot?{fromRoot:fromRoot,fromN:fromN,noPush:true}:{noPush:true};
    const key=_rkey(rp);
    for(let k=0;k<D.length;k++){
      if(_rkey(D[k].r)===key && (!n || String(D[k].ix||'')===String(n))){ open(k,opts); return; }
    }
    for(let k=0;k<D.length;k++){ if(_rkey(D[k].r)===key){ open(k,opts); return; } }
  }
  if(location.hash){const k=+location.hash.slice(1);if(D[k])open(k,{noPush:true})}
})();
const modal=document.getElementById('modal');
function hhelp(){modal.classList.add('on');history.pushState({view:'modal'},'','');}
function hshut(){if(modal.classList.contains('on'))modal.classList.remove('on');}
document.getElementById('help1').onclick=hhelp;
document.getElementById('help2').onclick=hhelp;
document.getElementById('mx').onclick=()=>{hshut();history.back();};
modal.onclick=e=>{if(e.target==modal){hshut();history.back();}};
addEventListener('keydown',e=>{if(e.key=='Escape'){if(modal.classList.contains('on')){hshut();history.back();} else if(document.getElementById('vw').classList.contains('on')){history.back();}}});
</script></body></html>'''
open('whitney_browser.html','w').write(HTML.replace('__DATA__',DATA))
print('wrote whitney_browser.html', len(HTML))
