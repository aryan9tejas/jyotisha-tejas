"""Life reading: Rasi plus Navamsa interpretation from the rule library (rule_library/rules/*.csv, compiled into reading_data.py).
Rules are data. Conditions use a small whitelisted language (see rule_library/README.md)."""
import ast, re
from jh import core
from jh.consts import SIGNS, SIGN_LORD as LORD, EXALT_SIGN as EX, OWN_SIGNS as OWN
from jh import reading_data as D

D.HOUSES = {int(k): v for k, v in D.HOUSES.items()}

FUNCS = {'sign', 'house', 'house_moon', 'lagna', 'lord', 'owns', 'dignity', 'vargottama', 'combust', 'retro', 'conj', 'aspects',
         'kendra_from', 'nb_kendra', 'pair_rel', 'dispositor', 'dasa_lord', 'antar_lord', 'aspects_pl', 'house_from', 'planets_in',
         'orb', 'hsign', 'owned', 'nak', 'nak_lord', 'pada', 'lagna_nak', 'gana', 'yoni', 'count_in'}
_OK = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
       ast.In, ast.NotIn, ast.Call, ast.Name, ast.Load, ast.Constant, ast.Tuple, ast.List, ast.USub, ast.BinOp, ast.Add, ast.Sub)
_CODE = {}
PL = ['Sun', 'Moon', 'Mars', 'Mercury', 'Jupiter', 'Venus', 'Saturn', 'Rahu', 'Ketu']
ORD = {1: '1st', 2: '2nd', 3: '3rd'}
_o = lambda k: ORD.get(k, f'{k}th')


def _compile(expr):
    c = _CODE.get(expr)
    if c is None:
        t = ast.parse(expr, mode='eval')
        for n in ast.walk(t):
            if not isinstance(n, _OK) or (isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in FUNCS)) \
                    or (isinstance(n, ast.Name) and n.id not in FUNCS):
                raise ValueError('condition not allowed: ' + expr)
        c = _CODE[expr] = compile(t, '<rule>', 'eval')
    return c


def env_for(chart, jd=None):
    """Functions available to rule conditions. jd (optional) sets the date for dasa_lord() and antar_lord()."""
    d9 = core.varga_chart(chart, 9)
    asc1, asc9 = chart['asc']['sign'], d9['asc']
    pm = chart['pmap']
    path = []
    if jd is not None:
        from jh import dasa
        path = dasa.dasa_at(chart, jd, 2)

    def cs(p, ch='D1'):
        return pm[p]['sign'] if ch == 'D1' else d9['planets'][p]

    lag = lambda ch: asc1 if ch == 'D1' else asc9
    house = lambda p, ch='D1': (cs(p, ch) - lag(ch)) % 12 + 1

    def dignity(p, ch='D1'):
        if p not in EX:
            return 'other'
        s = cs(p, ch)
        return 'exalted' if EX[p] == s else 'debilitated' if (EX[p] + 6) % 12 == s else 'own' if s in OWN[p] else 'other'

    def aspects(p, h, ch='D1'):
        if p in ('Rahu', 'Ketu'):
            return False
        off = house(p, ch)
        return any((off + a - 2) % 12 + 1 == h for a in (7,) + {'Mars': (4, 8), 'Jupiter': (5, 9), 'Saturn': (3, 10)}.get(p, ()))

    ASPX = {'Mars': (4, 8), 'Jupiter': (5, 9), 'Saturn': (3, 10)}

    def aspects_pl(p, q, ch='D1'):
        """True if planet p aspects planet q (7th for all, Mars 4/8, Jupiter 5/9, Saturn 3/10, nodes do not aspect)."""
        if p == q or p in ('Rahu', 'Ketu'):
            return False
        return ((cs(q, ch) - cs(p, ch)) % 12 + 1) in (7,) + ASPX.get(p, ())

    def planets_in(h, ch='D1'):
        return tuple(p for p in PL if house(p, ch) == h)

    def nb_kendra(p):
        if dignity(p) != 'debilitated':
            return False
        disp = LORD[cs(p)]
        return any((pm[disp]['sign'] - ref) % 12 in (0, 3, 6, 9) for ref in (asc1, pm['Moon']['sign']))

    def orb(p, q):
        """Degrees between two planets in the Rasi chart when they share a sign, else 99."""
        if p == q or pm[p]['sign'] != pm[q]['sign']:
            return 99.0
        return abs(pm[p]['lon'] - pm[q]['lon'])

    mnak = D.NAKS.get(pm['Moon']['nak'], {})
    return dict(
        orb=orb, hsign=lambda h, ch='D1': SIGNS[(lag(ch) + h - 1) % 12],
        owned=lambda p: tuple(h for h in range(1, 13) if LORD[(asc1 + h - 1) % 12] == p),
        nak=lambda p: pm[p]['nak'], nak_lord=lambda p: pm[p]['nak_lord'], pada=lambda p: pm[p]['pada'],
        lagna_nak=lambda: chart['asc']['nak'], gana=lambda: mnak.get('gana', ''), yoni=lambda: mnak.get('yoni', ''),
        sign=lambda p, ch='D1': SIGNS[cs(p, ch)], house=house, house_moon=lambda p: (pm[p]['sign'] - pm['Moon']['sign']) % 12 + 1,
        lagna=lambda ch='D1': SIGNS[lag(ch)], lord=lambda h, ch='D1': LORD[(lag(ch) + h - 1) % 12],
        owns=lambda p, h, ch='D1': LORD[(lag(ch) + h - 1) % 12] == p, dignity=dignity,
        vargottama=lambda p: cs(p) == cs(p, 'D9'), combust=lambda p: bool(pm[p].get('combust')),
        retro=lambda p: bool(pm[p].get('retro')) and p not in ('Rahu', 'Ketu'),
        conj=lambda p, q, ch='D1': p != q and cs(p, ch) == cs(q, ch), aspects=aspects,
        kendra_from=lambda p, q, ch='D1': (cs(p, ch) - cs(q, ch)) % 12 in (0, 3, 6, 9), nb_kendra=nb_kendra,
        pair_rel=lambda: (asc9 - asc1) % 12 + 1, dispositor=lambda p, ch='D1': LORD[cs(p, ch)],
        dasa_lord=lambda: path[0]['lord'] if path else '', antar_lord=lambda: path[1]['lord'] if len(path) > 1 else '',
        aspects_pl=aspects_pl, planets_in=planets_in, count_in=lambda h, ch='D1': len(planets_in(h, ch)), house_from=lambda p, q, ch='D1': (cs(p, ch) - cs(q, ch)) % 12 + 1)


def _dig_label(p, s):
    if p not in EX:
        return ''
    return 'exalted' if EX[p] == s else 'debilitated' if (EX[p] + 6) % 12 == s else 'own sign' if s in OWN[p] else ''


_ASPX = {'Mars': (4, 8), 'Jupiter': (5, 9), 'Saturn': (3, 10)}


def _links(pos, lon=None):
    """Per planet: planets sharing its sign and planets that aspect it, in one chart (pos maps planet to sign).
    With lon (Rasi longitudes) the conjunct planets carry their separation in degrees."""
    out = {}
    for p in PL:
        w = [q for q in PL if q != p and pos[q] == pos[p]]
        if lon:
            w = [f'{q} ({abs(lon[p] - lon[q]):.1f}\u00b0)' for q in w]
        a = [q for q in PL if q not in ('Rahu', 'Ketu') and q != p and ((pos[p] - pos[q]) % 12 + 1) in (7,) + _ASPX.get(q, ())]
        out[p] = (w, a)
    return out


def _lk(w, a):
    t = []
    if w:
        t.append('with ' + ', '.join(w))
    if a:
        t.append('aspected by ' + ', '.join(a))
    return '; '.join(t) or '-'


def _facts(chart, d9, sec):
    pm = chart['pmap']
    L1 = _links({p: pm[p]['sign'] for p in PL}, {p: pm[p]['lon'] for p in PL})
    L9 = _links({p: d9['planets'][p] for p in PL})
    res = {'houses': [], 'planets': []}
    for ch, lg, pos in (('Rasi', chart['asc']['sign'], {p: pm[p]['sign'] for p in PL}), ('Navamsa', d9['asc'], {p: d9['planets'][p] for p in PL})):
        for h in sec['houses']:
            s = (lg + h - 1) % 12
            lp = LORD[s]
            row = {'chart': ch, 'house': h, 'area': D.HOUSES.get(h, ''), 'sign': SIGNS[s], 'planets': [p for p in PL if pos[p] == s],
                   'lord': lp, 'lord_house': (pos[lp] - lg) % 12 + 1, 'lord_sign': SIGNS[pos[lp]], 'lord_dig': _dig_label(lp, pos[lp])}
            res['houses'].append(row)
    for p in sec['planets']:
        r1, r9 = pm[p]['sign'], d9['planets'][p]
        res['planets'].append({'planet': p, 'rasi': f"{SIGNS[r1]}, {_o((r1 - chart['asc']['sign']) % 12 + 1)} house", 'rasi_dig': _dig_label(p, r1),
                               'navamsa': f"{SIGNS[r9]}, {_o((r9 - d9['asc']) % 12 + 1)} house", 'navamsa_dig': _dig_label(p, r9),
                               'rasi_links': _lk(*L1[p]), 'navamsa_links': _lk(*L9[p]), 'vargottama': r1 == r9, 'retro': bool(pm[p].get('retro')) and p not in ('Rahu', 'Ketu'), 'combust': bool(pm[p].get('combust'))})
    return res


def _timing(chart, jd, d9):
    from jh import dasa
    off = chart['meta']['tz_offset']
    path = dasa.dasa_at(chart, jd, 2)
    mds, _, _ = dasa.vimsottari_mds(chart)
    pm = chart['pmap']
    cur = path[0]['lord'] if path else None
    out = []
    for i, m in enumerate(mds):
        if m['end'] < jd:
            continue
        L = m['lord']
        s1, s9 = pm[L]['sign'], d9['planets'][L]
        out.append({'lord': L, 'start': core.fmt_local(m['start'], off, False)[:10], 'end': core.fmt_local(m['end'], off, False)[:10],
                    'now': L == cur and m['start'] <= jd, 'theme': D.DASA_THEMES.get(L, ''),
                    'rasi': f"{SIGNS[s1]}, {_o((s1 - chart['asc']['sign']) % 12 + 1)} house" + (f", {_dig_label(L, s1)}" if _dig_label(L, s1) else ''),
                    'navamsa': f"{SIGNS[s9]}" + (f", {_dig_label(L, s9)}" if _dig_label(L, s9) else '')})
        if len(out) >= 5:
            break
    return {'current': [{'level': p['level'], 'lord': p['lord'], 'start': p['start'][:10], 'end': p['end'][:10]} for p in path], 'periods': out}


def pn(rules, chs):
    """(positive weight, negative weight) of the scored rules (tone + or -) that apply to the chart(s) in chs."""
    p = sum(r['w'] for r in rules if r['chart'] in chs and r['tone'] == '+')
    n = sum(r['w'] for r in rules if r['chart'] in chs and r['tone'] == '-')
    return p, n


def pattern(p1, n1, p9, n9, cfg):
    """D1 vs D9 pattern. Strong needs a net score at the threshold and positives at least double the negatives."""
    S, W, P = cfg['strong_threshold'], cfg['weak_threshold'], cfg['patterns']
    s1 = p1 - n1 >= S and p1 >= 2 * n1
    s9 = p9 - n9 >= S and p9 >= 2 * n9
    d1, d9 = p1 - n1, p9 - n9
    return (P['both_strong'] if s1 and s9 else P['d9_strong'] if s9 else P['d1_strong'] if s1
            else P['both_weak'] if d1 <= W and d9 <= W else P['default'])


_TOK = re.compile(r'\{(nl|nak|lord):([A-Za-z0-9]+)\}')
_PQ = re.compile(r"'(Sun|Moon|Mars|Mercury|Jupiter|Venus|Saturn|Rahu|Ketu)'")
_LQ = re.compile(r"lord\((\d+)(?:\s*,\s*'D9')?\)")
_INV = {}


def _fill(text, env):
    """Replace {nl:Venus} (star lord), {nak:Venus} (nakshatra) and {lord:7} (house lord) in rule text."""
    if '{' not in text:
        return text

    def f(m):
        k, a = m.groups()
        try:
            return str(env['nak_lord'](a) if k == 'nl' else env['nak'](a) if k == 'nak' else env['lord'](int(a)))
        except Exception:
            return m.group(0)
    return _TOK.sub(f, text)


def _involved(r, env):
    """Planets a rule is about: named planets in its condition plus the lords it refers to, resolved for this chart."""
    c = _INV.get(r['id'])
    if c is None:
        cond = r['cond']
        lords = [(int(m.group(1)), 'D9' if "'D9'" in m.group(0) else 'D1') for m in _LQ.finditer(cond)]
        c = _INV[r['id']] = (set(_PQ.findall(cond)), lords, 'nak_lord' in cond)
    pls, lords, star = c
    out = set(pls)
    for h, ch in lords:
        out.add(env['lord'](h, ch))
    if star:
        out |= {env['nak_lord'](p) for p in pls}
    return out


def _hits(chart, jd):
    env = env_for(chart, jd)
    d9 = core.varga_chart(chart, 9)
    hits = []
    for r in D.RULES:
        try:
            if bool(eval(_compile(r['cond']), {'__builtins__': {}}, env)):
                hits.append(r)
        except Exception:
            continue
    return env, d9, hits


FRIEND = {'Sun': (('Moon', 'Mars', 'Jupiter'), ('Venus', 'Saturn')), 'Moon': (('Sun', 'Mercury'), ()), 'Mars': (('Sun', 'Moon', 'Jupiter'), ('Mercury',)),
          'Mercury': (('Sun', 'Venus'), ('Moon',)), 'Jupiter': (('Sun', 'Moon', 'Mars'), ('Mercury', 'Venus')), 'Venus': (('Mercury', 'Saturn'), ('Sun', 'Moon')),
          'Saturn': (('Mercury', 'Venus'), ('Sun', 'Moon', 'Mars'))}
GOOD_AXIS = {(1, 1): 'conjunct', (4, 10): 'kendra', (10, 4): 'kendra', (7, 7): 'kendra', (5, 9): 'trikona', (9, 5): 'trikona', (3, 11): 'gains', (11, 3): 'gains'}
BAD_AXIS = {(6, 8): '6/8', (8, 6): '6/8', (2, 12): '2/12', (12, 2): '2/12'}
NATURE = {'yogakaraka': 'a yogakaraka for this lagna (owns both a kendra and a trikona), so its periods tend to lift status and opportunity',
          'benefic': 'a functional benefic for this lagna (owns a trikona), so its periods tend to be supportive',
          'challenging': 'a functionally demanding planet for this lagna (owns a dusthana without a trikona), so its periods ask for effort and care',
          'mixed': 'a mixed-nature planet for this lagna, with results that depend on its placement and condition'}


def _nature(own):
    t = set(own)
    if t & {5, 9} and t & {4, 7, 10}:
        return 'yogakaraka'
    if t & {1, 5, 9} and not t & {6, 8, 12}:
        return 'benefic'
    if t & {6, 8, 12} and not t & {1, 5, 9}:
        return 'challenging'
    return 'mixed'


def _owns_txt(o):
    if not o:
        return ' and owns no house (a node, so it acts through its sign lord)'
    return ' and owns the ' + ' and '.join(_o(x) for x in o) + (' houses' if len(o) > 1 else ' house')


def _profile(chart, d9, env, p):
    pm = chart['pmap']
    lag = chart['asc']['sign']
    s1, s9 = pm[p]['sign'], d9['planets'][p]
    own = [h for h in range(1, 13) if LORD[(lag + h - 1) % 12] == p]
    h = (s1 - lag) % 12 + 1
    disp = LORD[s1]
    sl = pm[p]['nak_lord']
    slh = (pm[sl]['sign'] - lag) % 12 + 1
    node = p in ('Rahu', 'Ketu')
    base = own if not node else [x for x in range(1, 13) if LORD[(lag + x - 1) % 12] == disp]
    nat = _nature(base)
    w1 = [x for x in PL if x != p and pm[x]['sign'] == s1]
    w9 = [x for x in PL if x != p and d9['planets'][x] == s9]
    a1 = [x for x in PL if x not in ('Rahu', 'Ketu') and x != p and ((s1 - pm[x]['sign']) % 12 + 1) in (7,) + _ASPX.get(x, ())]
    a9 = [x for x in PL if x not in ('Rahu', 'Ketu') and x != p and ((s9 - d9['planets'][x]) % 12 + 1) in (7,) + _ASPX.get(x, ())]
    cond = [x for x in (_dig_label(p, s1), 'retrograde' if pm[p].get('retro') and not node else '', 'combust' if pm[p].get('combust') else '') if x]
    lk = lambda w, a: _lk(w, a)
    areas = [f"{_o(x)} house ({D.HOUSES.get(x, '')})" for x in own]
    if h not in own:
        areas.append(f"{_o(h)} house ({D.HOUSES.get(h, '')}) by placement")
    if node:
        areas = [f"{_o(h)} house ({D.HOUSES.get(h, '')}) by placement"] + [f"{_o(x)} house ({D.HOUSES.get(x, '')}) through its sign lord {disp}" for x in base]
    areas = list(dict.fromkeys(areas))
    return {'lord': p, 'owns': own, 'house': h, 'sign': SIGNS[s1], 'condition': ', '.join(cond) or 'no special dignity',
            'links_rasi': lk(w1, a1), 'navamsa': f"{SIGNS[s9]}, {_o((s9 - d9['asc']) % 12 + 1)} house" + (f", {_dig_label(p, s9)}" if _dig_label(p, s9) else ''),
            'links_navamsa': lk(w9, a9), 'vargottama': s1 == s9, 'nature': nat, 'nature_text': _nature_text(p, node, disp, nat, base, s1, h, own),
            'areas': areas, 'route': f"{pm[p]['nak']} nakshatra, pada {pm[p]['pada']}, ruled by {sl}" + (' (its own star: results arrive directly)' if sl == p else f", which stands in the {_o(slh)} house" + (_owns_txt([y for y in range(1, 13) if LORD[(lag + y - 1) % 12] == sl])) + ('; the delivery tends to run through foreign, distant or behind-the-scenes channels' if slh == 12 else '')),
            'sign_i': s1}


_HKIND = {1: 'the lagna', 2: 'a wealth house', 3: 'an upachaya house', 4: 'a kendra', 5: 'a trikona', 6: 'a dusthana', 7: 'a kendra', 8: 'a dusthana', 9: 'a trikona', 10: 'a kendra', 11: 'an upachaya and gains house', 12: 'a dusthana'}


def _own_desc(hs):
    bits = [f"the {_o(x)} ({_HKIND[x]})" for x in hs]
    return 'it owns ' + (bits[0] if len(bits) == 1 else ' and '.join(bits)) if bits else ''


def _strength(p, s1, s9):
    """Strong, weak or neither, from dignity in the Rasi and Navamsa. Returns (kind, phrase)."""
    d1, d9 = _dig_label(p, s1), _dig_label(p, s9)
    parts = []
    if d1:
        parts.append(f"{d1} in the Rasi")
    if d9 and d9 != d1:
        parts.append(f"{d9} in the Navamsa")
    if s1 == s9:
        parts.append('vargottama')
    ph = ', '.join(parts)
    strong = d1 in ('exalted', 'own sign') or d9 == 'exalted' or (s1 == s9 and d1 != 'debilitated')
    weak = (d1 == 'debilitated' and d9 != 'exalted' and s1 != s9) or (d9 == 'debilitated' and d1 not in ('exalted', 'own sign'))
    if d1 == 'debilitated' and d9 == 'exalted':
        return 'mixed', ph
    return ('strong' if strong and not weak else 'weak' if weak else ''), ph


_NADJ = {'yogakaraka': ('a yogakaraka', 'its periods tend to lift status and opportunity'), 'benefic': ('a functional benefic', 'its periods tend to be supportive'),
         'challenging': ('a functionally demanding planet', 'its periods ask for effort and care'), 'mixed': ('a mixed-nature planet', 'its results depend on its placement and condition')}


def _nature_text(p, node, disp, nat, base, s1, h, own):
    adj, tail = _NADJ[nat]
    lead = f"{p} acts through its sign lord {disp}, which is " if node else f"{p} is "
    ho = base if node else own
    d = _own_desc(ho)
    return f"{lead}{adj} for this lagna" + (f": {d}, so {tail}" if d else f", so {tail}")


def _relation(pm, a, b):
    """Tone of sub-period lord b inside main period lord a, from their placement axis and natural friendship."""
    r1 = (pm[b]['sign'] - pm[a]['sign']) % 12 + 1
    r2 = (pm[a]['sign'] - pm[b]['sign']) % 12 + 1
    ax = (r1, r2)
    good, bad = GOOD_AXIS.get(ax), BAD_AXIS.get(ax)
    fr = en = False
    if a in FRIEND and b in FRIEND:
        fr, en = b in FRIEND[a][0], b in FRIEND[a][1]
    if a == b:
        return 'Supportive', f'{a} sub-period within its own main period: the main themes are concentrated and undiluted.'
    where = f"{b} stands {_o(r1)} from {a} and {a} stands {_o(r2)} from {b}"
    rel = ' They are natural friends.' if fr else ' They are natural rivals.' if en else ''
    if bad:
        tone = 'Mixed' if fr else 'Demanding'
        return tone, f"{where} (a {bad} relationship, which tends to bring friction or extra effort).{rel}"
    if good:
        tone = 'Mixed' if en else 'Supportive'
        return tone, f"{where} ({'same sign' if good == 'conjunct' else good} link, which tends to support cooperation).{rel}"
    tone = 'Supportive' if fr and not en else 'Demanding' if en else 'Mixed'
    return tone, f"{where}: a neutral placement axis, so results follow the condition of each planet.{rel}"


def _surfacing(hits, env, lords, limit=5, must=None):
    """Natal rules that involve the period lords, ranked: both lords first, then weight, then your own notes."""
    L = set(lords)
    rows = []
    for r in hits:
        if r['chart'] == 'DASA' or r['tone'] == '0':
            continue
        inv = _involved(r, env)
        k = len(L & inv)
        if k and (must is None or must in inv):
            rows.append((-k, -r['w'], 0 if r['tier'] == 'user-notes' else 1, r['id'], r))
    rows.sort(key=lambda x: x[:4])
    out = {'supportive': [], 'testing': [], 'mixed': [], 'foreign': []}
    cnt = {'supportive': 0, 'testing': 0, 'mixed': 0, 'foreign': 0}
    for _, _, _, _, r in rows:
        g = 'foreign' if r['id'].startswith('FOR-') else {'+': 'supportive', '-': 'testing', '~': 'mixed'}[r['tone']]
        cnt[g] += 1
        if len(out[g]) < limit:
            out[g].append({'id': r['id'], 'chart': r['chart'], 'text': _fill(r['text'], env), 'tier': r['tier'], 'src': r['src'], 'status': r['status']})
    return out, cnt


def _transit(chart, jd, lords):
    try:
        from jh import transit
        snap = transit.snapshot(chart, jd)
    except Exception:
        return []
    pm = chart['pmap']
    lag = chart['asc']['sign']
    lines = []
    for row in snap['rows']:
        P = row['planet']
        if P not in ('Jupiter', 'Saturn'):
            continue
        s = row['sign_idx']
        bits = []
        for L in lords:
            ls = pm[L]['sign']
            if s == ls:
                bits.append(f'joins natal {L}')
            elif ((ls - s) % 12 + 1) in (7,) + _ASPX.get(P, ()):
                bits.append(f'aspects natal {L}')
            ho = [x for x in range(1, 13) if LORD[(lag + x - 1) % 12] == L and (lag + x - 1) % 12 == s]
            if ho:
                bits.append(f'moves through a house owned by {L}')
        lines.append(f"Transit {P} is in {row['sign']} ({_o(row['house_lagna'])} house from the lagna)" + (': ' + '; '.join(dict.fromkeys(bits)) + ', which can bring this period\'s themes to the surface.' if bits else '. No direct link to these period lords right now.'))
    return lines


def _period(chart, d9, env, hits, jd, off, lord, start, end, level, parent=None, lim=5):
    pm = chart['pmap']
    prof = _profile(chart, d9, env, lord)
    sup, cnt = _surfacing(hits, env, [lord] + ([parent] if parent else []), lim, lord if parent else None)
    row = {'level': level, 'lord': lord, 'start': core.fmt_local(start, off, False)[:10], 'end': core.fmt_local(end, off, False)[:10],
           'now': start <= jd < end, 'past': end <= jd, 'theme': D.DASA_THEMES.get(lord, ''), 'guidance': D.DASA_GUIDE.get(lord, ''),
           'areas': prof['areas'], 'route': prof['route'], 'condition': prof['condition'], 'nature': prof['nature_text'],
           'rasi': f"{prof['sign']}, {_o(prof['house'])} house", 'rasi_links': prof['links_rasi'], 'navamsa': prof['navamsa'], 'navamsa_links': prof['links_navamsa'],
           'vargottama': prof['vargottama'], 'surfacing': sup, 'counts': cnt}
    kind, ph = _strength(lord, pm[lord]['sign'], d9['planets'][lord])
    if kind == 'strong' and prof['nature'] == 'mixed':
        row['nature'] += f", and here it is strong ({ph}), which supports its delivery"
    elif kind == 'weak' and prof['nature'] == 'mixed':
        row['nature'] += f", and here it is weak ({ph}), which weakens its delivery"
    if parent:
        row['tone'], row['tone_text'] = _relation(pm, parent, lord)
        tn = row['tone']
        if kind == 'strong':
            row['tone_label'] = {'Demanding': f"Demanding, but strongly delivered ({ph}): the effort and expense tend to pay off.",
                                 'Mixed': f"Mixed, leaning positive: {lord} is strong ({ph}).",
                                 'Supportive': f"Supportive and strongly placed ({ph})."}[tn]
        elif kind == 'weak':
            row['tone_label'] = {'Demanding': f"Demanding, and {lord} is weakly placed ({ph}): extra care is needed.",
                                 'Mixed': f"Mixed, leaning demanding: {lord} is weakly placed ({ph}).",
                                 'Supportive': f"Supportive, but {lord} is weakly placed ({ph}): help comes with effort or delay."}[tn]
        elif kind == 'mixed':
            row['tone_label'] = f"{tn}; {lord} is weak in the Rasi but exalted in the Navamsa ({ph}): results improve with time."
    return row


def _dasa(chart, jd, env, d9, hits, scope='full'):
    from jh import dasa
    off = chart['meta']['tz_offset']
    mds, _, _ = dasa.vimsottari_mds(chart)
    path = dasa.dasa_at(chart, jd, 2)
    cur = path[0]['lord'] if path else None
    out = []
    idx = next((i for i, m in enumerate(mds) if m['start'] <= jd < m['end']), None)
    if idx is None:
        return {'periods': [], 'transit': []}
    for k, m in enumerate(mds[idx:idx + 2]):
        L = m['lord']
        md = _period(chart, d9, env, hits, jd, off, L, m['start'], m['end'], 'Mahadasa', None, 6)
        subs = dasa.sub_periods(L, m['start'], m['end'] - m['start'])
        ads = [_period(chart, d9, env, hits, jd, off, a['lord'], a['start'], a['end'], 'Antardasa', L, 4 if k == 0 else 2) for a in subs] if (scope == 'full' or k == 0) else []
        md['antardasas'] = ads if scope == 'full' else [a for a in ads if a['now']]
        out.append(md)
    if scope != 'full':
        out = out[:1]
    lords = [cur] + ([path[1]['lord']] if len(path) > 1 else [])
    return {'periods': out, 'current': {'md': cur, 'ad': path[1]['lord'] if len(path) > 1 else None}, 'transit': _transit(chart, jd, lords)}


def dasa_reading(chart, jd, tz, when_label):
    env, d9, hits = _hits(chart, jd)
    r = _dasa(chart, jd, env, d9, hits, 'full')
    r.update({'when': when_label, 'name': chart['meta'].get('name', ''), 'lagna': SIGNS[chart['asc']['sign']], 'moon': SIGNS[chart['pmap']['Moon']['sign']],
              'nakshatra': chart['pmap']['Moon']['nak']})
    return r


_LINK = re.compile(r'^(CJ|CJN|AS|ASN)-|-(CONJ|ASP)-')


def _tail(t):
    return t.split(': ', 1)[1] if ': ' in t else t


def _bare(t):
    if ' in the Rasi' not in t:
        t = t.replace(' in the Navamsa:', ':').replace(' in the Navamsa 7th', ' in the 7th')
    return t.replace(' on the inner side', '')


def _cap(t):
    return t[:1].upper() + t[1:]


def _label(t):
    x = _tail(t)
    for sep in ('. ', '; '):
        x = x.split(sep)[0]
    x = x.rstrip('.')
    if len(x) > 72:
        cut = x[:72].rfind(', ')
        x = x[:cut] if cut > 30 else x[:72].rsplit(' ', 1)[0]
    return _cap(x)


def _rank(r):
    return (-r['w'], 1 if r.get('tpl') else 0, 0 if r['tier'] == 'user-notes' else 1, r['id'])


def _bullets(rows, env, n_plain=4, n_links=4):
    """Merge matched rules of one chart into a few readable bullets: placements first, then one merged line for conjunctions and aspects."""
    plain = sorted([r for r in rows if not _LINK.search(r['id'])], key=_rank)[:n_plain]
    links = sorted([r for r in rows if _LINK.search(r['id']) and r['tone'] != '0'], key=lambda r: (0 if r['tone'] in '+-' else 1,) + _rank(r))[:n_links]
    links = [r for r in links if r['tone'] != '0']
    out = []
    for i in range(0, len(plain), 2):
        out.append(' '.join(_cap(_bare(_fill(r['text'], env))) for r in plain[i:i + 2]))
    if links:
        parts = []
        for r in links:
            t = _bare(_fill(r['text'], env)).rstrip('.')
            h, _, b = t.partition(': ')
            if ' aspects ' in h or ' aspected ' in h:
                parts.append(f"{h}, {b.replace('adds ', 'adding ', 1)}" if b.startswith('adds ') else f'{h} ({b})')
            else:
                parts.append(f'{h} ({b})')
        out.append('Conjunctions and aspects: ' + '; '.join(parts) + '.')
    return out


_KPH = {1: 'drawn into the self and personal initiative', 2: 'tied to speech, resources and family', 3: 'built through effort, skill and communication', 4: 'anchored in home, learning and inner peace',
        5: 'channelled through creativity, intelligence and merit', 6: 'worked out through service, effort and overcoming friction', 7: 'worked out through partnerships and public dealings',
        8: 'deepened through transformation, research and shared resources', 9: 'supported by fortune, mentors and belief', 10: 'expressed in career and public standing',
        11: 'rewarded through gains, networks and ambitions', 12: 'played out privately, abroad or behind the scenes'}
_GOODH = (1, 4, 5, 7, 9, 10)
_DUSTH = (6, 8, 12)
_BENEF = ('Jupiter', 'Venus', 'Mercury', 'Moon')


def _lh_rest(h, k, ch):
    """The part of the stored lord-placement rule after the colon, so the house reading reuses the library wording."""
    rid = f"LH-{h:02d}-{k:02d}" if ch == 'D1' else f"N9L-{h:02d}-{k:02d}"
    for r in D.RULES:
        if r['id'] == rid:
            t = r['text']
            return t.split(': ', 1)[1].rstrip('.') if ': ' in t else ''
    return ''


def _house_reading(env, h, ch):
    """One house read through its sign, its occupants, its lord and the aspects it receives. Returns (text, tone, label)."""
    area = D.HOUSES.get(h, '')
    sign = env['hsign'](h, ch)
    flav = getattr(D, 'SIGNFLAV', {}).get(sign, '')
    occ = list(env['planets_in'](h, ch))
    lord = env['lord'](h, ch)
    k = env['house'](lord, ch)
    sg = env['sign'](lord, ch)
    dg = env['dignity'](lord, ch)
    cond = []
    if dg in ('exalted', 'debilitated'):
        cond.append(dg)
    elif dg == 'own' and k != h:
        cond.append('in its own sign')
    if ch == 'D1':
        if env['retro'](lord):
            cond.append('retrograde')
        if env['combust'](lord):
            cond.append('combust')
        if env['vargottama'](lord):
            cond.append('vargottama')
    asp = [p for p in PL if p not in ('Rahu', 'Ketu') and p not in occ and p != lord and env['aspects'](p, h, ch)]
    lord_asp = lord in [p for p in PL if p not in ('Rahu', 'Ketu')] and env['aspects'](lord, h, ch) and k != h
    head = f"{_o(h)} house ({area}) is {sign}: {flav}." if flav else f"{_o(h)} house ({area}) is {sign}."
    occt = (' ' + (occ[0] if len(occ) == 1 else ', '.join(occ[:-1]) + ' and ' + occ[-1]) + (' sits' if len(occ) == 1 else ' sit') + ' here.') if occ else ' No planet sits here, so its lord carries the results.'
    where = f"stands in the {_o(k)} ({sg})" if k != h else f"stays in its own house ({sg})"
    lt = f" Its lord, {lord}, {where}" + (f", {', '.join(cond)}" if cond else '')
    rest = _lh_rest(h, k, ch)
    if k == h:
        rest = f"the house is self-sustaining and its themes of {area} are expressed directly"
    elif not rest:
        rest = f"the area of {area} is {_KPH[k]}"
    lt += f", so {rest[0].lower() + rest[1:]}."
    at = (' It is aspected by ' + ' and '.join(asp) + '.') if asp else ''
    if lord_asp:
        at += f" {lord} also looks back at it."
    strong = dg in ('exalted', 'own') or (ch == 'D1' and env['vargottama'](lord) and dg != 'debilitated')
    cancelled = dg == 'debilitated' and (env['dignity'](lord, 'D9') == 'exalted' if ch == 'D1' else False)
    weak = (dg == 'debilitated' and not cancelled) or (ch == 'D1' and env['combust'](lord))
    sc = (2 if strong else 0) - (2 if weak else 0) + (1 if k in _GOODH or k in (3, 11) else 0) - (1 if k in _DUSTH and not strong else 0)
    if 'Jupiter' in asp or 'Jupiter' in occ:
        sc += 1
    if k in _DUSTH and strong:
        v = "Although the lord stands in a dusthana, its strength turns the placement into an asset, with results earned through effort and service."
        tone, lab = '~', 'supported by a strong lord placed in a dusthana, with effort'
    elif sc >= 2:
        v, tone, lab = "Overall this house is well supported and tends to deliver with less friction.", '+', 'well supported'
    elif sc == 1:
        v, tone, lab = "Overall this house is modestly supported.", '+', 'modestly supported'
    elif sc == 0:
        v, tone, lab = "Overall the house is mixed, and results depend on effort and timing.", '~', 'mixed, depends on effort and timing'
    else:
        v, tone, lab = "Overall this house asks for effort, and results come through testing.", '-', 'asks for effort'
    if cancelled:
        v += ' The lord\'s weakness is eased by its Navamsa strength.'
    return f"{head}{occt}{lt}{at} {v}", tone, f"{_o(h)} house ({area}): {lab}"



def _report(mine, env, pat_text, houses=()):
    d1 = [r for r in mine if r['chart'] == 'D1']
    d9 = [r for r in mine if r['chart'] == 'D9']
    bo = sorted([r for r in mine if r['chart'] == 'BOTH'], key=_rank)[:3]
    uniq = lambda xs: list(dict.fromkeys(xs))
    pick = lambda tones, n: uniq([_label(_fill(r['text'], env)) for r in sorted([x for x in mine if x['tone'] in tones], key=lambda x: (1 if _LINK.search(x['id']) else 0,) + _rank(x))])[:n]
    combined = ' '.join([_cap(_bare(_fill(r['text'], env))) for r in bo] + ([pat_text] if pat_text else []))
    hr = {ch: [_house_reading(env, h, ch) for h in houses] for ch in ('D1', 'D9')}
    top = lambda ch: [x[0] for x in hr[ch]]
    lab = lambda t: [x[2] for x in hr['D1'] if x[1] in t]
    return {'rasi': top('D1') + _bullets(d1, env), 'navamsa': top('D9') + _bullets(d9, env, 3, 3), 'combined': combined,
            'strengths': (lab('+') + pick('+', 4))[:6], 'watch': (lab('-') + pick('-', 4))[:6], 'mixed': (lab('~') + pick('~', 3))[:5]}


def build(chart, jd, tz, when_label):
    env, d9, hits = _hits(chart, jd)
    cfg = D.CONFIG
    sections = []
    for sec in D.SECTIONS:
        pls = set(sec.get('planets', []))
        mine = [r for r in hits if sec['id'] in r['sec'] or (r['id'].startswith('PH-') and r['id'].split('-')[1].title() in pls)]
        hs = tuple(sec.get('houses', []))
        covered = {f"LH-{h:02d}-" for h in hs} | {f"N9L-{h:02d}-" for h in hs}
        shown = [r for r in mine if not any(r['id'].startswith(c) for c in covered)]
        (p1, n1), (p9, n9) = pn(mine, ('D1', 'BOTH')), pn(mine, ('D9', 'BOTH'))
        pat = pattern(p1, n1, p9, n9, cfg)
        item = lambda r: {'id': r['id'], 'chart': r['chart'], 'text': _fill(r['text'], env), 'tier': r['tier'], 'src': r['src'], 'status': r['status'], 'w': r['w']}
        grp = lambda tones: [item(r) for r in sorted([x for x in mine if x['tone'] in tones], key=lambda x: (-x['w'], x['id']))]
        s = {'id': sec['id'], 'title': sec['title'], 'question': sec['q'], 'pattern': pat, 'pattern_text': cfg.get('pattern_text', {}).get(pat, ''),
             'strengths': grp('+'), 'growth': grp('-'), 'mixed': grp('~'), 'notes': grp('0'), 'facts': _facts(chart, d9, sec),
             'report': _report(shown, env, cfg.get('pattern_text', {}).get(pat, ''), hs)}
        if sec['id'] == 12:
            s['timing'] = _timing(chart, jd, d9)
            try:
                s['timing']['now'] = _dasa(chart, jd, env, d9, hits, 'now')
            except Exception:
                s['timing']['now'] = {'periods': [], 'transit': []}
        sections.append(s)
    pr = env['pair_rel']()
    m = chart['pmap']['Moon']
    return {'when': when_label, 'name': chart['meta'].get('name', ''),
            'basics': {'rasi_lagna': SIGNS[chart['asc']['sign']], 'navamsa_lagna': SIGNS[d9['asc']], 'pair': pr, 'moon': SIGNS[m['sign']], 'nakshatra': m['nak'],
                       'lagna_nakshatra': chart['asc']['nak'], 'gana': D.NAKS.get(m['nak'], {}).get('gana', ''), 'yoni': D.NAKS.get(m['nak'], {}).get('yoni', '')},
            'glance': [{'id': s['id'], 'title': s['title'], 'pattern': s['pattern']} for s in sections], 'sections': sections,
            'matched': len(hits), 'rules': len(D.RULES)}
