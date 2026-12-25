import os

from bokeh.models import ColumnDataSource, CustomJS, TapTool, WMTSTileSource
from bokeh.plotting import figure

from .components import asset
from .constants import (
    DOT_LIMIT,
    TEXT_LIGHT,
    TILE_OPTIONS,
    USA_X_MAX,
    USA_X_MIN,
    USA_Y_MAX,
    USA_Y_MIN,
)

MAP_FIELDS = (
    "x",
    "y",
    "color",
    "STATE_NAME",
    "MONTH",
    "DAY",
    "YEAR",
    "HOUR_STR",
    "FATALS",
    "DRUNK_DR",
    "PEDS",
    "PBICYC",
)


def crash_map(details, title_text=""):
    """Return a fresh plot and data source with linked click details."""
    plot = figure(
        x_axis_type="mercator",
        y_axis_type="mercator",
        x_range=(USA_X_MIN, USA_X_MAX),
        y_range=(USA_Y_MIN, USA_Y_MAX),
        sizing_mode="stretch_both",
        tools="pan,wheel_zoom,box_zoom,reset",
        active_scroll="wheel_zoom",
    )
    for index, url in enumerate(TILE_OPTIONS.values()):
        plot.add_tile(WMTSTileSource(url=url)).visible = index == 0
    plot.axis.visible = False
    plot.grid.visible = False
    plot.background_fill_color = "#1a1a1a"
    plot.border_fill_color = "#1a1a1a"
    plot.outline_line_color = None
    plot.title.text = title_text
    plot.title.text_color = TEXT_LIGHT
    plot.title.text_font_size = "13pt"
    plot.title.align = "center"
    source = ColumnDataSource(data={field: [] for field in MAP_FIELDS})
    attach_details(plot, source, details)
    return plot, source


def attach_details(plot, source, info_div):
    pts = plot.scatter(
        x="x",
        y="y",
        size=5,
        fill_color="color",
        line_color=None,
        fill_alpha=0.75,
        source=source,
        nonselection_fill_alpha=0.3,
        selection_fill_color="white",
        selection_line_color="#4a90d9",
        selection_line_width=1,
    )
    tap_cb = CustomJS(
        args={
            "source": source,
            "div": info_div,
            "apiKey": os.environ.get("GOOGLE_MAPS_API_KEY", ""),
        },
        code=asset("details.js"),
    )
    source.selected.js_on_change("indices", tap_cb)
    plot.add_tools(TapTool(renderers=[pts]))


def to_source(rows, limit=True):
    if limit and len(rows) > DOT_LIMIT:
        rows = rows.sample(DOT_LIMIT, random_state=42)
    return {field: rows[field].tolist() for field in MAP_FIELDS}
