import html
import math
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, LogNorm, to_hex

HERE = Path(__file__).parent
GEOJSON = HERE / "vnm_admin1.geojson"
CSV = HERE / "vact_2026.csv"


RAMP = ["#b5e3ba", "#86cf8f", "#58b866", "#2f9e45", "#1a8234", "#0f6627", "#0a4a1c"]
CMAP = LinearSegmentedColormap.from_list("vact_greens", RAMP)
NO_DATA_COLOR = "#e4e4e4"
BORDER_COLOR = "#ffffff"
TEXT_COLOR = "#222222"
MUTED_TEXT_COLOR = "#666666"

TICK_CANDIDATES = [1_000, 2_000, 5_000, 10_000, 20_000, 50_000, 100_000, 200_000, 500_000]
SIMPLIFY_TOLERANCE = 0.002


def load_data() -> gpd.GeoDataFrame:
    gdf = gpd.read_file(GEOJSON)
    df = pd.read_csv(CSV)

    unmatched = set(df["province"]) - set(gdf["adm1_name"])
    if unmatched:
        raise ValueError(f"Provinces in CSV not found in GeoJSON: {sorted(unmatched)}")

    gdf["geometry"] = gdf.geometry.simplify_coverage(SIMPLIFY_TOLERANCE)

    return gdf.merge(df, left_on="adm1_name", right_on="province", how="left", validate="one_to_one")


def make_map(gdf: gpd.GeoDataFrame, column: str, title: str,
             label: str | None = None, subtitle: str | None = None,
             vmin: float | None = None, vmax: float | None = None,
             out_path: str | Path | None = None) -> folium.Map:
    label = label or column
    values = gdf[column]
    vmin = values.min() if vmin is None else vmin
    vmax = values.max() if vmax is None else vmax
    norm = LogNorm(vmin=vmin, vmax=vmax, clip=True)

    data = gdf[["adm1_name", "geometry"]].copy()
    data["fill"] = [NO_DATA_COLOR if pd.isna(v) else to_hex(CMAP(norm(v))) for v in values]
    data["value_text"] = ["Không có số liệu" if pd.isna(v) else f"{v:,.0f}" for v in values]

    m = folium.Map(tiles=None, zoom_snap=0.25)
    folium.GeoJson(
        data,
        style_function=lambda f: {"fillColor": f["properties"]["fill"], "fillOpacity": 1,
                                  "color": BORDER_COLOR, "weight": 0.8},
        highlight_function=lambda f: {"color": TEXT_COLOR, "weight": 2},
        tooltip=folium.GeoJsonTooltip(fields=["adm1_name", "value_text"],
                                      aliases=["Tỉnh/Thành phố", label], sticky=True),
    ).add_to(m)

    # Centre on the 34 provinces; the tiny Spratly/Paracel features would pull the view east.
    minx, miny, maxx, maxy = gdf[gdf["adm0_pcode"] == "VNM"].total_bounds
    m.fit_bounds([[miny, minx], [maxy, maxx]])
    m.get_root().html.add_child(folium.Element(_overlay_html(title, subtitle, label, vmin, vmax)))

    if out_path:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        m.save(out_path)
        
    return m


def _fit_bar(vmin: float, vmax: float, min_width: float = 220, max_width: float = 380) -> tuple[list[int], int]:
    """All round-number ticks in range, and the bar width (px) their labels need to not overlap.

    If that width would exceed max_width, ticks are dropped: an end tick when the bar's
    ends are the problem, otherwise the 2s, then the 5s.
    """
    gap, overhang = 8, 10  # px between labels; px a label may extend past the bar's ends
    span = math.log(vmax) - math.log(vmin)

    def frac(t: int) -> float:
        return (math.log(t) - math.log(vmin)) / span

    def half(t: int) -> float:
        return len(f"{t:,}") * 7 / 2  # half the label width, ~7px per character at 12px

    def edge_need(f: float, t: int) -> float:
        # width needed so a label at fraction f of the bar overhangs its end by at most `overhang`
        excess = half(t) - overhang
        return 0 if excess <= 0 else (math.inf if f <= 0 else excess / f)

    ticks = [t for t in TICK_CANDIDATES if vmin <= t <= vmax]
    while True:
        pair = max([(half(a) + half(b) + gap) / (frac(b) - frac(a)) for a, b in zip(ticks, ticks[1:])],
                   default=0)
        left = edge_need(frac(ticks[0]), ticks[0]) if ticks else 0
        right = edge_need(1 - frac(ticks[-1]), ticks[-1]) if ticks else 0
        need = max(min_width, pair, left, right)
        if need <= max_width or len(ticks) <= 1:
            return ticks, math.ceil(min(need, max_width))
        if max(left, right) >= pair:
            ticks.pop(0 if left >= right else -1)
        else:
            digit = "2" if any(str(t)[0] == "2" for t in ticks) else "5"
            ticks = [t for t in ticks if str(t)[0] != digit]


def _overlay_html(title: str, subtitle: str | None, label: str, vmin: float, vmax: float) -> str:
    esc = html.escape
    tick_values, bar_width = _fit_bar(vmin, vmax)
    stops = ", ".join(to_hex(CMAP(i / 10)) for i in range(11))

    def position(v: float) -> float:
        return (math.log(v) - math.log(vmin)) / (math.log(vmax) - math.log(vmin)) * bar_width

    ticks = "".join(
        f'<span style="position:absolute; left:{position(t):.1f}px; transform:translateX(-50%)">{t:,}</span>'
        for t in tick_values
    )
    subtitle_html = (f'<div style="color:{MUTED_TEXT_COLOR}; font-size:14px; margin-top:4px">{esc(subtitle)}</div>'
                     if subtitle else "")

    return f"""
<style>
  body {{ display: flex; flex-direction: column; height: 100vh; }}
  .folium-map {{ flex: 1 1 auto; height: auto !important; min-height: 0; }}
  .leaflet-container {{ background: #ffffff; }}
  .vact-title {{ flex: 0 0 auto; text-align: center; padding: 14px 24px 10px;
                color: {TEXT_COLOR}; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }}
  .vact-box {{ position: fixed; z-index: 1000; background: rgba(255,255,255,0.92);
              padding: 10px 14px; border: 1px solid #c8c8c8; border-radius: 6px; color: {TEXT_COLOR};
              font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }}
</style>
<div class="vact-title">
  <div style="font-size: 24px; font-weight: 700">{esc(title)}</div>
  {subtitle_html}
</div>
<div class="vact-box" style="bottom: 20px; left: 12px; font-size: 12px">
  <div style="font-weight: 600; margin-bottom: 6px">{esc(label)}</div>
  <div style="width: {bar_width}px; height: 12px; border-radius: 2px; background: linear-gradient(to right, {stops})"></div>
  <div style="position: relative; width: {bar_width}px; height: 16px; margin-top: 3px">{ticks}</div>
  <div style="margin-top: 6px; display: flex; align-items: center; gap: 6px">
    <span style="display: inline-block; width: 12px; height: 12px; background: {NO_DATA_COLOR}"></span>Không có số liệu
  </div>
  <div style="color: {MUTED_TEXT_COLOR}; margin-top: 4px">Di chuột vào tỉnh/thành phố để xem số liệu</div>
</div>
"""


def make_index(pages: list[tuple[str, str]], out_path: str | Path, title: str = "V-ACT 2026") -> None:
    out_path = Path(out_path)
    esc = html.escape
    tabs = "\n".join(
        f'    <a class="tab" href="#{esc(Path(src).stem)}" data-src="{esc(src)}">{esc(label)}</a>'
        for label, src in pages
    )

    out_path.write_text(f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>
  html, body {{ margin: 0; height: 100%; }}
  body {{ display: flex; flex-direction: column; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }}
  nav {{ display: flex; gap: 4px; padding: 8px 12px 0; border-bottom: 1px solid #c8c8c8;
         overflow-x: auto; flex: 0 0 auto; }}
  .tab {{ padding: 8px 14px; border: 1px solid transparent; border-bottom: none; border-radius: 6px 6px 0 0;
          color: {MUTED_TEXT_COLOR}; text-decoration: none; white-space: nowrap; font-size: 14px; }}
  .tab:hover {{ color: {TEXT_COLOR}; background: #f3f3f3; }}
  .tab.active {{ color: {TEXT_COLOR}; font-weight: 600; border-color: #c8c8c8; background: #ffffff;
                 margin-bottom: -1px; }}
  iframe {{ flex: 1 1 auto; width: 100%; border: 0; }}
</style>
</head>
<body>
  <nav>
{tabs}
  </nav>
  <iframe id="map" title="{esc(title)}"></iframe>
<script>
  const tabs = [...document.querySelectorAll(".tab")];
  const frame = document.getElementById("map");
  function show() {{
    const id = location.hash.slice(1);
    const tab = tabs.find(t => t.getAttribute("href") === "#" + id) || tabs[0];
    tabs.forEach(t => t.classList.toggle("active", t === tab));
    if (frame.getAttribute("src") !== tab.dataset.src) frame.src = tab.dataset.src;
  }}
  window.addEventListener("hashchange", show);
  show();
</script>
</body>
</html>
""", encoding="utf-8")
