"""Jyotisha Tejas engine API without a web server: runs inside Pyodide in the offline app.
Each handler takes its JSON body through request.get_json() and returns plain data."""
import json
import os
import sys
from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

import swisseph as swe

import importlib
from jh import core, panchanga, places


class _Lazy:
    """Module imported on first use. The engine preloads these in the background after start-up (see preload_step)."""
    def __init__(self, name):
        object.__setattr__(self, '_n', name)

    def __getattr__(self, a):
        return getattr(importlib.import_module('jh.' + self._n), a)


strength, dasa, transit, kp, tajaka, prasna, movetools, muhurta, market, cal, gochara, world, outlook, reading = (
    _Lazy(n) for n in ('strength', 'dasa', 'transit', 'kp', 'tajaka', 'prasna', 'movetools', 'muhurta', 'market', 'cal', 'gochara', 'world', 'outlook', 'reading'))
_PRELOAD = ['cal', 'muhurta', 'market', 'tajaka', 'kp', 'prasna', 'strength', 'dasa', 'transit', 'gochara', 'world', 'movetools']


def preload_step(i):
    """Import one deferred module; returns how many are left. Called from the worker while idle."""
    if i < len(_PRELOAD):
        importlib.import_module('jh.' + _PRELOAD[i])
    return len(_PRELOAD) - i - 1
from jh.consts import *

ROUTES = {}


def route(path):
    def deco(f):
        ROUTES[path] = f
        return f
    return deco


class _Req:
    data = None

    def get_json(self):
        return self.data


request = _Req()


def jsonify(x):
    return x


def dispatch(path, body_json):
    """Entry point used by the page: returns a JSON string."""
    try:
        request.data = json.loads(body_json) if body_json else {}
        return json.dumps(ROUTES[path]())
    except Exception as e:
        return json.dumps({'error': str(e)})


# ---------------------------------------------------------------- helpers
def parse_birth(d):
    b = dict(d)
    if 'date' in d and d['date']:
        y, m, dd = [int(x) for x in d['date'].split('-')]
        b.update(year=y, month=m, day=dd)
    if 'time' in d and d['time']:
        parts = [int(float(x)) for x in d['time'].split(':')]
        while len(parts) < 3:
            parts.append(0)
        b.update(hour=parts[0], minute=parts[1], second=parts[2])
    for k in ('year', 'month', 'day', 'hour', 'minute'):
        b[k] = int(b[k])
    b['second'] = int(b.get('second') or 0)
    b['lat'] = float(b['lat'])
    b['lon'] = float(b['lon'])
    tz = b.get('tz')
    if tz in (None, ''):
        tz = places.tz_for(b['lat'], b['lon'])
        if not tz:
            raise ValueError('Time zone required')
    b['tz'] = tz
    return b


def parse_cfg(d):
    cfg = dict(core.DEFAULT_CFG)
    for k, v in (d or {}).items():
        if k in cfg and v not in (None, ''):
            cfg[k] = float(v) if k == 'year_days' else v
    return cfg


@lru_cache(maxsize=64)
def _chart_cached(key):
    b, cfg = json.loads(key)
    return core.build_chart(b, cfg)


def get_chart(data):
    b = parse_birth(data['birth'])
    cfg = parse_cfg(data.get('cfg'))
    return _chart_cached(json.dumps([b, cfg], sort_keys=True))


def fnum(x, n=4):
    return round(float(x), n)


def pl_view(p):
    return {'name': p['name'], 'sign': p['sign'], 'sign_name': SIGNS[p['sign']], 'deg': fnum(p['deg']), 'dms': core.dms(p['deg']),
            'lon': fnum(p['lon']), 'nak': p['nak'], 'pada': p['pada'], 'nak_lord': p['nak_lord'], 'house': p['house'],
            'dignity': p.get('dignity', '-'), 'states': p.get('states', []), 'dig_pts': dignity_points(p['name']), 'rel': p.get('rel', ''), 'retro': bool(p.get('retro')), 'combust': bool(p.get('combust')),
            'speed': fnum(p.get('speed', 0), 4)}


def dignity_points(name):
    """Peak exaltation, deepest debilitation and Mulatrikona range for the seven planets."""
    if name not in EXALT_POINT:
        return None
    ex, de = EXALT_POINT[name], DEBIL_POINT[name]
    ms, a, b = MOOLATRIKONA[name]
    wd = lambda x: f'{int(round(x))}\u00b0' if abs(x - round(x)) < 1e-6 else core.dms(x)   # whole degrees when there are no minutes
    return {'exalt': {'sign': SIGNS[int(ex // 30)], 'deg': wd(ex % 30)},
            'debil': {'sign': SIGNS[int(de // 30)], 'deg': wd(de % 30)},
            'mt': {'sign': SIGNS[ms], 'sign_idx': ms, 'from': wd(a), 'to': wd(b)}}


def pos_view(name, v):
    if not v.get('nak') and v.get('deg') is not None:      # special lagnas and some upagrahas carry no star: derive it from the longitude
        lon = (v['sign'] * 30 + v['deg']) % 360
        i = int(lon // (360 / 27))
        v = {**v, 'nak': NAKSHATRAS[i], 'pada': int((lon % (360 / 27)) // (360 / 108)) + 1, 'nak_lord': NAK_LORD[i]}
    return {'name': name, 'sign': v['sign'], 'sign_name': SIGNS[v['sign']], 'deg': fnum(v['deg']), 'dms': core.dms(v['deg']),
            'nak': v.get('nak'), 'pada': v.get('pada'), 'nak_lord': v.get('nak_lord') or (NAK_LORD[NAKSHATRAS.index(v['nak'])] if v.get('nak') else None), 'house': v.get('house')}


MARANA = {'Sun': 12, 'Moon': 8, 'Mars': 7, 'Mercury': 7, 'Jupiter': 3, 'Venus': 6, 'Saturn': 1, 'Rahu': 9}
DIGH = {'Jupiter': 1, 'Mercury': 1, 'Sun': 10, 'Mars': 10, 'Saturn': 7, 'Moon': 4, 'Venus': 4}


def varga_marks(x):
    """Per-planet marks inside one chart: dignity or relation, digbala, maranakaraka sthana, parivartana."""
    pl, asc = x['planets'], x['asc']
    seven = [p for p in SEVEN if p in pl]
    out = {}
    for p in pl:
        s = pl[p]
        h = (s - asc) % 12 + 1
        m = {'h': h, 'dg': DIGH.get(p) == h, 'mk': MARANA.get(p) == h, 'pv': None, 'd': ''}
        if p in seven:
            d = core.sign_dignity(p, s, pl)
            m['d'] = {'exalted': 'exalted', 'debilitated': 'debilitated', 'own': 'own'}.get(d, d)
            lord = SIGN_LORD[s]
            if lord != p and lord in pl and pl[lord] is not None and pl[lord] in OWN_SIGNS[p] and lord in seven:
                m['pv'] = lord
        out[p] = m
    return out


def _varga_view(x):
    r4 = lambda m: {k: fnum(v) for k, v in m.items()}
    return {'marks': varga_marks(x), 'name': x['name'], 'asc': x['asc'], 'asc_deg': fnum(x['asc_deg']), 'planets': x['planets'], 'pos': r4(x['pos']),
            'upa': x['upa'], 'upa_pos': r4(x['upa_pos']), 'lagnas': x['lagnas'], 'lagna_pos': r4(x['lagna_pos'])}


CHALIT_METHODS = [
    ('equal_madhya', 'Equal, Lagna degree as the centre of bhava 1'),
    ('equal_start', 'Equal, Lagna degree as the start of bhava 1'),
    ('sripati', 'Sripati (Porphyry-based, midpoints between centres)'),
    ('porphyry', 'Porphyry (quadrants trisected, cusps are starts)'),
    ('placidus', 'Placidus (KP)'),
    ('koch', 'Koch'),
    ('whole_sign', 'Whole sign (same as Rasi)'),
]


def _sripati_mid(asc, mc):
    q = [asc, (mc + 180) % 360, (asc + 180) % 360, mc]   # H1, H4, H7, H10
    h = {1: q[0], 4: q[1], 7: q[2], 10: q[3]}
    for a_h, b_h in ((1, 4), (4, 7), (7, 10), (10, 1)):
        a, b = h[a_h], h[b_h]
        span = (b - a) % 360
        for j in range(1, 3):
            h[(a_h + j - 1) % 12 + 1] = (a + span * j / 3.0) % 360
    return [h[i] for i in range(1, 13)]


def _mid_between(beg):
    return [(beg[i] + ((beg[(i + 1) % 12] - beg[i]) % 360) / 2.0) % 360 for i in range(12)]


def chalit_view(c, method='equal_madhya'):
    """Bhava Chalit for one method. beg[i] is where bhava i+1 starts, mid[i] its centre."""
    asc, mc = float(c['asc']['lon']) % 360, float(c['mc']) % 360
    note = ''
    used = method

    def swe_cusps(code):
        m = c['meta']
        try:
            core.set_ayanamsa(m['cfg'].get('ayanamsa'))
        except Exception:
            pass
        cu, _a = core.swe.houses_ex(float(m['jd']), float(m['lat']), float(m['lon']), code, core.swe.FLG_SIDEREAL)
        return [float(x) % 360 for x in cu[:12]]

    if method == 'equal_madhya':
        mid = [(asc + 30 * i) % 360 for i in range(12)]
        beg = [(x - 15) % 360 for x in mid]
    elif method == 'equal_start':
        beg = [(asc + 30 * i) % 360 for i in range(12)]
        mid = [(x + 15) % 360 for x in beg]
    elif method == 'whole_sign':
        s0 = int(asc // 30) * 30
        beg = [(s0 + 30 * i) % 360 for i in range(12)]
        mid = [(x + 15) % 360 for x in beg]
    elif method == 'sripati':
        mid = _sripati_mid(asc, mc)
        beg = [(mid[i - 1] + ((mid[i] - mid[i - 1]) % 360) / 2.0) % 360 for i in range(12)]
    else:   # porphyry, placidus, koch: the cusps are the starts
        code = {'porphyry': b'O', 'placidus': b'P', 'koch': b'K'}.get(method, b'O')
        try:
            beg = swe_cusps(code)
        except Exception:
            used = 'porphyry'
            note = 'Placidus and Koch cannot be worked out this far from the equator, so Porphyry is shown.'
            try:
                beg = swe_cusps(b'O')
            except Exception:
                q = _sripati_mid(asc, mc)
                beg = q
        mid = _mid_between(beg)
    rows = []
    for i in range(12):
        rows.append({'house': i + 1, 'begin': core.dms(beg[i] % 30), 'begin_sign': int(beg[i] // 30), 'madhya': core.dms(mid[i] % 30),
                     'madhya_sign': int(mid[i] // 30), 'end': core.dms(beg[(i + 1) % 12] % 30), 'end_sign': int(beg[(i + 1) % 12] // 30)})
    planets = {}
    for p in c['planets']:
        lon = float(p['lon']) % 360
        for i in range(12):
            if (lon - beg[i]) % 360 < (beg[(i + 1) % 12] - beg[i]) % 360:
                planets[p['name']] = i + 1
                break
    return {'method': used, 'asked': method, 'note': note, 'rows': rows, 'planets': planets, 'asc_sign': c['asc']['sign']}


def chart_view(c, with_strength=True):
    vargas = core.all_vargas(c)
    v = {
        'meta': {'name': c['meta']['name'], 'place': c['meta']['place'], 'lat': c['meta']['lat'], 'lon': c['meta']['lon'],
                 'tz_offset': c['meta']['tz_offset'], 'local': c['meta']['local'], 'ayanamsa': c['meta']['ayanamsa'],
                 'ayanamsa_value': core.dms(c['meta']['ayanamsa_value']), 'is_day': c['meta']['is_day'],
                 'jd': fnum(c['meta']['jd'], 6), 'cfg': c['meta']['cfg']},
        'asc': pos_view('Lagna', c['asc']),
        'planets': [pl_view(p) for p in c['planets']],
        'upagrahas': [pos_view(k, x) for k, x in c['upagrahas'].items()],
        'lagnas': [pos_view(k, x) for k, x in c['lagnas'].items()],
        'karakas8': c['karakas8'], 'karakas7': c['karakas7'],
        'vargas': {str(n): _varga_view(x) for n, x in vargas.items()},
        'arudhas': {str(n): [a['sign'] for a in row] for n, row in core.arudhas_for(c, VARGAS).items()},
        'panchanga': panchanga.birth_panchanga(c),
        'signs': SIGNS, 'sign_abbr': SIGN_ABBR,
    }
    d9 = vargas[9]['planets']
    DIGHOUSE = {'Jupiter': 1, 'Mercury': 1, 'Sun': 10, 'Mars': 10, 'Saturn': 7, 'Moon': 4, 'Venus': 4}
    for pv in v['planets']:
        pv['vargottama'] = pv['name'] in d9 and d9[pv['name']] == pv['sign']
        pv['digbala'] = DIGHOUSE.get(pv['name']) == pv['house']
        _m = v['vargas']['1']['marks'].get(pv['name'], {})
        pv['marana'] = bool(_m.get('mk'))
        pv['parivartana'] = _m.get('pv')
    v['chalit_all'] = {m: chalit_view(c, m) for m, _l in CHALIT_METHODS}
    v['chalit'] = v['chalit_all']['equal_madhya']
    v['chalit_methods'] = [[m, l] for m, l in CHALIT_METHODS]
    if with_strength:
        sb = strength.shadbala(c)
        v['shadbala'] = {p: {k: fnum(x, 2) if isinstance(x, float) else x for k, x in r.items()} for p, r in sb['planets'].items()}
        v['shadbala_notes'] = sb['notes']
        v['vimsopaka'] = strength.vimsopaka(c)
        v['avasthas'] = strength.avasthas(c)
        av = {}
        for n, x in vargas.items():
            av[str(n)] = strength.ashtakavarga({p: x['planets'][p] for p in PLANETS}, x['asc'])
        v['ashtakavarga'] = av
    return v


def err(e, code=400):
    raise e if isinstance(e, Exception) else ValueError(str(e))


# ---------------------------------------------------------------- calculations
@route('/api/chart')
def api_chart():
    try:
        c = get_chart(request.get_json())
        return jsonify(chart_view(c))
    except Exception as e:
        return err(e)


@route('/api/panchanga/day')
def api_pday():
    try:
        d = request.get_json()
        y, m, dd = [int(x) for x in d['date'].split('-')]
        tz = d.get('tz') or places.tz_for(float(d['lat']), float(d['lon']))
        return jsonify(panchanga.panchanga_day(y, m, dd, float(d['lat']), float(d['lon']), tz, parse_cfg(d.get('cfg'))))
    except Exception as e:
        return err(e)


@route('/api/transits')
def api_transits():
    try:
        d = request.get_json()
        lat, lon = float(d['lat']), float(d['lon'])
        tz = d.get('tz') or places.tz_for(lat, lon)
        return jsonify(panchanga.transit_ingress(d['when'], lat, lon, tz, parse_cfg(d.get('cfg'))))
    except Exception as e:
        return err(e)


@route('/api/home')
def api_home():
    try:
        d = request.get_json()
        lat, lon = float(d['lat']), float(d['lon'])
        tz = d.get('tz') or places.tz_for(lat, lon)
        return jsonify(panchanga.home_snapshot(d['when'], lat, lon, tz, parse_cfg(d.get('cfg'))))
    except Exception as e:
        return err(e)


@route('/api/calendar/month')
def api_calmonth():
    try:
        d = request.get_json()
        lat, lon = float(d['lat']), float(d['lon'])
        tz = d.get('tz') or places.tz_for(lat, lon)
        return jsonify({'days': cal.month(int(d['year']), int(d['month']), lat, lon, tz, parse_cfg(d.get('cfg')), d.get('state') or None, d.get('solar') or None, int(d.get('hadj') or 0))})
    except Exception as e:
        return err(e)


@route('/api/calendar/range')
def api_calrange():
    try:
        d = request.get_json()
        lat, lon = float(d['lat']), float(d['lon'])
        tz = d.get('tz') or places.tz_for(lat, lon)
        y, m, dd = [int(x) for x in d['from'].split('-')]
        return jsonify({'days': cal.range_(y, m, dd, int(d['days']), lat, lon, tz, parse_cfg(d.get('cfg')))})
    except Exception as e:
        return err(e)


@route('/api/alerts/plan')
def api_alertplan():
    try:
        d = request.get_json()
        lat, lon = float(d['lat']), float(d['lon'])
        tz = d.get('tz') or places.tz_for(lat, lon)
        y, m, dd = [int(x) for x in d['from'].split('-')]
        return jsonify({'items': cal.plan(d['rules'], y, m, dd, int(d.get('days', 14)), lat, lon, tz, parse_cfg(d.get('cfg')), d.get('person'))})
    except Exception as e:
        return err(e)


@route('/api/panchanga/month')
def api_pmonth():
    try:
        d = request.get_json()
        tz = d.get('tz') or places.tz_for(float(d['lat']), float(d['lon']))
        return jsonify(panchanga.panchanga_month(int(d['year']), int(d['month']), float(d['lat']), float(d['lon']), tz, parse_cfg(d.get('cfg'))))
    except Exception as e:
        return err(e)


def _now_jd(tz, when=None):
    if when:
        dt = datetime.fromisoformat(when.replace('T', ' ')).replace(tzinfo=ZoneInfo(tz))
    else:
        dt = datetime.now(ZoneInfo(tz))
    u = dt.astimezone(ZoneInfo('UTC'))
    return swe.julday(u.year, u.month, u.day, u.hour + u.minute / 60 + u.second / 3600), dt


@route('/api/dasa')
def api_dasa():
    try:
        d = request.get_json()
        c = get_chart(d)
        v = dasa.vimsottari(c, depth=int(d.get('depth', 3)))
        tz = d.get('tz') or c['meta']['input'].get('tz')
        jd, dt = _now_jd(tz, d.get('when'))
        v['at'] = {'when': dt.strftime('%Y-%m-%d %H:%M'), 'path': dasa.dasa_at(c, jd, 5)}
        # trim helper jd fields to keep payload light
        def strip(rows):
            for r in rows:
                r.pop('start_jd', None); r.pop('end_jd', None)
                if 'sub' in r:
                    strip(r['sub'])
        strip(v['periods'])
        return jsonify(v)
    except Exception as e:
        return err(e)


def _loc(d, c):
    """Location for transit views: defaults to the birth place."""
    loc = d.get('loc') or {}
    lat = float(loc['lat']) if loc.get('lat') not in (None, '') else c['meta']['lat']
    lon = float(loc['lon']) if loc.get('lon') not in (None, '') else c['meta']['lon']
    tz = loc.get('tz') or c['meta']['input'].get('tz') or places.tz_for(lat, lon)
    return lat, lon, tz, loc.get('label') or c['meta']['place']


def _transit_response(d, c, jd):
    lat, lon, tz, label = _loc(d, c)
    cfg = parse_cfg(d.get('cfg'))
    s = transit.snapshot(c, jd)
    off = core.offset_for_jd(jd, tz)
    s['when'] = core.fmt_local(jd, off, secs=False)
    s['when_iso'] = core.fmt_local(jd, off, secs=True).replace(' ', 'T')
    tc = core.build_chart({'jd': jd, 'tz_offset': off, 'lat': lat, 'lon': lon, 'name': 'Transit', 'place': label, 'tz': tz}, cfg)
    s['chart'] = chart_view(tc, with_strength=False)
    s['loc'] = {'lat': lat, 'lon': lon, 'tz': tz, 'label': label, 'utc_offset': off}
    s['transit_lagna'] = {'sign': SIGNS[tc['asc']['sign']], 'dms': core.dms(tc['asc']['deg'])}
    return s


@route('/api/transit')
def api_transit():
    try:
        d = request.get_json()
        c = get_chart(d)
        lat, lon, tz, label = _loc(d, c)
        jd, dt = _now_jd(tz, d.get('when'))
        return jsonify(_transit_response(d, c, jd))
    except Exception as e:
        return err(e)


@route('/api/transit/signtimes')
def api_signtimes():
    """Time for one transiting body (or the lagna) to enter the next and the previous sign."""
    try:
        d = request.get_json()
        c = get_chart(d)
        lat, lon, tz, label = _loc(d, c)
        jd, dt = _now_jd(tz, d.get('when'))
        body = d['body']
        if body not in movetools.BODIES:
            raise ValueError('Unknown body')
        cfg = parse_cfg(d.get('cfg'))
        with core.LOCK:
            core.set_ayanamsa(cfg['ayanamsa'])
            r = movetools.sign_times(body, jd, cfg, lat, lon, tz)
        r['body'] = body
        return jsonify(r)
    except Exception as e:
        return err(e)


@route('/api/transit/move')
def api_transit_move():
    """Move a transiting body or the lagna to a chosen sign and degree; return all transits at the moment it gets there."""
    try:
        d = request.get_json()
        c = get_chart(d)
        lat, lon, tz, label = _loc(d, c)
        jd, dt = _now_jd(tz, d.get('when'))
        body = d['body']
        if body not in movetools.BODIES:
            raise ValueError('Unknown body')
        sign = int(d['sign']); deg = float(d['deg'])
        if not (0 <= sign <= 11 and 0 <= deg < 30):
            raise ValueError('Sign must be 0-11 and degree 0 to under 30')
        cfg = parse_cfg(d.get('cfg'))
        target = sign * 30 + deg
        ev = movetools.find_reach(body, target, jd, cfg, lat, lon, tz, d.get('direction', 'next'))
        if ev is None:
            raise ValueError(f'{body} does not reach {SIGNS[sign]} {core.dms(deg)} within the search window ' +
                             f'({movetools.REACH_HORIZON[body]} days {"after" if d.get("direction", "next") == "next" else "before"} this time)')
        s = _transit_response(d, c, ev['jd'])
        ev.update({'body': body, 'sign': SIGNS[sign], 'deg': core.dms(deg), 'from_when': core.fmt_local(jd, core.offset_for_jd(jd, tz), secs=False)})
        s['moved'] = ev
        return jsonify(s)
    except Exception as e:
        return err(e)


@route('/api/transit/calendar')
def api_tcal():
    try:
        d = request.get_json()
        c = get_chart(d)
        lat, lon, tz, label = _loc(d, c)
        jd, dt = _now_jd(tz, d.get('from'))
        months = int(d.get('months', 24))
        cal = transit.calendar(c, jd, jd + months * 30.4375, tz)
        for segs in cal['segments'].values():
            for s in segs:
                s['start_jd'] = fnum(s['start_jd'], 4); s['end_jd'] = fnum(s['end_jd'], 4)
        return jsonify(cal)
    except Exception as e:
        return err(e)


@route('/api/kp')
def api_kp():
    try:
        d = request.get_json()
        c = get_chart(d)
        t = kp.kp_table(c, int(d.get('depth', 5)))
        for r in t['rows']:
            r['lon'] = fnum(r['lon'])
        return jsonify(t)
    except Exception as e:
        return err(e)


def _annual_view(res):
    c = res['chart']
    out = {k: v for k, v in res.items() if k != 'chart'}
    out['chart'] = chart_view(c, with_strength=False)
    out['mudda'] = tajaka.mudda_dasa(c, res.get('return_jd'))
    return out


@route('/api/varsha')
def api_varsha():
    try:
        d = request.get_json()
        c = get_chart(d)
        if d.get('age') in (None, ''):
            tz = d.get('tz') or c['meta']['input'].get('tz')
            _, dt = _now_jd(tz)
            age = dt.year - c['meta']['input']['year']
        else:
            age = int(d['age'])
        r = tajaka.varshaphala(c, age, d.get('annual_tz') or None, _opt(d.get('lat')), _opt(d.get('lon')))
        out = _annual_view(r)
        for k in ('harsha_bala', 'pancha_vargeeya'):
            out[k] = {p: {a: (fnum(b, 2) if isinstance(b, float) else b) for a, b in x.items()} for p, x in r[k].items()}
        return jsonify(out)
    except Exception as e:
        return err(e)


@route('/api/tp')
def api_tp():
    try:
        d = request.get_json()
        c = get_chart(d)
        if d.get('age') in (None, ''):
            tz = d.get('tz') or c['meta']['input'].get('tz')
            _, dt = _now_jd(tz)
            age = dt.year - c['meta']['input']['year']
        else:
            age = int(d['age'])
        r = tajaka.tithi_pravesha(c, age, d.get('annual_tz') or None, _opt(d.get('lat')), _opt(d.get('lon')))
        return jsonify(_annual_view(r))
    except Exception as e:
        return err(e)


def _opt(x):
    return None if x in (None, '') else float(x)


@route('/api/prasna')
def api_prasna():
    try:
        d = request.get_json()
        mode = int(d.get('mode', 108))
        n = int(d['number'])
        res = prasna.from_108(n) if mode == 108 else prasna.from_249(n)
        out = {'mode': mode, 'lagna': res}
        if d.get('birth'):
            c = get_chart(d)
            asc = res['rasi_idx']
            pl = {p['name']: p['sign'] for p in c['planets']}
            out['chart'] = {'asc': asc, 'planets': pl, 'degs': {p['name']: fnum(p['deg']) for p in c['planets']},
                            'when': c['meta']['local'], 'place': c['meta']['place'],
                            'houses': {p['name']: (p['sign'] - asc) % 12 + 1 for p in c['planets']}}
            nav = core.varga_sign(res['lagna_lon'] + 0.01, 9)
            out['chart']['navamsa'] = {'asc': nav, 'planets': {p['name']: core.varga_sign(p['lon'], 9) for p in c['planets']},
                                       'degs': {p['name']: fnum(core.varga_deg(p['lon'], 9)) for p in c['planets']}}
        return jsonify(out)
    except Exception as e:
        return err(e)




# ---------------------------------------------------------------- muhurta
def _mloc(d):
    lat, lon = float(d['lat']), float(d['lon'])
    return lat, lon, (d.get('tz') or places.tz_for(lat, lon)), parse_cfg(d.get('cfg'))


@route('/api/muhurta/person')
def api_mperson():
    d = request.get_json()
    if d.get('birth'):
        c = get_chart({'birth': d['birth'], 'cfg': d.get('cfg')})
        p = muhurta.person_from_chart(c, d['birth'].get('name', ''), d.get('sex') or d['birth'].get('gender'))
        return jsonify(p)
    return jsonify(muhurta.person_manual(d['nak'], d.get('pada'), d.get('rasi'), d.get('lagna'), d.get('name', ''), d.get('sex')))


@route('/api/muhurta/guide')
def api_mguide():
    return jsonify(muhurta.guide())


@route('/api/muhurta/scan')
def api_mscan():
    d = request.get_json()
    lat, lon, tz, cfg = _mloc(d)
    return jsonify(muhurta.scan(d['purpose'], d.get('person'), d.get('partner'), d['start'], d.get('days', 7), lat, lon, tz, cfg, d.get('direction'), bool(d.get('light')), d.get('hours')))


@route('/api/muhurta/day')
def api_mday():
    d = request.get_json()
    lat, lon, tz, cfg = _mloc(d)
    return jsonify(muhurta.day_detail(d['purpose'], d.get('person'), d.get('partner'), d['date'], lat, lon, tz, cfg, d.get('direction'), d.get('hours')))


@route('/api/muhurta/at')
def api_mat():
    d = request.get_json()
    lat, lon, tz, cfg = _mloc(d)
    return jsonify(muhurta.explain_at(d['purpose'], d.get('person'), d.get('partner'), d['when'], lat, lon, tz, cfg, d.get('direction')))


@route('/api/muhurta/home')
def api_mhome():
    d = request.get_json()
    lat, lon, tz, cfg = _mloc(d)
    return jsonify(muhurta.home_view(d['when'], d.get('person'), lat, lon, tz, cfg, d.get('purposes')))


# ---------------------------------------------------------------- market view
@route('/api/market/guide')
def api_market_guide():
    return jsonify(market.guide())


@route('/api/market/view')
def api_market_view():
    try:
        d = request.get_json()
        cfg = parse_cfg(d.get('cfg'))
        mk = d.get('market') or None
        chart, loc = None, None
        if mk and mk.get('chart'):
            ch = mk['chart']
            birth = {'name': mk.get('name', ''), 'date': ch['date'], 'time': ch.get('time') or '12:00:00', 'lat': ch['lat'], 'lon': ch['lon'], 'tz': ch['tz'], 'place': ch.get('place', '')}
            chart = dict(get_chart({'birth': birth, 'cfg': d.get('cfg')}))
            chart['lagna_ok'] = bool(ch.get('time_known', True))
            if mk.get('loc'):
                loc = {'lat': float(mk['loc']['lat']), 'lon': float(mk['loc']['lon']), 'tz': mk['loc']['tz']}
        mi = {'id': mk.get('id'), 'name': mk.get('name'), 'note': mk.get('note', '')} if mk else None
        return jsonify(market.evaluate(d['date'], float(d['lat']), float(d['lon']), d.get('tz') or places.tz_for(float(d['lat']), float(d['lon'])), cfg,
                                       d.get('weights'), d.get('norm'), mi, chart, (mk or {}).get('open') or '09:15', loc))
    except Exception as e:
        return err(e)


# ---------------------------------------------------------------- transit reading (gochara)
@route('/api/gochara/guide')
def api_gochara_guide():
    return jsonify(gochara.guide())


@route('/api/gochara/view')
def api_gochara_view():
    try:
        d = request.get_json()
        c = get_chart(d)
        tz = d.get('tz') or c['meta']['input'].get('tz')
        jd, dt = _now_jd(tz, d.get('when'))
        return jsonify(gochara.evaluate(c, jd, d.get('params'), dt.strftime('%Y-%m-%d %H:%M'), tz))
    except Exception as e:
        return err(e)


# ---------------------------------------------------------------- world outlook (mundane)
@route('/api/gochara/outlook')
def api_gochara_outlook():
    try:
        d = request.get_json()
        c = get_chart(d)
        tz = d.get('tz') or c['meta']['input'].get('tz')
        _, dt = _now_jd(tz, d.get('when'))
        return jsonify(outlook.build(c, tz, d.get('params'), dt.date(), 'year' if d.get('kind') == 'year' else 'month'))
    except Exception as e:
        return err(e)


@route('/api/reading')
def api_reading():
    try:
        d = request.get_json()
        c = get_chart(d)
        tz = d.get('tz') or c['meta']['input'].get('tz')
        jd, dt = _now_jd(tz, d.get('when'))
        return jsonify(reading.build(c, jd, tz, dt.strftime('%Y-%m-%d')))
    except Exception as e:
        return err(e)


@route('/api/dasa_reading')
def api_dasa_reading():
    try:
        d = request.get_json()
        c = get_chart(d)
        tz = d.get('tz') or c['meta']['input'].get('tz')
        jd, dt = _now_jd(tz, d.get('when'))
        return jsonify(reading.dasa_reading(c, jd, tz, dt.strftime('%Y-%m-%d')))
    except Exception as e:
        return err(e)


@route('/api/world/view')
def api_world_view():
    try:
        d = request.get_json() or {}
        tz = d.get('tz') or 'UTC'
        jd, dt = _now_jd(tz, d.get('when'))
        v = world.view(jd, tz, dt.strftime('%Y-%m-%d %H:%M'))
        return jsonify(v)
    except Exception as e:
        return err(e)


@route('/api/world/calendar')
def api_world_calendar():
    try:
        d = request.get_json() or {}
        tz = d.get('tz') or 'UTC'
        jd, dt = _now_jd(tz, d.get('when'))
        return jsonify({'events': world.calendar(jd, tz, int(d.get('days', 366)))})
    except Exception as e:
        return err(e)


@route('/api/world/nations')
def api_world_nations():
    try:
        d = request.get_json() or {}
        tz = d.get('tz') or 'UTC'
        jd, dt = _now_jd(tz, d.get('when'))
        return jsonify({'nations': world.nations(jd, tz, get_chart, gochara, dasa)})
    except Exception as e:
        return err(e)
