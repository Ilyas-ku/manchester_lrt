"""Scheduled tram frequency and capacity per Metrolink segment, from the TfGM GTFS timetable.

Input:  data/raw/gtfs_metrolink/*.txt  (Metrolink subset of TfGM GTFS, feed of 2026-11-27)
Output: data/processed/capacity_segments.geojson, data/processed/capacity_stats.json

Capacity per tram (Bombardier M5000): 206 passengers (seats + standing at 4 persons/m2).
GTFS does not say whether a trip runs as a single or double unit, so capacity is given as
a range: all single (lower bound) .. all double (upper bound).
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Point
from shapely.ops import substring

ROOT = Path(__file__).resolve().parent.parent
G = ROOT / "data/raw/gtfs_metrolink"
PROC = ROOT / "data/processed"
BNG = 27700
DATE = sys.argv[1] if len(sys.argv) > 1 else "20261208"  # a normal Tuesday
TRAM_CAP = 206
PEAK = (8, 9)  # AM peak hour, departures from the segment's first stop in [08:00, 09:00)

routes = pd.read_csv(G / "routes.txt", dtype=str)
trips = pd.read_csv(G / "trips.txt", dtype=str)
st = pd.read_csv(G / "stop_times.txt", dtype=str)
stops = pd.read_csv(G / "stops.txt", dtype=str)
cal = pd.read_csv(G / "calendar.txt", dtype=str)
cd = pd.read_csv(G / "calendar_dates.txt", dtype=str)
shapes = pd.read_csv(G / "shapes.txt", dtype={"shape_id": str})

# ---- services running on DATE ----
dow = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"][
    pd.Timestamp(DATE).dayofweek]
on = set(cal[(cal[dow] == "1") & (cal.start_date <= DATE) & (cal.end_date >= DATE)].service_id)
on |= set(cd[(cd.date == DATE) & (cd.exception_type == "1")].service_id)
on -= set(cd[(cd.date == DATE) & (cd.exception_type == "2")].service_id)
day_trips = trips[trips.service_id.isin(on)].merge(routes[["route_id", "route_short_name"]], on="route_id")
print(DATE, dow, "trips:", len(day_trips))

# ---- consecutive stop pairs ----
stops["name"] = stops.stop_name.str.replace(r"\s*\(Manchester Metrolink\)", "", regex=True)
st = st[st.trip_id.isin(day_trips.trip_id)].copy()
st["seq"] = st.stop_sequence.astype(int)
st = st.sort_values(["trip_id", "seq"]).merge(stops[["stop_id", "name", "stop_lat", "stop_lon"]], on="stop_id")
st["dep_h"] = st.departure_time.str.split(":").str[0].astype(int)
nxt = st.groupby("trip_id").shift(-1)
seg = pd.DataFrame({
    "trip_id": st.trip_id, "a": st.name, "b": nxt["name"], "dep_h": st.dep_h,
    "a_lat": st.stop_lat.astype(float), "a_lon": st.stop_lon.astype(float),
    "b_lat": nxt["stop_lat"].astype(float), "b_lon": nxt["stop_lon"].astype(float),
}).dropna(subset=["b"])
seg = seg.merge(day_trips[["trip_id", "route_short_name", "shape_id"]], on="trip_id")

# ---- counts per directed segment ----
hourly = seg.groupby(["a", "b", "dep_h"]).size().rename("n").reset_index()
agg = seg.groupby(["a", "b"]).agg(
    trams_day=("trip_id", "size"),
    lines=("route_short_name", lambda s: "; ".join(sorted(set(s)))),
    shape_id=("shape_id", "first"),
    a_lat=("a_lat", "mean"), a_lon=("a_lon", "mean"), b_lat=("b_lat", "mean"), b_lon=("b_lon", "mean"),
).reset_index()
peak = hourly[(hourly.dep_h >= PEAK[0]) & (hourly.dep_h < PEAK[1])].groupby(["a", "b"]).n.sum().rename("trams_am_peak")
maxh = hourly.groupby(["a", "b"]).n.max().rename("trams_max_hour")
agg = agg.join(peak, on=["a", "b"]).join(maxh, on=["a", "b"]).fillna({"trams_am_peak": 0})
agg["trams_am_peak"] = agg.trams_am_peak.astype(int)

# ---- undirected segment: keep both directions' numbers ----
agg["key"] = agg.apply(lambda r: tuple(sorted((r.a, r.b))), axis=1)
rows = []
for key, g in agg.groupby("key"):
    r0 = g.iloc[0]
    d = {(r.a, r.b): r for _, r in g.iterrows()}
    f = d.get((key[0], key[1])); b = d.get((key[1], key[0]))
    pk = max(int(f.trams_am_peak) if f is not None else 0, int(b.trams_am_peak) if b is not None else 0)
    rows.append({
        "a": key[0], "b": key[1],
        "lines": "; ".join(sorted(set("; ".join(g.lines).split("; ")))),
        "tph_peak_ab": int(f.trams_am_peak) if f is not None else 0,
        "tph_peak_ba": int(b.trams_am_peak) if b is not None else 0,
        "tph_peak": pk,
        "trams_day_ab": int(f.trams_day) if f is not None else 0,
        "trams_day_ba": int(b.trams_day) if b is not None else 0,
        "cap_peak_single": pk * TRAM_CAP,
        "cap_peak_double": pk * TRAM_CAP * 2,
        "cap_day_single": int(max(g.trams_day)) * TRAM_CAP,
        "shape_id": r0.shape_id, "a_xy": (r0.a_lon, r0.a_lat) if r0.a == key[0] else (r0.b_lon, r0.b_lat),
        "b_xy": (r0.b_lon, r0.b_lat) if r0.a == key[0] else (r0.a_lon, r0.a_lat),
    })
segs = pd.DataFrame(rows)

# ---- geometry: cut the trip's GTFS shape between the two stops ----
shp = {sid: LineString(g.sort_values("shape_pt_sequence")[["shape_pt_lon", "shape_pt_lat"]].values)
       for sid, g in shapes.assign(shape_pt_sequence=shapes.shape_pt_sequence.astype(int)).groupby("shape_id")}
shp_bng = gpd.GeoSeries(list(shp.values()), index=list(shp.keys()), crs=4326).to_crs(BNG)
pa = gpd.GeoSeries([Point(xy) for xy in segs.a_xy], crs=4326).to_crs(BNG)
pb = gpd.GeoSeries([Point(xy) for xy in segs.b_xy], crs=4326).to_crs(BNG)
geoms = []
for i, r in segs.iterrows():
    line = shp_bng[r.shape_id]
    da, db = line.project(pa[i]), line.project(pb[i])
    g = substring(line, min(da, db), max(da, db))
    ok = g.length > 0 and g.length < 3 * pa[i].distance(pb[i]) + 200
    geoms.append(g if ok else LineString([pa[i], pb[i]]))
out = gpd.GeoDataFrame(segs.drop(columns=["shape_id", "a_xy", "b_xy"]), geometry=geoms, crs=BNG)
out["length_m"] = out.length.round()
out = out.to_crs(4326)
from shapely import set_precision
out["geometry"] = set_precision(out.geometry.values, 1e-5)
(PROC / "capacity_segments.geojson").write_text(out.to_json(drop_id=True, separators=(",", ":"), ensure_ascii=False))

top = out.sort_values("tph_peak", ascending=False).head(8)
stats = {
    "source": "TfGM GTFS (feed 2026-11-27), Metrolink trips",
    "date": DATE, "weekday": dow, "trips": int(len(day_trips)),
    "am_peak_hour": f"{PEAK[0]:02d}:00-{PEAK[1]:02d}:00",
    "tram_capacity": TRAM_CAP,
    "segments": int(len(out)),
    "tph_peak_max": int(out.tph_peak.max()),
    "tph_peak_median": float(out.tph_peak.median()),
    "busiest": [{"a": r.a, "b": r.b, "tph": int(r.tph_peak), "lines": r.lines} for _, r in top.iterrows()],
    "by_line_trips": day_trips.route_short_name.value_counts().to_dict(),
}
(PROC / "capacity_stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False))
print(json.dumps(stats, indent=1, ensure_ascii=False))
print(out.tph_peak.value_counts().sort_index().to_dict())

# ---- static maps (RU / EN) ----
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

OUT = ROOT / "output"
areas = gpd.read_file(ROOT / "data/raw/gm_oa_2021_bgc.geojson").to_crs(BNG)
areas["borough"] = areas.LSOA21NM.str.rsplit(" ", n=1).str[0]
boroughs = areas.dissolve("borough")
segb = out.to_crs(BNG).sort_values("tph_peak")
CLS = [(0, 4, "#9ecae1"), (5, 8, "#4292c6"), (9, 16, "#08519c"), (17, 99, "#08306b")]
TXT = {
    "ru": dict(t="Metrolink: провозная способность, пасс./ч в одну сторону, {h}, {d}",
               leg="{a}–{b} пасс./ч ({n} трам./ч)", c="Центр, тыс. пасс./ч (одиночные составы)",
               lt="Одиночный / сдвоенный M5000: 206 / 412 мест"),
    "en": dict(t="Metrolink capacity, passengers/h per direction, {h}, {d}",
               leg="{a}–{b} passengers/h ({n} trams/h)", c="City centre, '000 passengers/h (single units)",
               lt="Single / double M5000: 206 / 412 places"),
}
for lang, T in TXT.items():
    fig, ax = plt.subplots(figsize=(12, 12))
    boroughs.plot(ax=ax, color="#f2f2f0", edgecolor="#999", linewidth=0.8)
    for b, r in boroughs.iterrows():
        c = r.geometry.representative_point()
        ax.annotate(b, (c.x, c.y), ha="center", fontsize=9, color="#888")
    def draw(a, k=1.0):
        for lo, hi, col in CLS:
            s_ = segb[(segb.tph_peak >= lo) & (segb.tph_peak <= hi)]
            for _, r in s_.iterrows():
                gpd.GeoSeries([r.geometry]).plot(ax=a, color=col, linewidth=(1.2 + r.tph_peak * 0.28) * k,
                                                 capstyle="round", zorder=3)
    draw(ax)
    x0, x1, y0, y1 = 379500, 389000, 394500, 400500
    ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec="#333", lw=0.8, ls="--"))
    ins = ax.inset_axes([0.64, 0.0, 0.42, 0.32])
    boroughs.plot(ax=ins, color="#f2f2f0", edgecolor="#bbb", linewidth=0.6)
    draw(ins, 1.6)
    for _, r in segb[segb.tph_peak >= 12].iterrows():
        m = r.geometry.interpolate(0.5, normalized=True)
        if x0 < m.x < x1 and y0 < m.y < y1:
            ins.annotate(f"{r.cap_peak_single / 1000:.1f}", (m.x, m.y), fontsize=7, fontweight="bold", color="#b30000",
                         ha="center", va="center", zorder=6)
    ins.set_xlim(x0, x1); ins.set_ylim(y0, y1); ins.set_xticks([]); ins.set_yticks([]); ins.set_xlabel(""); ins.set_ylabel("")
    ins.set_title(T["c"], fontsize=8)
    h = [Line2D([0], [0], color=col, lw=1.2 + n * 0.28,
                label=T["leg"].format(n=n, a=f"{n * TRAM_CAP:,}", b=f"{2 * n * TRAM_CAP:,}").replace(",", "\u202f" if lang == "ru" else ","))
         for n, col in ((4, "#9ecae1"), (8, "#4292c6"), (12, "#08519c"), (20, "#08306b"), (32, "#08306b"))]
    ax.legend(handles=h, loc="lower left", fontsize=8, frameon=True, title=T["lt"], title_fontsize=8)
    ax.set_axis_off(); ax.set_aspect("equal")
    ax.set_title(T["t"].format(h=stats["am_peak_hour"], d=f"{DATE[6:]}.{DATE[4:6]}.{DATE[:4]}"),
                 fontsize=15, loc="left", fontweight="bold")
    o = OUT if lang == "ru" else OUT / "en"
    o.mkdir(parents=True, exist_ok=True)
    fig.savefig(o / "5_capacity.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
