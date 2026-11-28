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
html = src.replace("/*LEAFLET_CSS*/", css).replace("/*STATS*/", json.dumps(stats, ensure_ascii=False))
# artifact.html: page body only (the artifact host adds the document skeleton)
(WEB / "artifact.html").write_text(html)
# index.html: standalone page for GitHub Pages / any static server
(WEB / "index.html").write_text(
    '<!doctype html>\n<html lang="ru">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
    '<style>body{margin:0}</style>\n</head>\n<body>\n' + html + '\n</body>\n</html>\n')
print("web/index.html, web/artifact.html", len(html))
