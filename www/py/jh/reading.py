"""Life reading: Rasi plus Navamsa interpretation from the rule library (rule_library/rules/*.csv, compiled into reading_data.py).
Rules are data. Conditions use a small whitelisted language (see rule_library/README.md)."""
import ast
from jh import core
from jh.consts import SIGNS, SIGN_LORD as LORD, EXALT_SIGN as EX, OWN_SIGNS as OWN
from jh import reading_data as D

FUNCS = {'sign', 'house', 'house_moon', 'lagna', 'lord', 'owns', 'dignity', 'vargottama', 'combust', 'retro', 'conj', 'aspects',
         'kendra_from', 'nb_kendra', 'pair_rel', 'dispositor', 'dasa_lord', 'antar_lord'}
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

    def nb_kendra(p):
        if dignity(p) != 'debilitated':
            return False
        disp = LORD[cs(p)]
        return any((pm[disp]['sign'] - ref) % 12 in (0, 3, 6, 9) for ref in (asc1, pm['Moon']['sign']))

    return dict(
        sign=lambda p, ch='D1': SIGNS[cs(p, ch)], house=house, house_moon=lambda p: (pm[p]['sign'] - pm['Moon']['sign']) % 12 + 1,
        lagna=lambda ch='D1': SIGNS[lag(ch)], lord=lambda h, ch='D1': LORD[(lag(ch) + h - 1) % 12],
        owns=lambda p, h, ch='D1': LORD[(lag(ch) + h - 1) % 12] == p, dignity=dignity,
        vargottama=lambda p: cs(p) == cs(p, 'D9'), combust=lambda p: bool(pm[p].get('combust')),
        retro=lambda p: bool(pm[p].get('retro')) and p not in ('Rahu', 'Ketu'),
        conj=lambda p, q, ch='D1': p != q and cs(p, ch) == cs(q, ch), aspects=aspects,
        kendra_from=lambda p, q, ch='D1': (cs(p, ch) - cs(q, ch)) % 12 in (0, 3, 6, 9), nb_kendra=nb_kendra,
        pair_rel=lambda: (asc9 - asc1) % 12 + 1, dispositor=lambda p, ch='D1': LORD[cs(p, ch)],
        dasa_lord=lambda: path[0]['lord'] if path else '', antar_lord=lambda: path[1]['lord'] if len(path) > 1 else '')


def _dig_label(p, s):
    if p not in EX:
        return ''
    return 'exalted' if EX[p] == s else 'debilitated' if (EX[p] + 6) % 12 == s else 'own sign' if s in OWN[p] else ''


def _facts(chart, d9, sec):
    pm = chart['pmap']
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
                               'vargottama': r1 == r9, 'retro': bool(pm[p].get('retro')) and p not in ('Rahu', 'Ketu'), 'combust': bool(pm[p].get('combust'))})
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


def build(chart, jd, tz, when_label):
    env = env_for(chart, jd)
    d9 = core.varga_chart(chart, 9)
    cfg = D.CONFIG
    S, W, P = cfg['strong_threshold'], cfg['weak_threshold'], cfg['patterns']
    hits = []
    for r in D.RULES:
        try:
            if bool(eval(_compile(r['cond']), {'__builtins__': {}}, env)):
                hits.append(r)
        except Exception:
            continue
    sections = []
    for sec in D.SECTIONS:
        mine = [r for r in hits if sec['id'] in r['sec']]
        score = lambda chs: sum(r['w'] * (1 if r['tone'] == '+' else -1) for r in mine if r['chart'] in chs and r['tone'] in '+-')
        d1, n9 = score(('D1', 'BOTH')), score(('D9', 'BOTH'))
        pat = (P['both_strong'] if d1 >= S and n9 >= S else P['d9_strong'] if n9 >= S else P['d1_strong'] if d1 >= S
               else P['both_weak'] if d1 <= W and n9 <= W else P['default'])
        item = lambda r: {'id': r['id'], 'chart': r['chart'], 'text': r['text'], 'tier': r['tier'], 'src': r['src'], 'status': r['status'], 'w': r['w']}
        grp = lambda tones: [item(r) for r in sorted([x for x in mine if x['tone'] in tones], key=lambda x: (-x['w'], x['id']))]
        s = {'id': sec['id'], 'title': sec['title'], 'question': sec['q'], 'pattern': pat, 'pattern_text': cfg.get('pattern_text', {}).get(pat, ''),
             'strengths': grp('+'), 'growth': grp('-'), 'mixed': grp('~'), 'notes': grp('0'), 'facts': _facts(chart, d9, sec)}
        if sec['id'] == 12:
            s['timing'] = _timing(chart, jd, d9)
        sections.append(s)
    pr = env['pair_rel']()
    m = chart['pmap']['Moon']
    return {'when': when_label, 'name': chart['meta'].get('name', ''),
            'basics': {'rasi_lagna': SIGNS[chart['asc']['sign']], 'navamsa_lagna': SIGNS[d9['asc']], 'pair': pr, 'moon': SIGNS[m['sign']], 'nakshatra': m['nak']},
            'glance': [{'id': s['id'], 'title': s['title'], 'pattern': s['pattern']} for s in sections], 'sections': sections,
            'matched': len(hits), 'rules': len(D.RULES)}
