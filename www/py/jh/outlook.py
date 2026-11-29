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
SLOW4 = ['Saturn', 'Jupiter', 'Rahu', 'Ketu']
THEME = {'Sun': 'authority, vitality and recognition', 'Moon': 'mind, comfort and the public', 'Mars': 'drive, courage and action',
         'Mercury': 'thinking, trade and communication', 'Jupiter': 'growth, wisdom and guidance', 'Venus': 'relationships, comfort and money',
         'Saturn': 'discipline, duty and patience', 'Rahu': 'ambition, change and the unconventional', 'Ketu': 'detachment, research and inner life'}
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


def sides(o):
    m = next((x['pts'] for x in o['steps'] if x['layer'] == 'From Moon'), 0)
    return m, G.lagna_support(o['planet'], o['house_lagna'])


def tone_of(o):
    """'up', 'dn', or 'mx' when the lagna and the Moon pull in opposite directions."""
    m, l = sides(o)
    if (m > 0 and l < 0) or (m < 0 and l > 0):
        return 'mx'
    return 'up' if o['fav'] else 'dn'


WORD = {'up': 'supportive', 'dn': 'needs care', 'mx': 'mixed'}


def mix_text(o):
    m, l = sides(o)
    lag = f"From lagna ({ordn(o['house_lagna'])} house, {o['area']}) it {'helps' if l > 0 else 'strains things'}"
    moon = f"from Moon ({ordn(o['house_moon'])}) it {'helps' if m > 0 else 'is demanding'}"
    if m > 0:
        end = 'The mind copes and recovers well even when circumstances press, so the pressure is workable.'
    else:
        end = 'Circumstances favour you but the mind may feel pressed or restless, so rest and perspective help you use the openings.'
    return f"{lag}, {moon}. {end}"


def shift(p, a, b):
    ka, kb = tone_of(a), tone_of(b)
    if kb == 'mx':
        return f"A mixed stretch around {b['area']}. " + mix_text(b)
    if ka == 'mx' and kb == 'up':
        return f"The mixed picture clears into support around {b['area']}."
    if ka == 'mx' and kb == 'dn':
        return f"The mixed picture tightens: {b['area']} needs care."
    if ka == 'up' and kb == 'dn':
        return f"A supportive stretch gives way to a demanding one: the help around {a['area']} fades and {b['area']} needs care."
    if ka == 'dn' and kb == 'up':
        return f"This is an improvement: pressure around {a['area']} lifts and {b['area']} gains support."
    if kb == 'up':
        return f"The support continues but its focus moves from {a['area']} to {b['area']}."
    return f"It stays a demanding stretch, but the focus moves from {a['area']} to {b['area']}, so effort goes there now."


def _old_shift(p, a, b):
    if a['fav'] and not b['fav']:
        return f"A supportive stretch gives way to a demanding one: the help around {a['area']} fades and {b['area']} needs care."
    if not a['fav'] and b['fav']:
        return f"This is an improvement: pressure around {a['area']} lifts and {b['area']} gains support."
    if b['fav']:
        return f"The support continues but its focus moves from {a['area']} to {b['area']}."
    return f"It stays a demanding stretch, but the focus moves from {a['area']} to {b['area']}, so effort goes there now."


def pair(a, b):
    return GT.PAIR.get((a, b)) or GT.PAIR.get((b, a)) or ('', '', '')


def signs_at(S, jd):
    with LOCK:
        return {r['planet']: r['sign_idx'] for r in transit.snapshot(S.chart, jd)['rows']}


def natal_conj(S, t, sign_idx, verb='joins'):
    """Transit planet t in sign sign_idx meeting natal planets (and the natal lagna) there."""
    pm, asc = S.chart['pmap'], S.chart['asc']['sign']
    out = []
    if asc == sign_idx:
        out.append(f"{t} {verb} your natal lagna in {SIGNS[sign_idx]}, so the body, temperament and the way you present yourself feel its tone of {THEME[t]}. "
                   f"{'Rahu and Ketu here bring restlessness or detachment around the self, so steady routines help.' if t in ('Rahu', 'Ketu') else 'Personal initiatives and health routines carry the weight now.'}")
    for n in ['Sun', 'Moon', 'Mars', 'Mercury', 'Jupiter', 'Venus', 'Saturn', 'Rahu', 'Ketu']:
        if pm[n]['sign'] != sign_idx:
            continue
        h = pm[n]['house']
        area = G.HOUSE_AREA[h - 1]
        own = G.owned_houses(n, asc) if n not in ('Rahu', 'Ketu') else []
        rules = f" and rules your {' and '.join(ordn(x) for x in own)} house{'s' if len(own) > 1 else ''}" if own else ''
        if n == t:
            out.append(f"{t} returns to its own natal place in {SIGNS[sign_idx]}, your {ordn(h)} house ({area}). The themes of {THEME[t]} that your birth chart promises around {area} are reactivated and tested now.")
            continue
        tag, gives, use = pair(t, n)
        extra = ' Because the Moon is the mind, this is felt directly in mood and sleep.' if n == 'Moon' else ''
        out.append(f"{t} {verb} your natal {n} in {SIGNS[sign_idx]}. Natal {n} stands for {THEME[n]}, sits in your {ordn(h)} house ({area}){rules}, so those matters are touched directly."
                   + (f" Together: {gives} {use}" if gives else '') + extra)
    return out


def transit_conj(S, planet, sign_name, t0, t1, tz, skip=()):
    """Other transiting planets that share the sign with `planet` between t0 and t1 (first date each is seen)."""
    sign_idx = SIGNS.index(sign_name)
    pts = sorted({t0 + 0.2} | {t for t in S.pts if t0 < t < t1})
    seen = {}
    for t in pts:
        sg = signs_at(S, t)
        for q, si in sg.items():
            if q != planet and q != 'Moon' and q not in skip and si == sign_idx and q not in seen:
                seen[q] = t
    out = []
    for q, t in seen.items():
        tag, gives, use = pair(planet, q)
        if gives:
            out.append(f"{q} is in {sign_name} with {planet} from {fmt(t, tz) if t > t0 + 0.5 else 'the same day'}{' (' + tag + ')' if tag else ''}: {gives} {use}")
    return out


def row_at(S, jd, planet):
    return S.row(jd, planet)


def event_cards(S, planets, jd0, jd1, step):
    """Cards for every sign change and direct/retrograde turn of `planets` inside [jd0, jd1)."""
    tz = S.tz
    cards = []
    for p in planets:
        evs = scan(S, p, jd0 - 3, jd1, step)
        for e in evs:
            if e['jd'] < jd0:
                continue
            before = row_at(S, e['jd'] - 0.6, p)
            after = row_at(S, e['jd'] + 0.6, p)
            nxt = [x['jd'] for x in evs if x['jd'] > e['jd'] and x['kind'] == 'ingress']
            end = min(nxt + [jd1])
            sign_idx = SIGNS.index(after['sign'])
            if e['kind'] == 'ingress':
                title = f"{p} enters {after['sign']}"
                paras = [f"{p} leaves {before['sign']}, where it touched {before['area']} ({ordn(before['house_lagna'])} from lagna, {ordn(before['house_moon'])} from Moon), and enters {where(after)}. {shift(p, before, after)}",
                         f"{after['effect']}."]
                tone = tone_of(after) if tone_of(before) != tone_of(after) else ''
            else:
                d = 'retrograde' if e['retro'] else 'direct'
                title = f"{p} turns {d} in {after['sign']}"
                paras = [f"{p} turns {d} in {where(after)}. " + (RETRO_TXT if e['retro'] else DIRECT_TXT)[p]]
                tone = ''
            paras += natal_conj(S, p, sign_idx, 'stations over' if e['kind'] == 'station' else 'joins')
            paras += transit_conj(S, p, after['sign'], e['jd'], end, tz)
            cards.append({'jd': e['jd'], 'when': fmt(e['jd'], tz), 'title': title, 'tone': tone, 'planet': p, 'kind': e['kind'], 'paras': paras,
                          'area': after['area'], 'sign': after['sign'], 'fav': bool(after['fav']), 'k': tone_of(after)})
    # Rahu and Ketu change together: fold the Ketu side into the Rahu card
    rahu = next((c for c in cards if c['planet'] == 'Rahu' and c['kind'] == 'ingress'), None)
    ketu = next((c for c in cards if c['planet'] == 'Ketu' and c['kind'] == 'ingress'), None)
    if rahu and ketu and abs(rahu['jd'] - ketu['jd']) < 3:
        rahu['title'] = f"Rahu enters {rahu['sign']} and Ketu enters {ketu['sign']}"
        rahu['paras'] += ['Ketu side. ' + ketu['paras'][0]] + ketu['paras'][1:]
        rahu['tone'] = rahu['tone']
        cards.remove(ketu)
    order = {p: i for i, p in enumerate(ORDER)}
    cards.sort(key=lambda c: (order[c['planet']] if c['planet'] in SLOW4 else 9, c['jd']))
    return cards


def steady_line(S, jd0, jd1, moved):
    parts = []
    for p in SLOW4[:3]:
        if p in moved:
            continue
        o = S.row(jd0 + 0.5, p)
        parts.append(f"{p} stays in {o['sign']} ({o['area']}, {WORD[tone_of(o)]})")
    return ('Steady backdrop: ' + '; '.join(parts) + '.') if parts else ''


def month_view(S, d0, d1, title):
    tz = S.tz
    jd0, jd1 = to_jd(d0, tz, 0) + 0.04, to_jd(d1, tz, 0) + 0.04
    S.pts = []
    for p in ORDER:
        S.pts += [e['jd'] for e in scan(S, p, jd0, jd1, 3)]
    cards = event_cards(S, ORDER, jd0, jd1, 2)
    moved = {c['planet'] for c in cards if c['kind'] == 'ingress'}
    parts = []
    if cards:
        big = [c for c in cards if c['planet'] in SLOW4]
        small = [c for c in cards if c['planet'] not in SLOW4]
        if big:
            parts.append('The slow planets decide the tone: ' + '; '.join(f"{c['title']} on {c['when']}" for c in big) + '.')
        if small:
            parts.append('Faster changes: ' + '; '.join(f"{c['title']} ({c['when']})" for c in small) + '.')
        up, dn, mx = [], [], []
        for c in cards:
            if c['kind'] == 'ingress':
                {'up': up, 'dn': dn, 'mx': mx}[c['k']].append(c)
        if up:
            parts.append('Support arrives around ' + '; '.join(f"{c['area']} ({c['planet']} from {c['when']})" for c in up) + '.')
        if mx:
            parts.append('Mixed, with lagna and Moon pulling different ways, around ' + '; '.join(f"{c['area']} ({c['planet']} from {c['when']})" for c in mx) + '.')
        if dn:
            parts.append('Care and focus around ' + '; '.join(f"{c['area']} ({c['planet']} from {c['when']})" for c in dn) + '.')
    else:
        parts.append('No planet changes sign or direction this month, so the Planet by planet readings hold throughout.')
    st = steady_line(S, jd0, jd1, moved)
    if st:
        parts.append(st)
    for c in cards:
        c.pop('jd')
    return {'title': title, 'overview': ' '.join(parts), 'cards': cards, 'areas': [], 'conj': []}


# ---------------------------------------------------------------- yearly
def influences(S, jd0, jd1, pts):
    """Per house from lagna: the slow planets that sit in or look at it, with the time spans."""
    ASP = {'Jupiter': (5, 7, 9), 'Saturn': (3, 7, 10)}
    times = [jd0] + sorted({t for t in pts if jd0 < t < jd1}) + [jd1]
    house = {}
    for a, b in zip(times, times[1:]):
        mid = (a + b) / 2
        for p in SLOW4:
            o = S.row(mid, p)
            h = o['house_lagna']
            ent = [(h, 'in', tone_of(o))]
            for k in ASP.get(p, ()):
                ent.append(((h + k - 2) % 12 + 1, 'look', 'up' if p == 'Jupiter' else 'dn'))
            for hh, kind, fav in ent:
                L = house.setdefault(hh, [])
                prev = next((x for x in reversed(L) if x['planet'] == p and x['kind'] == kind), None)
                if prev and abs(prev['b'] - a) < 0.01:
                    prev['b'] = b
                else:
                    L.append({'planet': p, 'kind': kind, 'fav': fav, 'a': a, 'b': b})
    return house


def span(a, b, jd0, jd1, tz):
    if a <= jd0 + 0.5 and b >= jd1 - 0.5:
        return 'all year'
    if a <= jd0 + 0.5:
        return f"until {fmt(b, tz)}"
    if b >= jd1 - 0.5:
        return f"from {fmt(a, tz)}"
    return f"{fmt(a, tz)} to {fmt(b, tz)}"


def year_view(S, d0, d1, title):
    tz = S.tz
    jd0, jd1 = to_jd(d0, tz, 0) + 0.04, to_jd(d1, tz, 0) + 0.04
    S.pts = []
    ing = []
    for p in SLOW4:
        for e in scan(S, p, jd0, jd1, 4):
            S.pts.append(e['jd'])
            if e['kind'] == 'ingress':
                ing.append(e['jd'])
    cards = event_cards(S, SLOW4, jd0, jd1, 4)
    # path of each slow planet through the year
    seq = []
    for p in SLOW4:
        ev = sorted(e['jd'] for e in scan(S, p, jd0, jd1, 4) if e['kind'] == 'ingress')
        pts = [jd0] + ev + [jd1]
        path = []
        for a, b in zip(pts, pts[1:]):
            o = S.row((a + b) / 2, p)
            path.append((o, a, b))
        stn = [c for c in cards if c['planet'] == p and c['kind'] == 'station']
        if len(path) == 1:
            o = path[0][0]
            t = f"{p} stays in {o['sign']} all year, in your {ordn(o['house_lagna'])} house from lagna ({o['area']}) and {ordn(o['house_moon'])} from Moon, which {'supports it' if tone_of(o) == 'up' else 'gives a mixed result there' if tone_of(o) == 'mx' else 'asks for care around it'}."
            if stn:
                t += ' ' + ' '.join(f"It turns {'retrograde' if 'retrograde' in c['title'] else 'direct'} on {c['when']}." for c in stn)
        else:
            t = f"{p} moves through " + ', then '.join(f"{o['sign']} ({o['area']}, {WORD[tone_of(o)]}; {span(a, b, jd0, jd1, tz)})" for o, a, b in path) + '.'
        seq.append(t)
    # areas where influence changes through the year
    inf = influences(S, jd0, jd1, ing)
    areas = []
    for h, L in inf.items():
        keys = {(x['planet'], x['kind']) for x in L}
        changing = any(not (x['a'] <= jd0 + 0.5 and x['b'] >= jd1 - 0.5) for x in L)
        if not changing:
            continue
        bits = []
        for x in L:
            who = f"{x['planet']} sits here" if x['kind'] == 'in' else f"{x['planet']} looks at it"
            tone = {'up': 'supportive', 'dn': 'demanding', 'mx': 'mixed'}[x['fav']] if x['kind'] == 'in' else ('a helpful gaze' if x['fav'] == 'up' else 'a restraining gaze')
            bits.append(f"{who} {span(x['a'], x['b'], jd0, jd1, tz)} ({tone})")
        sup = [x for x in L if x['fav'] == 'up']
        hard = [x for x in L if x['fav'] == 'dn']
        end = ''
        if sup and hard and not all(x['a'] <= jd0 + .5 and x['b'] >= jd1 - .5 for x in L):
            x = sup[0]
            end = f" Support and pressure meet here, and the help is most felt {span(x['a'], x['b'], jd0, jd1, tz)}."
        elif sup and not hard:
            end = ' The year improves this area as the help arrives.'
        areas.append({'h': h, 'area': f"{G.HOUSE_AREA[h - 1].capitalize()} ({ordn(h)} house)", 'text': '; '.join(bits) + '.' + end, 'n': len(L)})
    areas.sort(key=lambda a: (-a['n'], a['h']))
    areas = areas[:6]
    # conjunctions of the slow planets with other planets
    wins = {}
    t = jd0
    while t < jd1:
        sg = signs_at(S, t)
        for p in SLOW4:
            for q, si in sg.items():
                if q == p or q == 'Moon' or (q in SLOW4 and SLOW4.index(q) < SLOW4.index(p)):
                    continue
                if si == sg[p]:
                    w = wins.setdefault((p, q), [])
                    if w and t - w[-1][1] < 7.5 and w[-1][2] == si:
                        w[-1][1] = t
                    else:
                        w.append([t, t, si])
        t += 5
    conj = []
    for (p, q), ws in wins.items():
        for a, b, si in ws:
            tag, gives, use = pair(p, q)
            if not gives:
                continue
            sl = q in SLOW4
            if not sl and b - a < 6:
                continue
            conj.append({'jd': a, 'slow': sl, 'when': f"{fmt(a, tz)} to {fmt(b, tz)}",
                         'text': f"{q} with {p} in {SIGNS[si]}{' (' + tag + ')' if tag else ''}: {gives} {use}"})
    conj.sort(key=lambda c: (not c['slow'], c['jd']))
    conj = conj[:14]
    parts = [' '.join(seq)]
    sc = [c for c in conj if c['slow']]
    if sc:
        parts.append('Slow planets also meet this year: ' + ' '.join(f"{c['text']} ({c['when']})" for c in sc))
    for c in cards:
        c.pop('jd')
    for c in conj:
        c.pop('jd')
    for a in areas:
        a.pop('h'); a.pop('n')
    return {'title': title, 'overview': ' '.join(parts), 'cards': cards, 'areas': areas, 'conj': conj}


def build(chart, tz, params, when, kind):
    d = when
    S = Sampler(chart, tz, params)
    S.pts = []
    if kind == 'month':
        a0 = datetime(d.year, d.month, 1).date()
        a1 = (datetime(d.year, d.month, 28).date() + timedelta(days=4)).replace(day=1)
        b1 = (datetime(a1.year, a1.month, 28).date() + timedelta(days=4)).replace(day=1)
        P = [month_view(S, a0, a1, f"{MONTHS[a0.month - 1]} {a0.year}"), month_view(S, a1, b1, f"{MONTHS[a1.month - 1]} {a1.year}")]
    else:
        P = [year_view(S, datetime(d.year + i, 1, 1).date(), datetime(d.year + i + 1, 1, 1).date(), str(d.year + i)) for i in (0, 1)]
    return {'kind': kind, 'periods': P, 'today': d.strftime('%Y-%m-%d')}
