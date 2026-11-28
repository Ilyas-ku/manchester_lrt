"""Build Metrolink + population density layers, stats and static maps.

Inputs (data/raw):
  routes.json   OSM route relations of Manchester Metrolink (Overpass, out geom)
  stops.json    OSM railway=tram_stop nodes in Greater Manchester
  gm_oa_2021_bgc.geojson     ONS Output Area 2021 boundaries (generalised 20 m, clipped), GM only
  gm_census2021_oa.csv       Census 2021 TS001 population + TS006 density, GM Output Areas
  gm_census2021_lsoa.csv     same at LSOA level (only used to compare the catchment estimate)

Outputs:
  data/processed/*.geojson, data/processed/stats.json, output/*.png
"""
import json
from collections import defaultdict
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap
from shapely.geometry import LineString, MultiLineString, Point
from shapely.ops import linemerge

ROOT = Path(__file__).resolve().parent.parent
RAW, PROC, OUT = ROOT / "data/raw", ROOT / "data/processed", ROOT / "output"
PROC.mkdir(parents=True, exist_ok=True)
OUT.mkdir(exist_ok=True)
BNG = 27700
CATCH_M = 800  # walking catchment radius around stops

# One OSM relation per service, label and colour as tagged in OSM
LINES = {
    65667: "Altrincham – Bury",
    180999: "Altrincham – Piccadilly",
    9446632: "Bury – Piccadilly",
    1380620: "Victoria – Manchester Airport",
    9332228: "East Didsbury – Rochdale",
    5861742: "East Didsbury – Shaw and Crompton",
    64307: "Eccles – Ashton-under-Lyne",
    5861755: "MediaCityUK – Ashton-under-Lyne",
    10872307: "Cornbrook – The Trafford Centre",
}

# ---------- Metrolink lines ----------
rels = {e["id"]: e for e in json.load(open(RAW / "routes.json"))["elements"]}
rows = []
for rid, label in LINES.items():
    r = rels[rid]
    segs = [
        LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
        for m in r["members"]
        if m["type"] == "way" and m["role"] == "" and len(m.get("geometry", [])) > 1
    ]
    geom = linemerge(MultiLineString(segs))
    rows.append({"line": label, "colour": r["tags"]["colour"].upper(), "osm_id": rid, "geometry": geom})
lines = gpd.GeoDataFrame(rows, crs=4326)

# ---------- Stops (one point per stop name) ----------
pts = defaultdict(list)
for e in json.load(open(RAW / "stops.json"))["elements"]:
    t = e["tags"]
    if t.get("network") == "Manchester Metrolink" and t.get("name"):
        pts[t["name"]].append((e["lon"], e["lat"], t.get("zone")))
stops = gpd.GeoDataFrame(
    [{"name": n, "zone": next((z for *_, z in v if z), None),
      "geometry": Point(np.mean([x for x, *_ in v]), np.mean([y for _, y, _ in v]))}
     for n, v in sorted(pts.items())],
    crs=4326,
)
# lines serving each stop
lines_bng = lines.to_crs(BNG)
stops_bng = stops.to_crs(BNG)
stops["lines"] = [
    "; ".join(lines.line[lines_bng.distance(p) < 60]) for p in stops_bng.geometry
]

# ---------- Population density (Census 2021 Output Areas, ~300 residents each) ----------
areas = gpd.read_file(RAW / "gm_oa_2021_bgc.geojson")
census = pd.read_csv(RAW / "gm_census2021_oa.csv")
areas = areas.merge(census, on="OA21CD", validate="1:1")
areas["borough"] = areas.LSOA21NM.str.rsplit(" ", n=1).str[0]
areas_bng = areas.to_crs(BNG)

# ---------- Catchment stats (area-weighted within each OA) ----------
catch = stops_bng.buffer(CATCH_M).union_all()
inter_area = areas_bng.geometry.intersection(catch).area
inter = inter_area / areas_bng.geometry.area
areas["share_in_catchment"] = inter.round(3)
areas_bng["pop_in"] = areas_bng.population * inter
gm_pop = int(areas.population.sum())
in_pop = int(areas_bng.pop_in.sum())
by_b = areas_bng.groupby("borough").agg(population=("population", "sum"), pop_in=("pop_in", "sum"))
by_b["share"] = (by_b.pop_in / by_b.population).round(3)
# OAs whose centroid lies inside the catchment (no area weighting) - a cross-check
cen_in = int(areas_bng.population[areas_bng.geometry.centroid.within(catch)].sum())
stats = {
    "stops": len(stops),
    "lines": len(lines),
    "areal_unit": "Census 2021 Output Area",
    "areal_units": len(areas),
    "gm_population_2021": gm_pop,
    "catchment_radius_m": CATCH_M,
    "population_within_catchment": in_pop,
    "share_within_catchment": round(in_pop / gm_pop, 3),
    "population_oa_centroid_in_catchment": cen_in,
    "density_inside_catchment": round(in_pop / (inter_area.sum() / 1e6)),
    "density_gm_overall": round(gm_pop / (areas_bng.geometry.area.sum() / 1e6)),
    "by_borough": {
        b: {"population": int(r.population), "within_catchment": int(r.pop_in), "share": float(r.share)}
        for b, r in by_b.sort_values("share", ascending=False).iterrows()
    },
}
json.dump(stats, open(PROC / "stats.json", "w"), indent=2, ensure_ascii=False)

# ---------- Export GeoJSON ----------
def dump(gdf, name, prec):
    """Compact GeoJSON (no whitespace, rounded coordinates) to keep the web layers small."""
    from shapely import set_precision
    g = gdf.copy()
    g["geometry"] = set_precision(g.geometry.values, 10 ** -prec)
    (PROC / name).write_text(g.to_json(drop_id=True, separators=(",", ":"), ensure_ascii=False))

dump(lines, "metrolink_lines.geojson", 5)
dump(stops, "metrolink_stops.geojson", 5)
web_areas = areas[["OA21CD", "LSOA21NM", "population", "density_per_km2", "share_in_catchment"]].copy()
web_areas["geometry"] = areas_bng.geometry.simplify(4).to_crs(4326).values  # 4 m: invisible at map scales
dump(gpd.GeoDataFrame(web_areas, crs=4326), "gm_oa_density.geojson", 5)
dump(gpd.GeoDataFrame(geometry=[catch], crs=BNG).to_crs(4326), "catchment_800m.geojson", 5)

# ---------- Static maps ----------
BINS = [0, 1000, 2500, 4000, 5500, 7500, 10000, 15000, 25000, 1e9]
COLS = ["#f7f4f9", "#e7e1ef", "#d4b9da", "#c994c7", "#df65b0", "#e7298a", "#ce1256", "#980043", "#67001f"]
cmap, norm = ListedColormap(COLS), BoundaryNorm(BINS, len(COLS))
boroughs = areas_bng.dissolve("borough")


def base(ax, title):
    ax.set_axis_off()
    ax.set_title(title, fontsize=15, loc="left", fontweight="bold")
    ax.set_aspect("equal")


def offset_geom(g, d):
    parts = g.geoms if g.geom_type == "MultiLineString" else [g]
    out = [p.offset_curve(d, join_style="round") if d else p for p in parts]
    return MultiLineString([q for o in out for q in (o.geoms if o.geom_type == "MultiLineString" else [o])
                            if not q.is_empty])


def draw_net(ax, step=90, lw=2.2, ms=14):
    # each service drawn parallel-offset by `step` metres so shared track shows every colour
    k = len(lines_bng)
    for i, (_, r) in enumerate(lines_bng.iterrows()):
        g = offset_geom(r.geometry, (i - (k - 1) / 2) * step)
        gpd.GeoSeries([g]).plot(ax=ax, color=r.colour, linewidth=lw, zorder=4, capstyle="round")
    stops_bng.plot(ax=ax, color="white", edgecolor="#222", markersize=ms, linewidth=0.8, zorder=5)


def legend_lines(ax):
    from matplotlib.lines import Line2D
    h = [Line2D([0], [0], color=c, lw=3, label=l) for l, c in zip(lines.line, lines.colour)]
    ax.legend(handles=h, loc="lower left", fontsize=8, frameon=True, title="Metrolink", title_fontsize=9)


TEXT = {
    "ru": {
        "dens_label": "жителей на км² (перепись 2021, Output Areas)",
        "centre": "Центр (Manchester / Salford)",
        "t1": "Manchester Metrolink — {stops} остановок, {lines} маршрутов",
        "t2": "Большой Манчестер — плотность населения (Census 2021, Output Areas)",
        "t3": "Плотность населения + Metrolink (пунктир — {r} м от остановок: {share}% жителей)",
    },
    "en": {
        "dens_label": "residents per km² (Census 2021, Output Areas)",
        "centre": "City centre (Manchester / Salford)",
        "t1": "Manchester Metrolink — {stops} stops, {lines} lines",
        "t2": "Greater Manchester — population density (Census 2021, Output Areas)",
        "t3": "Population density + Metrolink (dashed: {r} m from a stop, {share}% of residents)",
    },
}


def density_legend(fig, ax, label):
    import matplotlib as mpl
    cb = fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, shrink=0.45, pad=0.01,
                      ticks=BINS[1:-1], spacing="uniform", label=label)
    cb.ax.tick_params(labelsize=8)


def render(T, out):
    out.mkdir(parents=True, exist_ok=True)
    # 1. network only
    fig, ax = plt.subplots(figsize=(12, 12))
    boroughs.plot(ax=ax, color="#f2f2f0", edgecolor="#999", linewidth=0.8)
    for b, r in boroughs.iterrows():
        c = r.geometry.representative_point()
        ax.annotate(b, (c.x, c.y), ha="center", fontsize=9, color="#777", zorder=2)
    draw_net(ax)
    # city-centre window shown as an inset
    cx0, cx1, cy0, cy1 = 379500, 389000, 393500, 400500
    def in_box(g): return cx0 <= g.x <= cx1 and cy0 <= g.y <= cy1
    for _, s in stops_bng.iterrows():
        if not in_box(s.geometry):
            ax.annotate(s["name"], (s.geometry.x, s.geometry.y), xytext=(4, 2), textcoords="offset points",
                        fontsize=5.5, color="#222", zorder=6)
    ax.add_patch(plt.Rectangle((cx0, cy0), cx1 - cx0, cy1 - cy0, fill=False, ec="#333", lw=0.8, ls="--", zorder=7))
    ins = ax.inset_axes([0.66, 0.0, 0.40, 0.33])
    boroughs.plot(ax=ins, color="#f2f2f0", edgecolor="#999", linewidth=0.8)
    draw_net(ins, step=28, lw=2.0, ms=26)
    for _, s in stops_bng[stops_bng.geometry.apply(in_box)].iterrows():
        ins.annotate(s["name"], (s.geometry.x, s.geometry.y), xytext=(4, 3), textcoords="offset points",
                     fontsize=5.5, color="#111", zorder=6)
    ins.set_xlim(cx0, cx1); ins.set_ylim(cy0, cy1)
    ins.set_xticks([]); ins.set_yticks([]); ins.set_xlabel(""); ins.set_ylabel("")
    ins.set_title(T["centre"], fontsize=8)
    legend_lines(ax)
    base(ax, T["t1"].format(stops=len(stops), lines=len(lines)))
    fig.savefig(out / "1_metrolink_network.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    # 2. density only
    fig, ax = plt.subplots(figsize=(12, 12))
    areas_bng.plot(ax=ax, column="density_per_km2", cmap=cmap, norm=norm, linewidth=0.05, edgecolor="#ffffff")
    boroughs.boundary.plot(ax=ax, color="#333", linewidth=0.7)
    density_legend(fig, ax, T["dens_label"])
    base(ax, T["t2"])
    fig.savefig(out / "2_population_density.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    # 3. combined
    fig, ax = plt.subplots(figsize=(12, 12))
    areas_bng.plot(ax=ax, column="density_per_km2", cmap=cmap, norm=norm, linewidth=0.05, edgecolor="#ffffff")
    boroughs.boundary.plot(ax=ax, color="#333", linewidth=0.7)
    gpd.GeoSeries([catch], crs=BNG).boundary.plot(ax=ax, color="#0a2a5e", linewidth=0.9, linestyle="--", zorder=3)
    draw_net(ax)
    legend_lines(ax)
    density_legend(fig, ax, T["dens_label"])
    base(ax, T["t3"].format(r=CATCH_M, share=round(stats["share_within_catchment"] * 100)))
    fig.savefig(out / "3_density_with_metrolink.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


render(TEXT["ru"], OUT)
render(TEXT["en"], OUT / "en")

print(json.dumps({k: v for k, v in stats.items() if k != "by_borough"}, indent=1))
print(by_b)
