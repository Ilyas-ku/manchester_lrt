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
src = (WEB / "index.src.html").read_text()

# English strings: exact replacements of the Russian source text
EN = [
    ("<title>Metrolink и плотность населения</title>", "<title>Metrolink and Population Density</title>"),
    ("<h1>Metrolink и плотность населения Большого Манчестера</h1>",
     "<h1>Metrolink and population density in Greater Manchester</h1>"),
    ("Все 99 остановок и 9 маршрутов лёгкого метро, наложенные на плотность населения по переписи 2021 года на уровне Output Areas: 8&nbsp;966 участков примерно по 300 жителей, 10 боро.",
     "All 99 stops and 9 lines of the light rail network over Census 2021 population density at Output Area level: 8,966 areas of about 300 residents each, across 10 boroughs."),
    ("<h2>Охват</h2>", "<h2>Coverage</h2>"),
    ("<h2>Слои</h2>", "<h2>Layers</h2>"),
    ("> Плотность населения</label>", "> Population density</label>"),
    ("</span> Зона 800 м от остановок</label>", "</span> 800 m from a stop</label>"),
    ("> Остановки</label>", "> Stops</label>"),
    ("> Названия остановок</label>", "> Stop names</label>"),
    ("<h2>Маршруты</h2>", "<h2>Lines</h2>"),
    ("<h2>Жителей на км²</h2>", "<h2>Residents per km²</h2>"),
    ("<h2>Доля жителей в 800 м от остановки, по боро</h2>", "<h2>Residents within 800 m of a stop, by borough</h2>"),
    ("Источники: линии и остановки — OpenStreetMap (© участники OSM, ODbL); население и плотность — ONS Census 2021, таблицы TS001/TS006, уровень Output Area; границы OA 2021 (обобщение 20 м, BGC) — ONS. Охват посчитан по доле площади каждого OA внутри 800-метровых кругов вокруг остановок; проверка по центроидам OA даёт почти то же число.",
     "Sources: lines and stops from OpenStreetMap (© OSM contributors, ODbL); population and density from ONS Census 2021 tables TS001/TS006 at Output Area level; OA 2021 boundaries (generalised 20 m, BGC) from ONS. Coverage apportions each OA's residents by the share of its area inside 800 m circles around stops; counting OAs by centroid gives almost the same figure."),
    ('aria-label="Карта"', 'aria-label="Map"'),
    ('"остановок"]', '"stops"]'),
    ('"маршрутов"]', '"lines"]'),
    ('"жителей в 800 м от остановки", true]', '"of residents live within 800 m of a stop", true]'),
    ('+ " тыс.", "из " + fmt(Math.round(STATS.gm_population_2021 / 1000)) + " тыс."]',
     '+ "k", "of " + (STATS.gm_population_2021 / 1e6).toFixed(2) + " million residents"]'),
    ('"чел/км² внутри зон 800 м"]', '"residents/km² within 800 m of stops"]'),
    ('"чел/км² в среднем по региону"]', '"residents/km² across the region"]'),
    ("${fmt(Math.round(r.population / 1000))} тыс.</td>", "${fmt(Math.round(r.population / 1000))}k</td>"),
    ("чел/км²<br>${fmt(p.population)} жителей`", "residents/km²<br>${fmt(p.population)} residents`"),
    ("% площади в 800 м от остановки`", "% of area within 800 m of a stop`"),
    ("<br>Зона ${f.properties.zone", "<br>Zone ${f.properties.zone"),
    ('toLocaleString("ru-RU")', 'toLocaleString("en-GB")'),
]


def build(text, lang, artifact_name, index_name):
    html = text.replace("/*LEAFLET_CSS*/", css).replace("/*STATS*/", json.dumps(stats, ensure_ascii=False))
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
