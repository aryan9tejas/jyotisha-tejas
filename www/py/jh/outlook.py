"""Monthly and yearly summary reading: consolidates the Planet by planet readings (each transit from natal lagna and natal Moon,
with conjunctions, parivartana and the dasa) into plain text for the current and next month, or for the current calendar year.
Sign changes and retrograde or direct turns inside the period are written as what changes and what it means."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import swisseph as swe
from . import gochara as G
from . import gochara_text as GT
from . import transit
from .core import LOCK

MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
SIGNS = ['Aries', 'Taurus', 'Gemini', 'Cancer', 'Leo', 'Virgo', 'Libra', 'Scorpio', 'Sagittarius', 'Capricorn', 'Aquarius', 'Pisces']
ORDER = ['Saturn', 'Jupiter', 'Rahu', 'Ketu', 'Mars', 'Sun', 'Venus', 'Mercury']
FAST = ('Mars', 'Sun', 'Venus', 'Mercury')
UTC = ZoneInfo('UTC')

RETRO_TXT = {'Jupiter': 'Growth slows and revisits earlier ground, a good time to review plans, learning and finances before expanding again.',
             'Saturn': 'Pressure eases and returns in waves, so revisit duties, structures and commitments and refine them.',
             'Mars': 'Drive is held back, so redo and repair rather than start fresh, and avoid hasty moves.',
             'Mercury': 'Communication, contracts, travel and devices need double checks, and it is good for review and finishing old work.',
             'Venus': 'Relationship, money and comfort decisions are revisited, so go slowly with big purchases and new commitments.'}
DIRECT_TXT = {'Jupiter': 'Forward movement resumes and what was paused in growth and learning moves ahead.',
              'Saturn': 'Steady progress resumes and structure and responsibility feel clearer.',
              'Mars': 'Energy returns to normal and held-back plans can move.',
              'Mercury': 'Communication and paperwork settle, and delayed matters move again.',
              'Venus': 'Relationship and money matters regain their flow.'}


def ordn(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def to_jd(d, tz, hour=12):
    u = datetime(d.year, d.month, d.day, hour, tzinfo=ZoneInfo(tz)).astimezone(UTC)
    return swe.julday(u.year, u.month, u.day, u.hour + u.minute / 60.0)


def jd_date(jd, tz):
    y, m, dd, h = swe.revjul(jd)
    return (datetime(y, m, dd, tzinfo=UTC) + timedelta(hours=h)).astimezone(ZoneInfo(tz))


def fmt(jd, tz):
    d = jd_date(jd, tz)
    return f"{d.day} {MONTHS[d.month - 1][:3]}"


class Sampler:
    def __init__(self, chart, tz, params):
        self.chart, self.tz, self.params = chart, tz, params
        self.cache = {}

    def at(self, jd):
        k = round(jd, 3)
        if k not in self.cache:
            self.cache[k] = G.evaluate(self.chart, jd, self.params, '', self.tz)
        return self.cache[k]

    def row(self, jd, planet):
        return next(o for o in self.at(jd)['planets'] if o['planet'] == planet)


def find_change(f, a, b, iters=11):
    fa = f(a)
    for _ in range(iters):
        m = (a + b) / 2
        if f(m) == fa:
            a = m
        else:
            b = m
    return b


def planet_state(S, jd, planet):
    with LOCK:
        rows = {r['planet']: r for r in transit.snapshot(S.chart, jd)['rows']}
    r = rows[planet]
    return r['sign_idx'], bool(r['retro'])


def scan(S, planet, jd0, jd1, step):
    """Ingress and station events of one planet between jd0 and jd1."""
    ev, jd = [], jd0
    prev = planet_state(S, jd, planet)
    while jd < jd1:
        nxt = min(jd + step, jd1)
        cur = planet_state(S, nxt, planet)
        if cur != prev:
            if cur[0] != prev[0]:
                t = find_change(lambda x: planet_state(S, x, planet)[0], jd, nxt)
                ev.append({'kind': 'ingress', 'jd': t})
            if cur[1] != prev[1] and planet not in ('Rahu', 'Ketu'):
                t = find_change(lambda x: planet_state(S, x, planet)[1], jd, nxt)
                ev.append({'kind': 'station', 'jd': t, 'retro': cur[1]})
        prev, jd = cur, nxt
    ev.sort(key=lambda e: e['jd'])
    return ev


def where(o):
    r = ' (retrograde)' if o['retro'] and o['planet'] not in ('Rahu', 'Ketu') else ''
    return f"{o['sign']}{r}, your {ordn(o['house_lagna'])} house from lagna ({o['area']}) and {ordn(o['house_moon'])} from Moon"


def reading(o):
    t = f"{where(o)}. {o['effect']}."
    if o['notes']:
        t += ' ' + '; '.join(n['text'] for n in o['notes']) + '.'
    return t


def shift(p, a, b):
    """What an ingress changes, from the Planet by planet rows before (a) and after (b)."""
    if p in ('Rahu', 'Ketu'):
        tail = ' Ketu moves with it.' if p == 'Rahu' else ' Rahu moves with it.'
    else:
        tail = ''
    if a['fav'] and not b['fav']:
        s = f"A supportive stretch gives way to a demanding one: the help around {a['area']} fades and {b['area']} needs care."
    elif not a['fav'] and b['fav']:
        s = f"This is an improvement: pressure around {a['area']} lifts and {b['area']} gains support."
    elif b['fav']:
        s = f"The support continues but its focus moves from {a['area']} to {b['area']}."
    else:
        s = f"It stays a demanding stretch, but the focus moves from {a['area']} to {b['area']}, so effort goes there now."
    return s + tail


def planet_block(S, planet, jd0, jd1, compact):
    tz = S.tz
    lb = 35 if (jd1 - jd0) < 40 else 0                       # month view: look back so a very recent shift is explained
    evs = scan(S, planet, jd0 - lb, jd1, 2 if not compact else 4)
    pts = [jd0 - lb] + [e['jd'] for e in evs] + [jd1]
    segs = []
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        if b <= jd0:
            continue
        a2 = max(a, jd0)
        segs.append({'a': a, 'b': b, 'o': S.row((a2 + b) / 2 if b - a2 > 1 else a2 + 0.1, planet), 'ev': evs[i - 1] if i > 0 else None})
    # segments that end before the period are kept only when they are the one just before it
    out, items, changes = [], [], []
    for i, sg in enumerate(segs):
        o = sg['o']
        starts_before = sg['a'] < jd0
        prev = segs[i - 1]['o'] if i > 0 else None
        e = sg['ev']
        if e and (sg['a'] >= jd0 or True) and prev is not None:
            if e['kind'] == 'ingress':
                txt = f"On {fmt(e['jd'], tz)} {planet} moves from {prev['sign']} into {o['sign']}. " + shift(planet, prev, o)
                title = f"{planet} enters {o['sign']}"
            else:
                txt = f"On {fmt(e['jd'], tz)} {planet} turns {'retrograde' if e['retro'] else 'direct'} in {o['sign']}. " + (RETRO_TXT if e['retro'] else DIRECT_TXT)[planet]
                title = f"{planet} turns {'retrograde' if e['retro'] else 'direct'}"
            items.append(txt)
            if e['jd'] >= jd0:
                tone = 'up' if (not prev['fav'] and o['fav'] and e['kind'] == 'ingress') else ('dn' if (prev['fav'] and not o['fav'] and e['kind'] == 'ingress') else '')
                changes.append({'jd': e['jd'], 'when': fmt(e['jd'], tz), 'title': title, 'tone': tone, 'text': txt, 'planet': planet})
    return segs, items, changes


def period_view(S, kind, d0, d1, title):
    tz = S.tz
    jd0, jd1 = to_jd(d0, tz, 0) + 0.04, to_jd(d1, tz, 0) + 0.04
    compact_year = kind == 'year'
    planets, changes = [], []
    for p in ORDER:
        fast = p in FAST
        segs, items, ch = planet_block(S, p, jd0, jd1, compact_year and fast)
        changes += ch
        first = segs[0]['o']
        paras = []
        if compact_year and fast:
            for sg in segs:
                o = sg['o']
                a = max(sg['a'], jd0)
                paras.append(f"{fmt(a, tz)} to {fmt(min(sg['b'], jd1 - 0.5), tz)}: {o['sign']}{' (retrograde)' if o['retro'] else ''}, {ordn(o['house_lagna'])} from lagna ({o['area']}), {'supportive' if o['fav'] else 'demanding'}.")
            if p == 'Sun':
                paras.append('The Sun moves a sign each month, so the detail is in the Monthly view.')
        else:
            groups = []
            for sg in segs:
                if sg['b'] <= jd0 + 0.01:
                    continue
                if not groups or (sg['ev'] and sg['ev']['kind'] == 'ingress'):
                    groups.append([sg])
                else:
                    groups[-1].append(sg)
            for gi, grp in enumerate(groups):
                sg = grp[0]
                o = sg['o']
                if len(groups) == 1:
                    paras.append(reading(o))
                elif gi + 1 < len(groups) and sg['a'] < jd0:
                    paras.append(f"Until {fmt(grp[-1]['b'], tz)}: {reading(o)}")
                elif gi + 1 < len(groups) and gi == 0:
                    paras.append(f"Until {fmt(grp[-1]['b'], tz)}: {reading(o)}")
                else:
                    paras.append(f"From {fmt(sg['a'], tz)}: {reading(o)}")
            if items:
                paras.append(' '.join(items))
            if kind == 'year' and len(segs) == 1:
                paras[0] = f"Stays in {segs[0]['o']['sign']} through {d0.year}. " + paras[0]
        path = []
        for sg in segs:
            if sg['b'] <= jd0 + 0.01:
                continue
            if not path or path[-1]['sign'] != sg['o']['sign']:
                path.append({'sign': sg['o']['sign'], 'area': sg['o']['area'], 'fav': bool(sg['o']['fav'])})
        state = segs[-1]['o'] if segs else first
        moved = any(s['ev'] and s['ev']['kind'] == 'ingress' and s['ev']['jd'] >= jd0 for s in segs)
        turns = [s['ev'] for s in segs if s['ev'] and s['ev']['kind'] == 'station' and s['ev']['jd'] >= jd0]
        planets.append({'planet': p, 'sign': state['sign'], 'fav': bool(first['fav']) if not moved else None, 'fav_end': bool(state['fav']),
                        'area': state['area'], 'path': path, 'moved': moved, 'turns': ('retrograde' if turns[-1]['retro'] else 'direct') if turns else '', 'paras': paras,
                        'head': f"{first['sign']}" + (f" to {state['sign']}" if state['sign'] != first['sign'] and moved else '')})
    changes.sort(key=lambda c: c['jd'])
    # consolidated reading by area
    mid = (jd0 + jd1) / 2
    now = S.at(jd0 + 0.5)
    def grp(lst):
        d = {}
        for p in lst:
            d.setdefault(p['area'], []).append(p['planet'])
        return '; '.join(f"{a} ({', '.join(n)})" for a, n in d.items())
    sup = [p for p in planets if p['fav_end']]
    dem = [p for p in planets if not p['fav_end']]
    parts = []
    if sup:
        parts.append('Supportive: ' + grp(sup) + '.')
    if dem:
        parts.append('Care and focus: ' + grp(dem) + '.')
    slow = [p for p in planets if p['planet'] in ('Saturn', 'Jupiter', 'Rahu')]
    backdrop = ' '.join(f"{p['planet']} in {p['sign']}{(' (moves to ' + p['sign'] + ')') if False else ''}{(' (' + ', '.join(x for x in (('changes sign' if p['moved'] else ''), ('turns ' + p['turns']) if p['turns'] else '') if x) + ')') if (p['moved'] or p['turns']) else ''} {'supports' if p['fav_end'] else 'asks for care around'} {p['area']}." for p in slow)
    lens = now['lens']['path']
    l = lens[-1] if lens else None
    dasa = f"Running dasa {' / '.join(x['lord'] for x in lens)}. " + (GT.combo_tone(l) if l else '') if lens else ''
    if kind == 'year':
        seq = []
        for p in planets:
            if p['planet'] not in ('Saturn', 'Jupiter', 'Rahu', 'Ketu'):
                continue
            st = lambda x: f"{x['sign']} ({x['area']}, {'supportive' if x['fav'] else 'needs care'})"
            if len(p['path']) == 1:
                x = p['path'][0]
                seq.append(f"{p['planet']} stays in {st(x)} through {d0.year}" + (f" with a retrograde spell during the year" if p['turns'] else '') + '.')
            else:
                seq.append(f"{p['planet']} moves through " + ' then '.join(st(x) for x in p['path']) + '.')
        parts = [' '.join(seq), 'Mars, the Sun, Venus and Mercury cross each sign in turn, and their stretches are listed under each planet below.']
        changes = [c for c in changes if c['planet'] in ('Saturn', 'Jupiter', 'Rahu', 'Ketu')]
        backdrop = ''
    return {'title': title, 'overview': ' '.join(parts), 'backdrop': backdrop, 'dasa': dasa, 'planets': planets,
            'changes': [{k: v for k, v in c.items() if k != 'jd'} for c in changes]}


def build(chart, tz, params, when, kind):
    d = when
    S = Sampler(chart, tz, params)
    if kind == 'month':
        a0 = datetime(d.year, d.month, 1).date()
        a1 = (datetime(d.year, d.month, 28).date() + timedelta(days=4)).replace(day=1)
        b1 = (datetime(a1.year, a1.month, 28).date() + timedelta(days=4)).replace(day=1)
        spans = [(a0, a1, f"{MONTHS[a0.month - 1]} {a0.year}"), (a1, b1, f"{MONTHS[a1.month - 1]} {a1.year}")]
    else:
        spans = [(datetime(d.year, 1, 1).date(), datetime(d.year + 1, 1, 1).date(), str(d.year))]
    return {'kind': kind, 'periods': [period_view(S, kind, *s) for s in spans], 'today': d.strftime('%Y-%m-%d')}
