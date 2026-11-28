# Born in January or February? You may have the wrong Chinese zodiac animal: one person in eleven does

Full write-up: https://startarot.online/research/wrong-chinese-zodiac-animal

Year lists give one Chinese zodiac animal per calendar year ("1988: Dragon"). The animal year starts later, at
the lunar new year, which fell between 21 January and 20 February in every year from 1900 to 2100. Anyone born
before it belongs, by the Chinese calendar, to the animal of the year before. This study computes the calendar
for 1900–2100, checks it against the Hong Kong Observatory, and counts how many people that is in 292 million
births recorded day by day in the USA (1969–1988 and 1994–2014), France (1968–2024), England and Wales
(1995–2024), Mexico (2008–2025) and Brazil (2011–2024).

## Key findings

- 27,326,702 of 292,483,959 births (9.34%) came before the lunar new year of their year: about one person in
  eleven has, by the Chinese calendar, the animal of the year before.
- The share depends on the birth year: 5.5% of the babies of 2004 (new year on 22 January) and 13.3% of the
  babies of 2015 (new year on 19 February).
- In the two American series alone, 14,653,437 of 155,871,735 births (9.40%, 41 birth years).
- Half of them (49.8%) change element as well as animal: the element changes every second year.
- Three starting lines are in real use: 1 January (year lists, and the rule in Japan since 1873), the lunar new
  year (the Chinese calendar) and Lichun, the moment the Sun reaches 315° on 3–5 February (the Four Pillars).
  For 89.8% of births all three agree; for 10.2% at least one names another animal. Between the lunar new year
  and Lichun, in either order, fall 2.0% of births.
- Computed for Hanoi (UTC+7) instead of Beijing, the new year lands on another day in six years since 1968; in
  1985 a whole lunar month earlier (21 January against 20 February).
- Births run a little below the share of calendar days before the new year in the USA, France, England and
  Wales, and Mexico (January and February are thin birth months there); in Brazil the two are level.

Nine expectations were written into the script and committed before the births were counted; two had been seen
in a rough first look and say so. All nine held. What was decided after the count is listed as
`ADDED_AFTER_COUNT` in the script.

## Files

- `wrong-chinese-zodiac.csv`: two tables in one file, told apart by the `table` column.
- `wrong_chinese_zodiac.py`: the script that computes the calendar, checks it and counts the births; its
  docstring gives the method, the registered hypotheses and the limits.

### Columns

| Column | Meaning |
|---|---|
| `table` | `calendar` (one row per year 1900–2100) or `births` (one row per series and birth year) |
| `year` | Gregorian year |
| `series` | For `births` rows: `USA 1969-1988`, `USA 1994-2014`, `France 1968-2024`, `England and Wales 1995-2024`, `Mexico 2008-2025`, `Brazil 2011-2024` |
| `animal`, `element`, `yin_yang` | The animal year that starts in this Gregorian year |
| `lunar_new_year` | First day of the 1st lunar month, date in China (UTC+8; Beijing local time before 1929) |
| `lichun_utc` | Moment of Lichun (solar longitude 315°), UTC, to the minute |
| `lichun_china_date` | The day of Lichun in China |
| `vietnam_new_year` | First day of the year computed at UTC+7, from 1968 |
| `births` | Births in the series in that year |
| `births_before_lunar_new_year` | Births from 1 January to the day before the lunar new year |
| `births_new_animal_by_lichun_only` | Births after Lichun but before the lunar new year (the day of Lichun split by the clock) |
| `births_new_animal_by_new_moon_only` | Births on or after the lunar new year but before Lichun |

## Method, in short

New moons and solar terms come from Swiss Ephemeris (built-in Moshier ephemeris, apparent longitudes). A lunar
month starts on the day of the new moon at the reference meridian; month 11 holds the winter solstice; when
thirteen months lie between two month 11s, the first without a principal solar term is the leap month; month 1
starts the animal year. The computed new year and the day of Lichun were compared with the Hong Kong
Observatory's conversion tables for every year 1901–2100: from 1929 all agree; before 1929 the calendar was
computed on Beijing local time (UTC+7:45:40), and with that clock all 28 earlier years agree as well. Births
are assigned to an animal year by calendar date; the day of Lichun is split by the share of the UTC day after
the moment.

## Reproduce

```bash
# Python 3.10+ with pyswisseph
curl -O https://startarot.online/research/chosen-birthdays-daily.json   # daily births, 620 KB
python3 wrong_chinese_zodiac.py fetch      # the 200 Hong Kong Observatory tables (slow server: up to half an hour)
python3 wrong_chinese_zodiac.py compute
python3 wrong_chinese_zodiac.py validate
python3 wrong_chinese_zodiac.py export     # writes the CSV and a JSON summary next to the script
```

The daily births are the published file of the study of chosen and avoided birthdays (folder
`chosen-and-avoided-birthdays`). Three numbers of the Fire Horse study (folder `fire-horse-japan-births`) are
copied as they are when `fire-horse-births.json` sits next to the script; without it that block is left out and
everything else is the same. Our download of the Observatory tables ran on 28 November 2026.

## Limits

- "Wrong" means wrong against the year list, by the Chinese lunar calendar. By Japan's rule the list is right,
  and by Lichun a slightly different group of people changes animal.
- The lunar new year is a date in China; like every dated list, the study uses the same calendar date
  everywhere.
- The births are from five Western and Latin American populations and say nothing about how births in China,
  Vietnam or Korea are spread over the year.
- Korean dates are computed at UTC+9 and reported from 1962 only; no number about births depends on them or on
  the Vietnamese dates.

## Sources to credit

- Hong Kong Observatory, Gregorian-Lunar Calendar Conversion Table, 1901–2100 (used as an independent check;
  the tables are not redistributed here).
- Swiss Ephemeris, Astrodienst (new moons and solar terms).
- Daily births, as listed in `chosen-and-avoided-birthdays`: USA (NCHS natality via A. Vehtari's "Birthdays"
  case study; CDC/NCHS and SSA via FiveThirtyEight, CC BY 4.0), France (INSEE), England and Wales (ONS, Open
  Government Licence v3.0), Mexico (Secretaría de Salud, DGIS, SINAC; aggregated counts only), Brazil (SINASC,
  Ministério da Saúde / DATASUS, CC BY-ND 3.0; aggregated counts only).

## Cite

Matiushenok, V. (2026). You may have the wrong Chinese zodiac animal: births before the lunar new year,
counted. StarTarot.online. https://startarot.online/research/wrong-chinese-zodiac-animal — data CC BY 4.0.
