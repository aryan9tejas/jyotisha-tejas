"""Month and year outlook for a personal chart: all transiting planets from natal lagna and natal Moon, together with the running dasa,
written as plain text the way a classical astrologer summarises a period. No numbers are shown to the reader."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import swisseph as swe
from . import gochara as G
from . import gochara_text as GT
from . import transit
from .core import LOCK

MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
SIGNS = ['Aries', 'Taurus', 'Gemini', 'Cancer', 'Leo', 'Virgo', 'Libra', 'Scorpio', 'Sagittarius', 'Capricorn', 'Aquarius', 'Pisces']
SLOW = ['Saturn', 'Jupiter', 'Rahu']
FAST = ['Sun', 'Mercury', 'Venus', 'Mars']
UTC = ZoneInfo('UTC')

TONE_PHRASE = {'Strong': 'a strongly supportive period', 'Supportive': 'a supportive period',
               'Mixed': 'a mixed period, with help in some areas and effort needed in others',
               'Go gently': 'a period that calls for care and steady effort',
               'Testing': 'a demanding period that rewards patience, planning and good support'}
TONE_SHORT = {'Strong': 'Strongly supportive', 'Supportive': 'Supportive', 'Mixed': 'Mixed', 'Go gently': 'Needs care', 'Testing': 'Demanding'}

USE = {'health': 'Energy is available, so build habits and routines that last.',
       'wealth': 'A good time to earn, save and plan finances and family matters.',
       'career': 'Take initiative, show your results and ask for what your work deserves.',
       'relations': 'Warmth and cooperation come easily, so invest in the important relationships.',
       'children': 'Learning, study and time with children go well; start courses and projects.',
       'home': 'Domestic life and property matters are favoured; settle, repair or improve the home.',
       'siblings': 'Courage and cooperation with siblings, neighbours and teams are available; act on plans.',
       'travel': 'Travel and relocation matters move well; plan them and go ahead.',
       'legal': 'Disputes, debts and competition can be handled well; settle pending matters now.',
       'fortune': 'Luck and guidance from elders and teachers are with you; keep up your practice.',
       'mind': 'The mind is steady and clear, so use it for important thinking and rest well.'}
CARE = {'health': 'Keep sleep, food and exercise regular, and do not skip routine check-ups.',
        'wealth': 'Plan spending, avoid impulsive purchases and keep records; save before you spend.',
        'career': 'Keep communication with seniors clear, finish pending work before taking new on, and avoid hasty moves.',
        'relations': 'Listen first, keep promises small and clear, and make time for shared routines.',
        'children': 'Keep study steady and give children time and patience; avoid pressure.',
        'home': 'Give time to home upkeep and rest, and hold big property decisions until it settles.',
        'siblings': 'Keep talks with siblings and neighbours kind and channel courage into planned effort.',
        'travel': 'Plan trips and moves ahead, check documents twice and allow buffer time.',
        'legal': 'Keep paperwork and debts in order, avoid arguments and take proper advice early.',
        'fortune': 'Stay close to teachers and keep a regular practice; luck responds to steady effort.',
        'mind': 'Protect sleep, limit overload and make room for quiet.'}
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
THEME = {'Sun': 'authority, vitality and recognition', 'Moon': 'mind, comfort and the public', 'Mars': 'drive, courage and action',
         'Mercury': 'thinking, trade and communication', 'Jupiter': 'growth, wisdom and guidance', 'Venus': 'relationships, comfort and money',
         'Saturn': 'discipline, duty and patience', 'Rahu': 'ambition, change and the unconventional', 'Ketu': 'detachment, research and inner life'}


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


def label(pct):
    return G.label(pct)


def overall(doms):
    return sum(d['pct'] for d in doms.values()) / max(len(doms), 1)


class Sampler:
    def __init__(self, chart, tz, params):
        self.chart, self.tz, self.params = chart, tz, params
        self.cache = {}
        self.now = 0.0

    def at(self, jd):
        k = round(jd, 3)
        if k not in self.cache:
            self.cache[k] = G.evaluate(self.chart, jd, self.params, '', self.tz)
        return self.cache[k]


def sample_period(S, d0, d1, step):
    """Evaluate every `step` days from d0 (inclusive) to d1 (exclusive)."""
    out, d = [], d0
    while d < d1:
        out.append((d, S.at(to_jd(d, S.tz))))
        d += timedelta(days=step)
    return out


def summarise(samples):
    """Per domain average of the combined (transit + dasa) tone, plus its driving planets and their typical houses."""
    n = len(samples)
    dom = {}
    pl = {}
    for _, r in samples:
        for d in r['domains']:
            x = dom.setdefault(d['id'], {'id': d['id'], 'name': d['name'], 'pct': 0.0, 'drv': {}})
            x['pct'] += d['dasa']['pct'] / n
            for dr in d['dasa']['drivers']:
                x['drv'][dr['planet']] = x['drv'].get(dr['planet'], 0.0) + dr['pts'] / n
        for o in r['planets']:
            e = pl.setdefault(o['planet'], {'hl': {}, 'hm': {}, 'eff': {}, 'sign': {}})
            e['hl'][o['house_lagna']] = e['hl'].get(o['house_lagna'], 0) + 1
            e['hm'][o['house_moon']] = e['hm'].get(o['house_moon'], 0) + 1
            e['eff'][o['effect']] = e['eff'].get(o['effect'], 0) + 1
            e['sign'][o['sign']] = e['sign'].get(o['sign'], 0) + 1
    top = lambda m: max(m, key=m.get)
    place = {p: {'hl': top(e['hl']), 'hm': top(e['hm']), 'effect': top(e['eff']), 'sign': top(e['sign'])} for p, e in pl.items()}
    for x in dom.values():
        x['label'] = label(x['pct'])
    return dom, place


def drivers_text(x, place, positive):
    items = sorted(x['drv'].items(), key=lambda kv: kv[1], reverse=positive)
    items = [(p, v) for p, v in items if (v > 0.15 if positive else v < -0.15)][:2]
    out = []
    for p, v in items:
        pp = place.get(p)
        if not pp:
            continue
        out.append(f"{p} in {pp['sign']} ({ordn(pp['hl'])} from lagna, {ordn(pp['hm'])} from Moon) {'supports' if positive else 'presses on'} it: {pp['effect'][0].lower() + pp['effect'][1:]}")
    return out


def areas(dom, place):
    """Supportive, steady and caution areas as text."""
    ds = sorted(dom.values(), key=lambda x: x['pct'])
    sup = [x for x in reversed(ds) if x['pct'] >= 12][:3]
    if not sup:
        sup = [x for x in reversed(ds) if x['pct'] > 0][:2]
    cau = [x for x in ds if x['pct'] <= -12][:3]
    if not cau:
        cau = [x for x in ds if x['pct'] < -3][:2]
    names = {x['id'] for x in sup} | {x['id'] for x in cau}
    steady = [x['name'] for x in ds if x['id'] not in names]
    sup_t = [{'area': x['name'], 'tone': TONE_SHORT[x['label']], 'why': ' '.join(t + '.' for t in drivers_text(x, place, True)), 'use': USE[x['id']]} for x in sup]
    cau_t = [{'area': x['name'], 'tone': TONE_SHORT[x['label']], 'why': ' '.join(t + '.' for t in drivers_text(x, place, False)), 'care': CARE[x['id']]} for x in cau]
    return sup_t, cau_t, steady


# ---------------------------------------------------------------- events
def find_change(S, f, a, b, iters=11):
    """Bisect for the moment f(jd) changes between a and b."""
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
    return r['sign_idx'], r['retro']


def scan_planet(S, planet, jd0, jd1, step):
    ev = []
    jd = jd0
    prev = planet_state(S, jd, planet)
    while jd < jd1:
        nxt = min(jd + step, jd1)
        cur = planet_state(S, nxt, planet)
        if cur != prev:
            if cur[0] != prev[0]:
                t = find_change(S, lambda x: planet_state(S, x, planet)[0], jd, nxt)
                ev.append({'kind': 'ingress', 'planet': planet, 'jd': t, 'from': prev[0], 'to': cur[0]})
            if cur[1] != prev[1] and planet not in ('Rahu', 'Ketu'):
                t = find_change(S, lambda x: planet_state(S, x, planet)[1], jd, nxt)
                ev.append({'kind': 'station', 'planet': planet, 'jd': t, 'retro': cur[1], 'sign': cur[0]})
        prev = cur
        jd = nxt
    return ev


def dasa_lords(S, jd, depth):
    return tuple(l['lord'] for l in G.dasa_path(S.chart, jd)[:depth])


def scan_dasa(S, jd0, jd1, step, depth):
    ev = []
    jd = jd0
    prev = dasa_lords(S, jd, depth)
    while jd < jd1:
        nxt = min(jd + step, jd1)
        cur = dasa_lords(S, nxt, depth)
        if cur != prev:
            t = find_change(S, lambda x: dasa_lords(S, x, depth), jd, nxt)
            lvl = next((i for i in range(min(len(cur), len(prev))) if cur[i] != prev[i]), 0)
            ev.append({'kind': 'dasa', 'level': lvl, 'jd': t, 'from': prev[lvl], 'to': cur[lvl]})
        prev = cur
        jd = nxt
    return ev


LEVEL = ['Mahadasa', 'Antardasa', 'Pratyantardasa']


def event_text(S, ev):
    r = S.at(ev['jd'] + 0.6)
    rows = {o['planet']: o for o in r['planets']}
    tz = S.tz
    when = fmt(ev['jd'], tz)
    if ev['kind'] == 'ingress':
        o = rows[ev['planet']]
        p = ev['planet']
        axis = f" Ketu moves with it." if p == 'Rahu' else (' Rahu moves with it.' if p == 'Ketu' else '')
        return {'jd': ev['jd'], 'when': when, 'big': p in SLOW, 'title': f"{p} enters {SIGNS[ev['to']]}",
                'text': f"{p} moves from {SIGNS[ev['from']]} into {SIGNS[ev['to']]}, your {ordn(o['house_lagna'])} house from lagna ({o['area']}) and {ordn(o['house_moon'])} from your Moon. {o['effect']}.{axis}"
                }
    if ev['kind'] == 'station':
        o = rows[ev['planet']]
        p = ev['planet']
        if ev['retro']:
            txt = f"{p} turns retrograde in {SIGNS[ev['sign']]}, your {ordn(o['house_lagna'])} house from lagna and {ordn(o['house_moon'])} from Moon. " + RETRO_TXT[p]
        else:
            txt = f"{p} turns direct in {SIGNS[ev['sign']]}, your {ordn(o['house_lagna'])} house from lagna and {ordn(o['house_moon'])} from Moon. " + DIRECT_TXT[p]
        return {'jd': ev['jd'], 'when': when, 'big': p in ('Jupiter', 'Saturn'), 'title': f"{p} turns {'retrograde' if ev['retro'] else 'direct'}", 'text': txt}
    lv = ev['level']
    path = r['lens']['path']
    l = path[lv] if lv < len(path) else None
    txt = f"The {LEVEL[lv]} changes from {ev['from']} to {ev['to']}."
    if l:
        txt += f" {ev['to']} sits in your {ordn(l['house_lagna'])} house from lagna ({G.HOUSE_AREA[l['house_lagna'] - 1]}) and {ordn(l['house_moon'])} from Moon, so the themes of {THEME[ev['to']]} lead from now. {GT.combo_tone(l)}"
    return {'jd': ev['jd'], 'when': when, 'big': lv <= 1, 'title': f"{LEVEL[lv]}: {ev['from']} to {ev['to']}", 'text': txt}


# ---------------------------------------------------------------- one period
def period_view(S, kind, d0, d1, title):
    """kind 'month' or 'year'. d0, d1: local dates (inclusive start, exclusive end)."""
    step = 2 if kind == 'month' else 10
    samples = sample_period(S, d0, d1, step)
    dom, place = summarise(samples)
    pct = overall(dom)
    lab = label(pct)
    jd0, jd1 = to_jd(d0, S.tz, 0), to_jd(d1, S.tz, 0)
    events = []
    movers = FAST + SLOW if kind == 'month' else SLOW + ['Mars', 'Mercury', 'Venus']
    for p in movers:
        stp = 2.0 if p in FAST else 6.0
        events += scan_planet(S, p, jd0, jd1, stp)
    events += scan_dasa(S, jd0, jd1, 2.0 if kind == 'month' else 6.0, 3 if kind == 'month' else 2)
    if kind == 'year':      # keep the year readable: fast-planet ingresses are left to the month view, only the slow ones and stations stay
        events = [e for e in events if e['kind'] != 'ingress' or e['planet'] in SLOW]
    events.sort(key=lambda e: e['jd'])
    ev_t = [event_text(S, e) for e in events]
    for e in ev_t:
        e['past'] = bool(e['jd'] < S.now)
    sup, cau, steady = areas(dom, place)
    # backdrop: the slow planets, where they sit for most of the period
    back = []
    for p in ['Saturn', 'Jupiter', 'Rahu', 'Ketu']:
        pp = place[p]
        back.append(f"{p} in {pp['sign']} ({ordn(pp['hl'])} from lagna, {ordn(pp['hm'])} from Moon): {pp['effect'][0].lower() + pp['effect'][1:]}.")
    mov = []
    if kind == 'month':
        for p in FAST:
            pp = place[p]
            mov.append(f"{p} in {pp['sign']} ({ordn(pp['hl'])} from lagna, {ordn(pp['hm'])} from Moon): {pp['effect'][0].lower() + pp['effect'][1:]}.")
    # how the period moves: compare first and last third
    third = max(len(samples) // 3, 1)
    a, _ = summarise(samples[:third])
    b, _ = summarise(samples[-third:])
    la, lb = label(overall(a)), label(overall(b))
    order = ['Testing', 'Go gently', 'Mixed', 'Supportive', 'Strong']
    drift = order.index(lb) - order.index(la)
    unit = 'month' if kind == 'month' else 'year'
    if drift > 0:
        trend = f"The {unit} opens on a {TONE_SHORT[la].lower()} note and improves toward the end."
    elif drift < 0:
        trend = f"The {unit} opens on a {TONE_SHORT[la].lower()} note and asks for more care toward the end."
    else:
        trend = f"The tone stays fairly even through the {unit}, and the dated changes below shape which areas lead."
    # flags active in the middle of the period
    mid = samples[len(samples) // 2][1]
    seen = {}
    for d, r in samples:
        for fl in r['flags']:
            x = seen.setdefault(fl['title'], {'title': fl['title'], 'text': fl['text'], 'a': d, 'b': d})
            x['b'] = d
    flags = []
    for x in seen.values():
        full = x['a'] == samples[0][0] and x['b'] >= samples[-1][0] - timedelta(days=step)
        sp = 'through the whole period' if full else f"{x['a'].day} {MONTHS[x['a'].month - 1][:3]} to {x['b'].day} {MONTHS[x['b'].month - 1][:3]}"
        flags.append({'title': x['title'], 'text': x['text'], 'span': sp})
    # dasa running
    lens = mid['lens']
    path = lens['path']
    names = {d['id']: d['name'] for d in mid['domains']}
    dparas = [f"Running dasa: {path[0]['lord']} Mahadasa, {path[1]['lord']} Antardasa" + (f", {path[2]['lord']} Pratyantardasa" if len(path) > 2 else '') + '.'
              + (f" The Mahadasa lord brings out {', '.join(names[i] for i in lens['md_domains'][:4])}{' and others' if len(lens['md_domains']) > 4 else ''}." if lens['md_domains'] else '')
              + (f" The Antardasa lord brings out {', '.join(names[i] for i in lens['ad_domains'][:4])}{' and others' if len(lens['ad_domains']) > 4 else ''}." if lens['ad_domains'] else '')
              + ' Transits to these areas count for more.']
    months = []
    if kind == 'year':
        for m in range(12):
            ms = [(d, r) for d, r in samples if d.month == m + 1]
            if not ms:
                continue
            dm, pm = summarise(ms)
            su, ca, _ = areas(dm, pm)
            months.append({'month': MONTHS[m], 'tone': TONE_SHORT[label(overall(dm))], 'support': [x['area'] for x in su[:2]], 'care': [x['area'] for x in ca[:2]]})
    ov = f"{title} is {TONE_PHRASE[lab]}. " + (f"Supportive areas: {', '.join(x['area'] for x in sup)}. " if sup else '') + (f"Areas that need care and focus: {', '.join(x['area'] for x in cau)}. " if cau else 'No area is under real pressure. ') + trend
    return {'title': title, 'tone': TONE_SHORT[lab], 'phrase': TONE_PHRASE[lab], 'overview': ov, 'trend': trend, 'dlords': [l['lord'] for l in path[:3]], 'backdrop': back, 'movers': mov, 'supportive': sup, 'caution': cau,
            'steady': steady, 'dasa': dparas, 'flags': flags, 'events': ev_t, 'months': months,
            '_dom': {k: {'pct': v['pct'], 'drv': v['drv'], 'name': v['name'], 'id': v['id']} for k, v in dom.items()}, '_place': place}


def change_view(A, B, kind, S, d0b):
    """How things move from period A to period B, with the reason."""
    unit = 'month' if kind == 'month' else 'year'
    better, worse = [], []
    for k, a in A['_dom'].items():
        b = B['_dom'][k]
        d = b['pct'] - a['pct']
        if abs(d) < 8 or label(a['pct']) == label(b['pct']):
            continue
        # which planets drive the change
        dd = {p: b['drv'].get(p, 0.0) - a['drv'].get(p, 0.0) for p in set(a['drv']) | set(b['drv'])}
        pl = sorted(dd, key=lambda p: -abs(dd[p]))[:2]
        why = []
        for p in pl:
            if abs(dd[p]) < 0.15:
                continue
            pa, pb = A['_place'].get(p), B['_place'].get(p)
            if pa and pb and (pa['hl'], pa['hm']) != (pb['hl'], pb['hm']):
                why.append(f"{p} moves from your {ordn(pa['hl'])} to {ordn(pb['hl'])} house from lagna ({ordn(pa['hm'])} to {ordn(pb['hm'])} from Moon): {pb['effect'][0].lower() + pb['effect'][1:]}")
            elif pb:
                if A['dlords'] != B['dlords']:
                    why.append(f"{p} stays where it is, but the running dasa moves from {'/'.join(A['dlords'])} to {'/'.join(B['dlords'])}, which changes how strongly it acts")
        item = {'area': a['name'], 'from': TONE_SHORT[label(a['pct'])], 'to': TONE_SHORT[label(b['pct'])], 'why': '. '.join(why) + ('.' if why else '')}
        (better if d > 0 else worse).append((abs(d), item))
    better = [x for _, x in sorted(better, key=lambda t: -t[0])][:4]
    worse = [x for _, x in sorted(worse, key=lambda t: -t[0])][:4]
    la, lb = A['tone'], B['tone']
    if la == lb:
        head = f"The overall tone stays {la.lower()} from {A['title']} to {B['title']}, so the change shows in which areas lead."
    else:
        head = f"The overall tone moves from {la.lower()} in {A['title']} to {lb.lower()} in {B['title']}."
    return {'head': head, 'better': better, 'worse': worse, 'unit': unit}


def build(chart, tz, params, when, kind):
    d = when
    if kind == 'month':
        a0 = datetime(d.year, d.month, 1).date()
        a1 = (datetime(d.year, d.month, 28).date() + timedelta(days=4)).replace(day=1)
        b1 = (datetime(a1.year, a1.month, 28).date() + timedelta(days=4)).replace(day=1)
        titles = (f"{MONTHS[a0.month - 1]} {a0.year}", f"{MONTHS[a1.month - 1]} {a1.year}")
        spans = ((a0, a1), (a1, b1))
    else:
        a0 = datetime(d.year, 1, 1).date()
        a1 = datetime(d.year + 1, 1, 1).date()
        b1 = datetime(d.year + 2, 1, 1).date()
        titles = (str(a0.year), str(a1.year))
        spans = ((a0, a1), (a1, b1))
    S = Sampler(chart, tz, params)
    S.now = to_jd(d, tz, 0) + 0.5
    A = period_view(S, kind, *spans[0], titles[0])
    B = period_view(S, kind, *spans[1], titles[1])
    ch = change_view(A, B, kind, S, spans[1][0])
    for X in (A, B):
        X.pop('_dom'); X.pop('_place')
    return {'kind': kind, 'periods': [A, B], 'change': ch, 'today': d.strftime('%Y-%m-%d')}
