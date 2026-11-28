#!/usr/bin/env python3
"""Who has the "wrong" Chinese zodiac animal: births before the lunar new year, counted.

Source of the numbers on https://startarot.online/research/wrong-chinese-zodiac-animal.
Needs Python 3 and pyswisseph (``pip install pyswisseph``). Steps, in order:

    python3 wrong_chinese_zodiac.py fetch      # Hong Kong Observatory tables 1901-2100 -> $WRONG_ANIMAL_DATA/hko
    python3 wrong_chinese_zodiac.py compute    # calendar 1900-2100 and the count of births -> $WRONG_ANIMAL_DATA/result.json
    python3 wrong_chinese_zodiac.py validate   # checks; writes $WRONG_ANIMAL_DATA/validation.json
    python3 wrong_chinese_zodiac.py export     # GENERATED files (refuses to write unless validate passed)

Writes (GENERATED - regenerate, do not hand-edit):
    frontend/src/lib/research/wrong-chinese-zodiac.json    data the page renders
    frontend/static/research/wrong-chinese-zodiac.csv      the calendar and every counted series-year
    frontend/static/research/wrong_chinese_zodiac.py       a copy of this script, served next to the page

A copy downloaded from the page runs anywhere: put ``chosen-birthdays-daily.json`` (linked from the
page) and, optionally, ``fire-horse-births.json`` next to it; it then writes the JSON and the CSV next to
itself. $WRONG_ANIMAL_DATA defaults to ./wrong-animal-data next to the script.

The question
------------
Lists of the Chinese zodiac give one animal per Gregorian year ("1988: Dragon"). The animal year does not
start on 1 January. Three different starting lines are in real use:

* **1 January** - the year-list rule, and the actual rule in Japan, where the zodiac has followed the
  Gregorian year since 1873;
* **the lunar new year** - the second new moon after the winter solstice (the third, if a leap month falls
  in between), the rule of the popular Chinese calendar;
* **Lichun**, "spring commences" - the moment the Sun reaches ecliptic longitude 315 degrees, on 3-5
  February, the rule of the fortune-telling tradition (the Four Pillars, BaZi).

Someone born between 1 January and the lunar new year is, by the Chinese calendar, an animal of the
previous year. This script counts how many births that is in real daily birth records, how the share
moves from year to year, and how often the three lines disagree.

Method
------
**Calendar.** New moons and solar terms come from Swiss Ephemeris (built-in Moshier ephemeris, apparent
geocentric longitudes, true equinox of date), located by bisection to under a second. A civil day is the
day at the reference meridian: UTC+8 for China (120 degrees E, in official use since 1929; for 1900-1928 the
script also computes the calendar on Beijing local mean time, UTC+7:45:40, and reports where the two
differ), UTC+7 for Vietnam (the Vietnamese calendar is computed at UTC+7 since 1968 in the North and
1976 in the South), UTC+9 for Korea (reported from 1962 only, see A2; not used in any headline number). Rules, as in the reformed calendar of 1645: a lunar month starts on the day of the
new moon; month 11 is the month that holds the winter solstice; if 13 lunar months lie between two month
11s, the first of them without a principal term (a multiple of 30 degrees of solar longitude) is the
leap month and repeats the number of the month before it; month 1 starts the animal year.
The year's stem and branch follow from the year number: branch (year - 4) mod 12 from the Rat, stem
(year - 4) mod 10 from yang Wood.

**Check against an independent table.** ``fetch`` downloads the Gregorian-lunar conversion tables of the
Hong Kong Observatory for 1901-2100; ``validate`` compares the first day of the 1st lunar month and the
day of "Spring Commences" in every table with the computed dates.

**Births.** Daily counts of births by calendar date from the sister study
(``chosen-birthdays-daily.json``): the USA 1969-1988 and 1994-2014, metropolitan France 1968-2024, England
and Wales 1995-2024, Mexico 2008-2025 and Brazil 2011-2024. For every day the script decides the animal
year under each line and adds the day's births to one of the buckets. The day is the day in the birth
record, i.e. local time; the lunar new year is taken on the same calendar date as in China (the
convention of every year list and calculator; see Limits). On the day of Lichun the answer depends on the
hour of birth: those births are counted as their own bucket and split by the fraction of the UTC day
after the moment (a uniform time of day), which moves no reported share by more than 0.05 points.

Hypotheses - written down before the births were counted
----------------------------------------------------------
See ``HYPOTHESES`` below. H1 and H2 had been seen in a rough exploration on 22 Nov 2026 (the smoothed
366-day northern birth calendar of the zodiac-sign study and a rule of thumb for the new moon) and are
marked so. The rest were written blind. Anything decided after the count goes to ``ADDED_AFTER_COUNT``.

Limits
------
* "Wrong" means wrong against the year list, by the Chinese lunar calendar. Japan's zodiac really does
  change on 1 January, and by Lichun a different set of people changes animal.
* The lunar new year is a civil date in China. A birth in the Americas on the evening before that date is
  already "new year" in Beijing; we follow the convention of dated lists (same calendar date everywhere).
* The birth records are from five Western and Latin American populations. Nothing here says how the
  people of China, Vietnam or Korea are spread over the year.
* Births by day are final counts for all series; no sampling error, but each country's seasonality is
  its own, so the pooled share is a description of these 292 million births, not of the world.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1] if len(HERE.parents) > 1 else HERE
IN_REPO = (REPO_ROOT / 'frontend' / 'src' / 'lib' / 'research').is_dir()
SLUG = 'wrong-chinese-zodiac-animal'
FILE_STEM = 'wrong-chinese-zodiac'
DATA = Path(os.environ.get('WRONG_ANIMAL_DATA') or HERE / 'wrong-animal-data')
HKO = DATA / 'hko'
UA = 'Mozilla/5.0 (research script; startarot.online)'
HKO_URL = 'https://www.hko.gov.hk/en/gts/time/calendar/text/files/T{year}e.txt'
HKO_YEARS = (1901, 2100)
YEARS = (1900, 2100)
DATA_ACCESSED = '2026-11-28'

ANIMALS = ['Rat', 'Ox', 'Tiger', 'Rabbit', 'Dragon', 'Snake', 'Horse', 'Goat', 'Monkey', 'Rooster', 'Dog', 'Pig']
ELEMENTS = ['Wood', 'Fire', 'Earth', 'Metal', 'Water']
BEIJING_LMT_HOURS = 7 + 45 / 60 + 40 / 3600
ZONES = {'cn': 8.0, 'vn': 7.0, 'kr': 9.0}
VIETNAM_FROM = 1968

SERIES = {
    'us_1969': ('USA', 'USA 1969-1988'),
    'us_1994': ('USA', 'USA 1994-2014'),
    'fr': ('France (metropolitan)', 'France 1968-2024'),
    'ew': ('England and Wales', 'England and Wales 1995-2024'),
    'mx_all': ('Mexico', 'Mexico 2008-2025'),
    'br_all': ('Brazil', 'Brazil 2011-2024'),
}

HYPOTHESES = {
    'H1': 'Pooled over all six daily series, between 8.5% and 10.0% of births fall between 1 January and the '
          'day before the Chinese lunar new year. [seen in exploration: 9.3% on a smoothed northern calendar]',
    'H2': 'Across single birth years 1968-2025 the pooled share runs from below 6.5% in the year with the '
          'earliest new year to above 12.0% in the year with the latest. [seen in exploration: 5.3% to 13.1%]',
    'H3': 'In each of the four northern series (USA 1969-1988, USA 1994-2014, France, England and Wales) '
          'the share of births before the lunar new year is lower than the share of calendar days before '
          'it, because January is a thin birth month there.',
    'H4': 'Between 1.0% and 3.0% of pooled births fall between the lunar new year and Lichun (in either '
          'order), where the popular calendar and the Four Pillars tradition name different animals.',
    'H5': 'For 87% to 91% of pooled births all three lines (1 January, lunar new year, Lichun) give the '
          'same animal.',
    'H6': 'Computed at UTC+7, the Vietnamese new year differs from the Chinese one in at least four years '
          'of 1968-2100, including 1985 (by a full lunar month) and 2007 (by one day).',
    'H7': 'The computed first day of the 1st lunar month equals the Hong Kong Observatory table in every '
          'year 1929-2100, and in at least 26 of the 28 years 1901-1928.',
    'H8': 'In the two USA series together (41 birth years) between 13 and 16 million births fall before the '
          'lunar new year.',
    'H9': 'Of the births before the lunar new year, between 45% and 55% also change element (they fall in '
          'a yang year, whose predecessor belongs to another element).',
}
HYPOTHESES_SHA256 = '0911a31c734b1fb7d08a68e1e50668aaaa8974af7343ac4dcdade2f4510cc974'  # registered before the births were counted; validate compares

ADDED_AFTER_COUNT: dict[str, str] = {
    'A1': 'The date lookup on the page uses the Beijing-local-time calendar for 1900-1928 (it is the calendar that '
          'was printed then, and it equals the Observatory table in 28 years of 28; at UTC+8 the year 1916 starts a '
          'day later). No birth series reaches back that far, so no counted number depends on it.',
    'A2': 'The Korean dates are reported from 1962 only (UTC+9 in continuous use since August 1961); earlier '
          'differences computed at UTC+9 are dropped as unreliable.',
}
KOREA_FROM = 1962


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ----------------------------------------------------------------------------------------------- sky

_swe = None


def swe():
    global _swe
    if _swe is None:
        import swisseph
        _swe = swisseph
    return _swe


def sun_lon(jd: float) -> float:
    s = swe()
    return s.calc_ut(jd, s.SUN, s.FLG_MOSEPH)[0][0]


def moon_lon(jd: float) -> float:
    s = swe()
    return s.calc_ut(jd, s.MOON, s.FLG_MOSEPH)[0][0]


def _wrap(x: float) -> float:
    return (x + 180.0) % 360.0 - 180.0


def _bisect(f, a: float, b: float) -> float:
    fa = f(a)
    for _ in range(48):
        m = (a + b) / 2
        fm = f(m)
        if (fa <= 0) == (fm <= 0):
            a, fa = m, fm
        else:
            b = m
        if b - a < 2e-6:  # 0.17 s
            break
    return (a + b) / 2


def jd_of(year: int, month: int, day: int, hour: float = 0.0) -> float:
    return swe().julday(year, month, day, hour)


def new_moons(jd0: float, jd1: float) -> list[float]:
    f = lambda t: _wrap(moon_lon(t) - sun_lon(t))
    out, t, prev = [], jd0, f(jd0)
    while t < jd1:
        nxt = t + 1.0
        cur = f(nxt)
        if prev < 0 <= cur and cur - prev < 180:
            out.append(_bisect(f, t, nxt))
        t, prev = nxt, cur
    return out


def sun_crossings(jd0: float, jd1: float, degrees: list[float]) -> list[tuple[float, float]]:
    """Moments when the Sun's apparent longitude reaches each value of ``degrees`` -> [(jd, degree)]."""
    out, t = [], jd0
    prev = sun_lon(t)
    while t < jd1:
        nxt = t + 1.0
        cur = sun_lon(nxt)
        for d in degrees:
            a, b = _wrap(prev - d), _wrap(cur - d)
            if a < 0 <= b and b - a < 180:
                out.append((_bisect(lambda x: _wrap(sun_lon(x) - d), t, nxt), d))
        t, prev = nxt, cur
    return sorted(out)


def civil_ordinal(jd: float, tz_hours: float) -> int:
    """Proleptic Gregorian ordinal of the civil day that holds the moment ``jd`` (UT) at UTC+tz."""
    # JD 1721425.5 = 0001-01-01 00:00 UT = ordinal 1
    return int((jd + tz_hours / 24.0) - 1721425.5) + 1


def iso(o: int) -> str:
    return dt.date.fromordinal(o).isoformat()


def jd_to_utc(jd: float) -> dt.datetime:
    return dt.datetime(2000, 1, 1, 12) + dt.timedelta(days=jd - 2451545.0)


class Sky:
    """New moons and solar terms for the whole range, computed once."""

    def __init__(self, y0: int, y1: int):
        a, b = jd_of(y0 - 1, 10, 1), jd_of(y1 + 1, 4, 1)
        self.moons = new_moons(a, b)
        terms = sun_crossings(a, b, [float(k * 30) for k in range(12)] + [315.0])
        self.principal = [(t, d) for t, d in terms if d % 30 == 0]
        self.solstices = [t for t, d in self.principal if d == 270.0]
        self.lichun = [t for t, d in terms if d == 315.0]

    def lunar_new_year(self, year: int, tz: float) -> int:
        """Ordinal of the first day of month 1 of the lunar year that starts in Gregorian ``year``."""
        md = [civil_ordinal(t, tz) for t in self.moons]
        pd_ = [civil_ordinal(t, tz) for t, _ in self.principal]
        ws_prev = next(civil_ordinal(t, tz) for t in self.solstices if jd_to_utc(t).year == year - 1)
        ws_this = next(civil_ordinal(t, tz) for t in self.solstices if jd_to_utc(t).year == year)
        i11 = max(i for i, d in enumerate(md) if d <= ws_prev)
        j11 = max(i for i, d in enumerate(md) if d <= ws_this)
        months = list(range(i11, j11))  # month 11 of the old year ... the month before the next month 11
        leap_at = None
        if len(months) == 13:
            for i in months[1:]:
                if not any(md[i] <= p < md[i + 1] for p in pd_):
                    leap_at = i
                    break
        number, i = 11, i11
        while True:
            i += 1
            if i == leap_at:
                continue
            number = number % 12 + 1
            if number == 1:
                return md[i]

    def lichun_moment(self, year: int) -> float:
        return next(t for t in self.lichun if jd_to_utc(t).year == year)


def year_names(year: int) -> dict:
    stem, branch = (year - 4) % 10, (year - 4) % 12
    return {'animal': ANIMALS[branch], 'element': ELEMENTS[stem // 2], 'yin_yang': 'yang' if stem % 2 == 0 else 'yin'}


def build_calendar() -> list[dict]:
    y0, y1 = YEARS
    sky = Sky(y0 - 1, y1 + 1)
    rows = []
    for y in range(y0, y1 + 1):
        cn = sky.lunar_new_year(y, ZONES['cn'])
        lmt = sky.lunar_new_year(y, BEIJING_LMT_HOURS)
        vn = sky.lunar_new_year(y, ZONES['vn'])
        kr = sky.lunar_new_year(y, ZONES['kr'])
        lj = sky.lichun_moment(y)
        utc = jd_to_utc(lj)
        row = {'year': y, **year_names(y), 'lunar_new_year': iso(cn),
               'lichun_utc': utc.replace(microsecond=0).isoformat(timespec='minutes'),
               'lichun_china_date': iso(civil_ordinal(lj, ZONES['cn'])),
               'lichun_utc_day_fraction_after': round(1 - (utc.hour * 3600 + utc.minute * 60 + utc.second) / 86400, 4),
               'lunar_new_year_beijing_lmt': iso(lmt), 'vietnam': iso(vn), 'korea_utc9': iso(kr),
               'day_of_year': cn - dt.date(y, 1, 1).toordinal()}
        rows.append(row)
    return rows


# -------------------------------------------------------------------------------------------- births

def daily_path() -> Path:
    for p in (HERE / 'chosen-birthdays-daily.json', REPO_ROOT / 'frontend' / 'static' / 'research' / 'chosen-birthdays-daily.json'):
        if p.exists():
            return p
    sys.exit('chosen-birthdays-daily.json not found: download it from the page and put it next to this script')


def sister_path() -> Path | None:
    for p in (HERE / 'fire-horse-births.json', REPO_ROOT / 'frontend' / 'src' / 'lib' / 'research' / 'fire-horse-births.json'):
        if p.exists():
            return p
    return None


def count_births(cal: list[dict]) -> dict:
    by_year = {r['year']: r for r in cal}
    raw = json.loads(daily_path().read_text())
    series_out, per_year = [], {}
    for key, (country, label) in SERIES.items():
        s = raw[key]
        start = dt.date.fromisoformat(s['start'])
        births = s['births']
        years: dict[int, dict] = {}
        for i, n in enumerate(births):
            d = start + dt.timedelta(days=i)
            r = by_year[d.year]
            cny = dt.date.fromisoformat(r['lunar_new_year'])
            lichun_day = dt.date.fromisoformat(r['lichun_utc'][:10])
            y = years.setdefault(d.year, {'births': 0, 'before_lny': 0.0, 'lichun_first': 0.0, 'lny_first': 0.0,
                                          'lichun_day': 0, 'days': 0, 'days_before': 0})
            y['births'] += n
            y['days'] += 1
            after_lny = d >= cny
            if not after_lny:
                y['before_lny'] += n
                y['days_before'] += 1
            # share of this day's births that are already past Lichun
            if d > lichun_day:
                past = 1.0
            elif d < lichun_day:
                past = 0.0
            else:
                past = r['lichun_utc_day_fraction_after']
                y['lichun_day'] += n
            if after_lny:
                y['lny_first'] += n * (1 - past)       # new animal by the new moon, old by Lichun
            else:
                y['lichun_first'] += n * past          # new animal by Lichun, old by the new moon
        rows = []
        for yr in sorted(years):
            y = years[yr]
            y['year'] = yr
            y['lunar_new_year'] = by_year[yr]['lunar_new_year']
            rows.append(y)
            p = per_year.setdefault(yr, {'births': 0, 'before_lny': 0.0, 'series': []})
            p['births'] += y['births']
            p['before_lny'] += y['before_lny']
            p['series'].append(key)
        series_out.append({'key': key, 'country': country, 'label': label, 'years': [rows[0]['year'], rows[-1]['year']],
                           'rows': rows})
    return {'series': series_out, 'per_year': per_year}


def pct(a: float, b: float) -> float:
    return round(100.0 * a / b, 3) if b else 0.0


def summarise(cal: list[dict], counted: dict) -> dict:
    by_year = {r['year']: r for r in cal}
    out_series, pooled = [], {'births': 0, 'before_lny': 0.0, 'lichun_first': 0.0, 'lny_first': 0.0, 'lichun_day': 0,
                              'days': 0, 'days_before': 0, 'before_lny_yang': 0.0}
    for s in counted['series']:
        t = {k: sum(r[k] for r in s['rows']) for k in ('births', 'before_lny', 'lichun_first', 'lny_first', 'lichun_day',
                                                        'days', 'days_before')}
        t['before_lny_yang'] = sum(r['before_lny'] for r in s['rows'] if by_year[r['year']]['yin_yang'] == 'yang')
        for k in pooled:
            pooled[k] += t[k]
        shares = [(pct(r['before_lny'], r['births']), r['year']) for r in s['rows']]
        out_series.append({'key': s['key'], 'country': s['country'], 'label': s['label'], 'years': s['years'],
                           'births': t['births'], 'before_lny': round(t['before_lny']),
                           'before_lny_pct': pct(t['before_lny'], t['births']),
                           'days_before_pct': pct(t['days_before'], t['days']),
                           'between_lines_pct': pct(t['lichun_first'] + t['lny_first'], t['births']),
                           'lowest': {'pct': min(shares)[0], 'year': min(shares)[1]},
                           'highest': {'pct': max(shares)[0], 'year': max(shares)[1]}})
    disputed = pooled['lichun_first'] + pooled['lny_first']
    # all three lines agree: born after both the lunar new year and Lichun
    after_both = pooled['births'] - pooled['before_lny'] - pooled['lny_first']
    years = []
    for yr in sorted(counted['per_year']):
        p = counted['per_year'][yr]
        years.append({'year': yr, 'lunar_new_year': by_year[yr]['lunar_new_year'], 'births': p['births'],
                      'before_lny_pct': pct(p['before_lny'], p['births']), 'series': len(p['series']),
                      **{k: by_year[yr][k] for k in ('animal', 'element', 'yin_yang')}})
    us = [s for s in out_series if s['country'] == 'USA']
    lo, hi = min(years, key=lambda r: r['before_lny_pct']), max(years, key=lambda r: r['before_lny_pct'])
    return {
        'series': out_series,
        'pooled': {'births': pooled['births'], 'before_lny': round(pooled['before_lny']),
                   'before_lny_pct': pct(pooled['before_lny'], pooled['births']),
                   'one_in': round(pooled['births'] / pooled['before_lny'], 2),
                   'days_before_pct': pct(pooled['days_before'], pooled['days']),
                   'lichun_first_pct': pct(pooled['lichun_first'], pooled['births']),
                   'lny_first_pct': pct(pooled['lny_first'], pooled['births']),
                   'between_lines_pct': pct(disputed, pooled['births']),
                   'all_three_agree_pct': pct(after_both, pooled['births']),
                   'any_line_differs_pct': pct(pooled['births'] - after_both, pooled['births']),
                   'lichun_day_pct': pct(pooled['lichun_day'], pooled['births']),
                   'element_changes_too_pct': pct(pooled['before_lny_yang'], pooled['before_lny'])},
        'by_year': years,
        'lowest_year': lo, 'highest_year': hi,
        'usa': {'births': sum(s['births'] for s in us), 'before_lny': sum(s['before_lny'] for s in us),
                'before_lny_pct': pct(sum(s['before_lny'] for s in us), sum(s['births'] for s in us)),
                'birth_years': sum(s['years'][1] - s['years'][0] + 1 for s in us)},
    }


def calendar_stats(cal: list[dict]) -> dict:
    doy = [(r['day_of_year'], r['year']) for r in cal]
    earliest, latest = min(doy)[0], max(doy)[0]
    first = lambda d: dt.date(2001, 1, 1) + dt.timedelta(days=d)
    lich = sorted({r['lichun_china_date'][5:] for r in cal})
    lichun_first = [r['year'] for r in cal if r['lichun_china_date'] < r['lunar_new_year']]
    same_day = [r['year'] for r in cal if r['lichun_china_date'] == r['lunar_new_year']]
    vn = [{'year': r['year'], 'china': r['lunar_new_year'], 'vietnam': r['vietnam'],
           'days': (dt.date.fromisoformat(r['vietnam']) - dt.date.fromisoformat(r['lunar_new_year'])).days}
          for r in cal if r['year'] >= VIETNAM_FROM and r['vietnam'] != r['lunar_new_year']]
    kr = [{'year': r['year'], 'china': r['lunar_new_year'], 'korea': r['korea_utc9'],
           'days': (dt.date.fromisoformat(r['korea_utc9']) - dt.date.fromisoformat(r['lunar_new_year'])).days}
          for r in cal if r['year'] >= KOREA_FROM and r['korea_utc9'] != r['lunar_new_year']]
    lmt = [{'year': r['year'], 'utc8': r['lunar_new_year'], 'beijing_lmt': r['lunar_new_year_beijing_lmt']}
           for r in cal if r['year'] <= 1928 and r['lunar_new_year_beijing_lmt'] != r['lunar_new_year']]
    days = sum(r['day_of_year'] for r in cal)
    total = sum(366 if dt.date(r['year'], 12, 31).timetuple().tm_yday == 366 else 365 for r in cal)
    return {
        'years': list(YEARS),
        'earliest': {'date': first(earliest).strftime('%m-%d'), 'years': [y for d, y in doy if d == earliest]},
        'latest': {'date': first(latest).strftime('%m-%d'), 'years': [y for d, y in doy if d == latest]},
        'mean_days_before': round(days / len(cal), 2),
        'days_before_pct': pct(days, total),
        'lichun_dates': lich,
        'lichun_before_new_year_years': len(lichun_first),
        'lichun_same_day_years': same_day,
        'vietnam': {'from': VIETNAM_FROM, 'differs': vn},
        'korea_utc9': {'from': KOREA_FROM, 'differs': kr, 'note': 'computed at UTC+9; see A2'},
        'beijing_lmt_1900_1928': lmt,
    }


def sister_numbers() -> dict | None:
    """Three numbers of the sister study (fire-horse-japan-births), copied as they are."""
    p = sister_path()
    if not p:
        log('fire-horse-births.json not found next to the script: the "which line do parents keep" block is left out')
        return None
    d = json.loads(p.read_text())
    eff = {(r['series'], r['calendar'], r['animal']): r for r in d['year_effects']}
    sg, tw = eff[('SG Chinese', 'lunar', 'Dragon')], eff[('TW Gregorian', 'gregorian', 'Dragon')]
    cliff = d['japan_cliff_births_per_day']
    return {'source_slug': 'fire-horse-japan-births',
            'singapore_chinese_dragon_lunar': {'mean_pct': sg['mean_pct'], 'n': sg['n'], 'events': sg['events']},
            'taiwan_dragon_gregorian': {'mean_pct': tw['mean_pct'], 'n': tw['n']},
            'japan_jan_1967_on_dec_1966_pct': cliff['jan67_on_dec66_pct'],
            'japan_jan_on_dec_usual_pct': [cliff['jan63_on_dec62_pct'], cliff['jan64_on_dec63_pct'],
                                           cliff['jan65_on_dec64_pct']]}


# --------------------------------------------------------------------------------------------- steps

def fetch():
    HKO.mkdir(parents=True, exist_ok=True)
    for y in range(HKO_YEARS[0], HKO_YEARS[1] + 1):
        dest = HKO / f'T{y}e.txt'
        if dest.exists() and dest.stat().st_size > 5000:
            continue
        req = urllib.request.Request(HKO_URL.format(year=y), headers={'User-Agent': UA})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    body = r.read()
                if len(body) < 5000:
                    raise ValueError(f'short answer: {len(body)} bytes')
                dest.write_bytes(body)
                break
            except Exception as e:  # noqa: BLE001
                log(f'{y}: {e}; retry')
                time.sleep(3 + attempt * 3)
        else:
            sys.exit(f'could not fetch the table of {y}')
        time.sleep(0.4)
    log('fetched', len(list(HKO.glob('T*e.txt'))), 'tables')


def read_hko() -> dict[int, dict]:
    out = {}
    for y in range(HKO_YEARS[0], HKO_YEARS[1] + 1):
        p = HKO / f'T{y}e.txt'
        if not p.exists():
            continue
        text = p.read_text(encoding='big5', errors='replace')
        rec = {'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
        for line in text.splitlines():
            parts = line.split()
            if not parts or '/' not in parts[0]:
                continue
            try:
                yy, mm, dd = (int(x) for x in parts[0].split('/'))
            except ValueError:
                continue
            rest = ' '.join(parts[1:])
            if rest.lower().startswith('1st lunar month') and 'lny' not in rec:  # 'Month' or 'month' by year
                rec['lny'] = dt.date(yy, mm, dd).isoformat()
            if 'Spring Commences' in rest:
                rec['lichun'] = dt.date(yy, mm, dd).isoformat()
        out[y] = rec
    return out


def compute():
    DATA.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    cal = build_calendar()
    log(f'calendar {YEARS[0]}-{YEARS[1]}: {time.time() - t0:.0f} s')
    counted = count_births(cal)
    res = {'calendar': cal, 'calendar_stats': calendar_stats(cal), 'births': summarise(cal, counted),
           'series_years': [{'key': s['key'], **{k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items()}}
                            for s in counted['series'] for r in s['rows']],
           'sister': sister_numbers()}
    (DATA / 'result.json').write_text(json.dumps(res, ensure_ascii=False))
    p = res['births']['pooled']
    log('pooled births', p['births'], 'before the lunar new year', p['before_lny'], f"= {p['before_lny_pct']}%")


def judge(res: dict, hko_check: dict) -> list[dict]:
    b, c = res['births'], res['calendar_stats']
    p = b['pooled']
    years68 = [r for r in b['by_year'] if 1968 <= r['year'] <= 2025]
    lo, hi = min(r['before_lny_pct'] for r in years68), max(r['before_lny_pct'] for r in years68)
    north = [s for s in b['series'] if s['key'] in ('us_1969', 'us_1994', 'fr', 'ew')]
    vn = {r['year']: r['days'] for r in c['vietnam']['differs']}
    out = []

    def add(hid, ok, value):
        out.append({'id': hid, 'text': HYPOTHESES[hid], 'confirmed': bool(ok), 'value': value})

    add('H1', 8.5 <= p['before_lny_pct'] <= 10.0, f"{p['before_lny_pct']}%")
    add('H2', lo < 6.5 and hi > 12.0, f'{lo}% to {hi}%')
    add('H3', all(s['before_lny_pct'] < s['days_before_pct'] for s in north),
        '; '.join(f"{s['label']}: {s['before_lny_pct']}% of births, {s['days_before_pct']}% of days" for s in north))
    add('H4', 1.0 <= p['between_lines_pct'] <= 3.0, f"{p['between_lines_pct']}%")
    add('H5', 87.0 <= p['all_three_agree_pct'] <= 91.0, f"{p['all_three_agree_pct']}%")
    add('H6', len(vn) >= 4 and abs(vn.get(1985, 0)) >= 28 and abs(vn.get(2007, 0)) == 1,
        f"{len(vn)} years: " + ', '.join(f'{y} ({d:+d} d)' for y, d in sorted(vn.items())))
    add('H7', hko_check['lny_mismatch_1929_2100'] == 0 and hko_check['lny_match_1901_1928'] >= 26,
        f"1929-2100: {hko_check['lny_mismatch_1929_2100']} mismatches; 1901-1928: {hko_check['lny_match_1901_1928']} of 28 match")
    add('H8', 13e6 <= b['usa']['before_lny'] <= 16e6, f"{b['usa']['before_lny']:,} of {b['usa']['births']:,}")
    add('H9', 45.0 <= p['element_changes_too_pct'] <= 55.0, f"{p['element_changes_too_pct']}%")
    return out


def validate():
    res = json.loads((DATA / 'result.json').read_text())
    cal = {r['year']: r for r in res['calendar']}
    hko = read_hko()
    checks = []

    def check(name, ok, detail=''):
        checks.append({'name': name, 'ok': bool(ok), 'detail': detail})
        log(('ok   ' if ok else 'FAIL ') + name + (f' - {detail}' if detail else ''))

    check('all Hong Kong Observatory tables present', len(hko) == HKO_YEARS[1] - HKO_YEARS[0] + 1, f'{len(hko)} tables')
    lny_bad = [(y, cal[y]['lunar_new_year'], h.get('lny')) for y, h in hko.items() if h.get('lny') != cal[y]['lunar_new_year']]
    lmt_bad = [(y, cal[y]['lunar_new_year_beijing_lmt'], h.get('lny')) for y, h in hko.items()
               if y <= 1928 and h.get('lny') != cal[y]['lunar_new_year_beijing_lmt']]
    lichun_bad = [(y, cal[y]['lichun_china_date'], h.get('lichun')) for y, h in hko.items()
                  if h.get('lichun') != cal[y]['lichun_china_date']]
    hko_check = {
        'years': list(HKO_YEARS), 'tables': len(hko),
        'lny_mismatch': [{'year': y, 'computed': a, 'table': b} for y, a, b in lny_bad],
        'lny_mismatch_1929_2100': sum(1 for y, _, _ in lny_bad if y >= 1929),
        'lny_match_1901_1928': 28 - sum(1 for y, _, _ in lny_bad if y <= 1928),
        'lny_match_1901_1928_beijing_lmt': 28 - len(lmt_bad),
        'lichun_mismatch': [{'year': y, 'computed': a, 'table': b} for y, a, b in lichun_bad],
        'files_sha256': hashlib.sha256(''.join(hko[y]['sha256'] for y in sorted(hko)).encode()).hexdigest(),
    }
    check('lunar new year equals the Observatory table, 1929-2100', hko_check['lny_mismatch_1929_2100'] == 0,
          str(lny_bad[:5]))
    check('Lichun day equals the Observatory table in all but at most 3 years', len(lichun_bad) <= 3, str(lichun_bad[:6]))

    # known dates, typed in from memory of public calendars: a guard against a systematic slip
    known = {1966: '1966-01-21', 1985: '1985-02-20', 1988: '1988-02-17', 2000: '2000-02-05', 2024: '2024-02-10',
             2026: '2026-02-17', 2027: '2027-02-06', 2033: '2033-01-31'}
    bad = {y: (cal[y]['lunar_new_year'], d) for y, d in known.items() if cal[y]['lunar_new_year'] != d}
    check('eight well-known new year dates', not bad, str(bad))
    check('animals: 1966 Fire Horse, 1988 Earth Dragon, 2027 Fire Goat',
          (cal[1966]['element'], cal[1966]['animal'], cal[1988]['element'], cal[1988]['animal'], cal[2027]['element'],
           cal[2027]['animal']) == ('Fire', 'Horse', 'Earth', 'Dragon', 'Fire', 'Goat'))
    check('new year always between 21 January and 21 February',
          all('01-21' <= r['lunar_new_year'][5:] <= '02-21' for r in res['calendar']))
    check('Lichun always on 3-5 February (China date)', all(r['lichun_china_date'][5:] in ('02-03', '02-04', '02-05')
                                                           for r in res['calendar']))

    b = res['births']
    tot = sum(s['births'] for s in b['series'])
    check('pooled births equal the sum of the series', tot == b['pooled']['births'], f'{tot:,}')
    raw = json.loads(daily_path().read_text())
    check('every birth of the six series is counted', tot == sum(sum(raw[k]['births']) for k in SERIES), f'{tot:,}')
    check('shares add up: before + between(new-year first) + after both = 100%',
          abs(b['pooled']['before_lny_pct'] + b['pooled']['lny_first_pct'] + b['pooled']['all_three_agree_pct'] - 100) < 0.01)
    check('Lichun-day births are a small bucket (< 0.5%)', b['pooled']['lichun_day_pct'] < 0.5, f"{b['pooled']['lichun_day_pct']}%")
    # independent recount of one series-year straight from the daily file
    s = raw['us_1994']
    start = dt.date.fromisoformat(s['start'])
    n85 = sum(n for i, n in enumerate(s['births']) if (start + dt.timedelta(days=i)).year == 2000
              and (start + dt.timedelta(days=i)) < dt.date(2000, 2, 5))
    row = next(r for r in res['series_years'] if r['key'] == 'us_1994' and r['year'] == 2000)
    check('USA 2000: births before 5 February recounted by hand', n85 == row['before_lny'], f'{n85:,}')

    if HYPOTHESES_SHA256:
        h = hashlib.sha256(json.dumps(HYPOTHESES, sort_keys=True).encode()).hexdigest()
        check('hypotheses unchanged since registration', h == HYPOTHESES_SHA256, h)
    hyp = judge(res, hko_check)
    ok = all(c['ok'] for c in checks)
    (DATA / 'validation.json').write_text(json.dumps({'ok': ok, 'checks': checks, 'hko': hko_check, 'hypotheses': hyp},
                                                     ensure_ascii=False, indent=1))
    for h in hyp:
        log(('confirmed ' if h['confirmed'] else 'NOT confirmed ') + h['id'] + ': ' + h['value'])
    log('validate:', 'ok' if ok else 'FAILED')
    if not ok:
        sys.exit(1)


SOURCES = [
    {'id': 'births_daily', 'name': 'Daily births by calendar date: USA (NCHS; CDC and SSA via FiveThirtyEight), France '
                                   '(INSEE), England and Wales (ONS), Mexico (DGIS), Brazil (DATASUS)',
     'url': 'https://startarot.online/research/chosen-and-avoided-birthdays',
     'note': 'the published daily file of the sister study, chosen-birthdays-daily.json'},
    {'id': 'hko', 'name': 'Hong Kong Observatory, Gregorian-Lunar Calendar Conversion Table, 1901-2100',
     'url': 'https://www.hko.gov.hk/en/gts/time/conversion.htm', 'note': 'independent check of every computed date'},
    {'id': 'swisseph', 'name': 'Swiss Ephemeris (Astrodienst), built-in Moshier ephemeris',
     'url': 'https://www.astro.com/swisseph/', 'note': 'new moons and solar terms'},
    {'id': 'fire_horse', 'name': 'StarTarot.online, Fire Horse and the zodiac in birth records',
     'url': 'https://startarot.online/research/fire-horse-japan-births', 'note': 'three numbers copied as they are'},
]


def export():
    v = json.loads((DATA / 'validation.json').read_text())
    if not v['ok']:
        sys.exit('validate has not passed: nothing written')
    res = json.loads((DATA / 'result.json').read_text())
    cal = res['calendar']
    out = {
        'meta': {'slug': SLUG, 'generated_by': 'scripts/research/wrong_chinese_zodiac.py', 'data_accessed': DATA_ACCESSED,
                 'years': list(YEARS), 'animals': ANIMALS, 'elements': ELEMENTS},
        'sources': SOURCES,
        # compact lookup table for the page: [year, MM-DD of the lunar new year, Lichun moment (UTC), MM-DD in Vietnam or '']
        'lookup': [[r['year'], (r['lunar_new_year_beijing_lmt'] if r['year'] <= 1928 else r['lunar_new_year'])[5:], r['lichun_utc'], r['vietnam'][5:] if r['year'] >= VIETNAM_FROM
                    and r['vietnam'] != r['lunar_new_year'] else ''] for r in cal],
        'calendar_stats': res['calendar_stats'],
        'births': res['births'],
        'sister': res['sister'],
        'hypotheses': v['hypotheses'],
        'added_after_count': ADDED_AFTER_COUNT,
        'validation': {'ok': v['ok'], 'checks_passed': sum(c['ok'] for c in v['checks']), 'checks_total': len(v['checks']),
                       'hko': v['hko']},
    }
    if IN_REPO:
        json_path = REPO_ROOT / 'frontend' / 'src' / 'lib' / 'research' / f'{FILE_STEM}.json'
        csv_path = REPO_ROOT / 'frontend' / 'static' / 'research' / f'{FILE_STEM}.csv'
        copy = REPO_ROOT / 'frontend' / 'static' / 'research' / Path(__file__).name
        if copy.resolve() != Path(__file__).resolve():
            shutil.copyfile(__file__, copy)
    else:
        json_path, csv_path = HERE / f'{FILE_STEM}.json', HERE / f'{FILE_STEM}.csv'
    json_path.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n')
    with csv_path.open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['table', 'year', 'series', 'animal', 'element', 'yin_yang', 'lunar_new_year', 'lichun_utc',
                    'lichun_china_date', 'vietnam_new_year', 'births', 'births_before_lunar_new_year',
                    'births_new_animal_by_lichun_only', 'births_new_animal_by_new_moon_only'])
        for r in cal:
            w.writerow(['calendar', r['year'], '', r['animal'], r['element'], r['yin_yang'], r['lunar_new_year'], r['lichun_utc'],
                        r['lichun_china_date'], r['vietnam'] if r['year'] >= VIETNAM_FROM else '', '', '', '', ''])
        names = {r['year']: r for r in cal}
        for r in res['series_years']:
            n = names[r['year']]
            w.writerow(['births', r['year'], SERIES[r['key']][1], n['animal'], n['element'], n['yin_yang'], r['lunar_new_year'],
                        '', '', '', r['births'], round(r['before_lny']), round(r['lichun_first']), round(r['lny_first'])])
    log('wrote', json_path, csv_path)


def main():
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    steps = {'fetch': fetch, 'compute': compute, 'validate': validate, 'export': export}
    if step not in steps:
        sys.exit(__doc__.split('Writes')[0])
    steps[step]()


if __name__ == '__main__':
    main()
