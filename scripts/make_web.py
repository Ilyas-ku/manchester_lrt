"""Assemble web/index.html: inline Leaflet CSS and stats into index.src.html, copy layers to web/data."""
import json, shutil, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
(WEB / "data").mkdir(exist_ok=True)
for f in (ROOT / "data/processed").glob("*.geojson"):
    shutil.copy(f, WEB / "data" / f.name)
css = urllib.request.urlopen("https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css").read().decode()
stats = json.loads((ROOT / "data/processed/stats.json").read_text())
cap = json.loads((ROOT / "data/processed/capacity_stats.json").read_text())
src = (WEB / "index.src.html").read_text()

# English strings: exact replacements of the Russian source text
EN = [
    ("<title>Metrolink и плотность населения</title>", "<title>Metrolink and Population Density</title>"),
    ("<h1>Metrolink, население, рабочие места и торговля Большого Манчестера</h1>",
     "<h1>Metrolink, population, jobs and retail in Greater Manchester</h1>"),
    ("Все 99 остановок и 9 маршрутов лёгкого метро поверх плотности населения (перепись 2021, 8&nbsp;966 участков Output Area по ~300 жителей) или плотности рабочих мест (BRES 2024, 1&nbsp;702 района LSOA), с торговыми центрами, универмагами, супермаркетами и торговыми зонами.",
     "All 99 stops and 9 lines of the light rail network over population density (Census 2021, 8,966 Output Areas of about 300 residents) or job density (BRES 2024, 1,702 LSOAs), with shopping centres, department stores, supermarkets and retail areas."),
    ("<h2>Охват</h2>", "<h2>Coverage</h2>"),
    ("<h2>Слои</h2>", "<h2>Layers</h2>"),
    ("> Плотность населения</label>", "> Population density</label>"),
    ("</span> Зона 800 м от остановок</label>", "</span> 800 m from a stop</label>"),
    ("> Остановки</label>", "> Stops</label>"),
    ("> Названия остановок</label>", "> Stop names</label>"),
    ('<h2 id="ramp-title">Жителей на км²</h2>', '<h2 id="ramp-title">Residents per km²</h2>'),
    ("<h2>Доля в 800 м от остановки, по боро</h2>", "<h2>Share within 800 m of a stop, by borough</h2>"),
    ('<p class="sub2">Фон</p>', '<p class="sub2">Background</p>'),
    ("> Плотность рабочих мест</label>", "> Job density</label>"),
    ("> Без фона</label>", "> None</label>"),
    ("</span> Торговые зоны и ритейл-парки ≥ 2 га</label>", "</span> Retail areas and retail parks ≥ 2 ha</label>"),
    ("</span> Торговые центры и универмаги</label>", "</span> Shopping centres and department stores</label>"),
    ("</span> Супермаркеты</label>", "</span> Supermarkets</label>"),
    ('KIND_NAME = { mall: "Торговый центр", department_store: "Универмаг", supermarket: "Супермаркет" }',
     'KIND_NAME = { mall: "Shopping centre", department_store: "Department store", supermarket: "Supermarket" }'),
    ('"рабочих мест в 800 м от остановки (" + fmt(Math.round(J.within_catchment / 1000)) + " тыс. из " + fmt(Math.round(J.total / 1000)) + " тыс.)"',
     '"of jobs within 800 m of a stop (" + fmt(Math.round(J.within_catchment / 1000)) + "k of " + fmt(Math.round(J.total / 1000)) + "k)"'),
    ('"торговых центров и универмагов в 800 м от остановки"]', '"of shopping centres and department stores within 800 m of a stop"]'),
    ('"супермаркетов в 800 м от остановки"]', '"of supermarkets within 800 m of a stop"]'),
    ('"торговых зон ≥ 2 га касаются зоны 800 м"]', '"of retail areas ≥ 2 ha touch the 800 m zone"]'),
    ("<tr><th>Боро</th><th>жители</th><th>рабочие места</th></tr>", "<tr><th>Borough</th><th>residents</th><th>jobs</th></tr>"),
    ('"Рабочих мест на км²" : "Жителей на км²"', '"Jobs per km²" : "Residents per km²"'),
    ("рабочих мест<br>${fmt(p.jobs_per_km2)} на км²`", "jobs<br>${fmt(p.jobs_per_km2)} per km²`"),
    ('|| "Торговая зона"}</b><br>${f.properties.area_ha} га`', '|| "Retail area"}</b><br>${f.properties.area_ha} ha`'),
    ('"<br>в 800 м от остановки" : ""', '"<br>within 800 m of a stop" : ""'),
    ("<h2>Провозная способность</h2>", "<h2>Scheduled capacity</h2>"),
    ("</span> Провозная способность (ширина = пасс./ч в час пик)</label>", "</span> Capacity (width = passengers/h at peak)</label>"),
    ("""  `По расписанию на ${CAP.weekday === "tuesday" ? "вторник" : CAP.weekday} ${CAP.date.slice(6)}.${CAP.date.slice(4, 6)}.${CAP.date.slice(0, 4)}: ${fmt(CAP.trips)} рейсов. ` +""",
     """  `Timetable for ${CAP.weekday[0].toUpperCase() + CAP.weekday.slice(1)} ${CAP.date.slice(6)}/${CAP.date.slice(4, 6)}/${CAP.date.slice(0, 4)}: ${fmt(CAP.trips)} trips. ` +"""),
    ("""  `Провозная способность в час пик ${CAP.am_peak_hour}, в одну сторону: на внешних участках ${paxRange(4)} пасс./ч, ` +
  `на участке ${CAP.busiest[0].a} – ${CAP.busiest[0].b} ${paxRange(CAP.busiest[0].tph)} пасс./ч. ` +
  `Меньшее число — все рейсы одиночными составами (${CAP.tram_capacity} мест), большее — все сдвоенными.`;""",
     """  `Peak ${CAP.am_peak_hour} capacity per direction: ${paxRange(4)} passengers/h on outer sections, ` +
  `${paxRange(CAP.busiest[0].tph)} passengers/h on ${CAP.busiest[0].a} – ${CAP.busiest[0].b}. ` +
  `The lower figure assumes every trip is a single tram (${CAP.tram_capacity} places), the higher one a double unit.`;"""),
    ("<span>${paxRange(t)} пасс./ч</span>", "<span>${paxRange(t)} passengers/h</span>"),
    ("<tr><th>Перегон</th><th>пасс./ч</th><th>трам./ч</th></tr>", "<tr><th>Section</th><th>pass./h</th><th>trams/h</th></tr>"),
    ("<br>Час пик ${CAP.am_peak_hour}, пасс./ч:`", "<br>Peak ${CAP.am_peak_hour}, passengers/h:`"),
    ("(${p.tph_peak_ab} трам.)<br>← ${paxRange(p.tph_peak_ba)} (${p.tph_peak_ba} трам.)`", "(${p.tph_peak_ab} trams)<br>← ${paxRange(p.tph_peak_ba)} (${p.tph_peak_ba} trams)`"),
    ("`<br>За день, пасс.: → ${paxRange(p.trams_day_ab)} / ← ${paxRange(p.trams_day_ba)}<br>${p.lines}`", "`<br>Per day, passengers: → ${paxRange(p.trams_day_ab)} / ← ${paxRange(p.trams_day_ba)}<br>${p.lines}`"),
    ('class="master" checked> Торговля</label>', 'class="master" checked> Retail</label>'),
    ('class="master"> Рабочие места</label>', 'class="master"> Jobs</label>'),
    ("</span> Кружки по районам (от 500 мест)</label>", "</span> Circles per LSOA (500+ jobs)</label>"),
    ("""Провозная способность — расписание TfGM GTFS (выгрузка 27.11.2026), обычный вторник; вместимость трамвая M5000 — 206 пассажиров (сидячие + стоячие при 4 чел/м²); расписание не указывает, идёт ли рейс одиночным или сдвоенным составом, поэтому даётся диапазон. Фактический пассажиропоток по перегонам TfGM не публикует.""",
     """Capacity: TfGM GTFS timetable (feed of 27 Nov 2026), a normal Tuesday; M5000 tram capacity 206 passengers (seated plus standing at 4 per m²). The timetable does not say whether a trip runs as a single or double unit, so a range is shown. TfGM does not publish actual passenger flows by section."""),
    ("Источники: линии и остановки — OpenStreetMap (© участники OSM, ODbL); население и плотность — ONS Census 2021, таблицы TS001/TS006, уровень Output Area; границы OA 2021 (обобщение 20 м, BGC) — ONS. Охват посчитан по доле площади каждого OA внутри 800-метровых кругов вокруг остановок; проверка по центроидам OA даёт почти то же число. Рабочие места — ONS BRES 2024 (наёмные работники и работающие владельцы) по LSOA; внутри района считаются равномерно распределёнными, поэтому охват рабочих мест — оценка. Торговые объекты — OpenStreetMap (shop=mall, department_store, supermarket; landuse=retail ≥ 2 га); полнота разметки OSM неравномерна.",
     "Sources: lines and stops from OpenStreetMap (© OSM contributors, ODbL); population and density from ONS Census 2021 tables TS001/TS006 at Output Area level; OA 2021 boundaries (generalised 20 m, BGC) from ONS. Coverage apportions each OA's residents by the share of its area inside 800 m circles around stops; counting OAs by centroid gives almost the same figure. Jobs: ONS BRES 2024 (employees plus working owners) by LSOA, assumed evenly spread within each LSOA, so job coverage is an estimate. Retail: OpenStreetMap (shop=mall, department_store, supermarket; landuse=retail ≥ 2 ha); OSM tagging completeness varies."),
    ('aria-label="Карта"', 'aria-label="Map"'),
    ('"остановок"]', '"stops"]'),
    ('"маршрутов"]', '"lines"]'),
    ('"жителей в 800 м от остановки", true]', '"of residents live within 800 m of a stop", true]'),
    ('+ " тыс.", "из " + fmt(Math.round(STATS.gm_population_2021 / 1000)) + " тыс."]',
     '+ "k", "of " + (STATS.gm_population_2021 / 1e6).toFixed(2) + " million residents"]'),
    ('"чел/км² внутри зон 800 м"]', '"residents/km² within 800 m of stops"]'),
    ('"чел/км² в среднем по региону"]', '"residents/km² across the region"]'),
    ("чел/км²<br>${fmt(p.population)} жителей`", "residents/km²<br>${fmt(p.population)} residents`"),
    ("% площади в 800 м от остановки`", "% of area within 800 m of a stop`"),
    ("<br>Зона ${f.properties.zone", "<br>Zone ${f.properties.zone"),
    ('toLocaleString("ru-RU")', 'toLocaleString("en-GB")'),
]


def build(text, lang, artifact_name, index_name):
    html = (text.replace("/*LEAFLET_CSS*/", css).replace("/*STATS*/", json.dumps(stats, ensure_ascii=False))
            .replace("/*CAP*/", json.dumps(cap, ensure_ascii=False)))
    # artifact page: body only (the artifact host adds the document skeleton)
    (WEB / artifact_name).write_text(html)
    # standalone page for GitHub Pages / any static server
    (WEB / index_name).write_text(
        f'<!doctype html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        '<style>body{margin:0}</style>\n</head>\n<body>\n' + html + '\n</body>\n</html>\n')


build(src, "ru", "artifact.html", "index.html")
en = src
for ru, eng in EN:
    assert ru in en, ru
    en = en.replace(ru, eng)
build(en, "en", "artifact.en.html", "index.en.html")
import re
left = re.findall(r"[А-Яа-яЁё][^<>\"`]*", en)
assert not left, left
print("built ru + en")
