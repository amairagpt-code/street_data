from bokeh.layouts import column, row
from bokeh.models import Div, Select, TextInput

from ..components import (
    filter_controls,
    read_filters,
    style,
    watch_filters,
)
from ..constants import DARK_BG, TEXT_LIGHT
from ..maps import crash_map, to_source
from ..search import bind_search


def panel_title(text, width=180):
    return Div(
        width=width,
        text=f'<p style="color:{TEXT_LIGHT};font-size:13px;font-weight:600;font-family:sans-serif;margin:0 0 8px;">{text}</p>',
    )


def comparison_panel(dataset, state, default_year, side, on_update):
    details = Div(
        width=180,
        text="",
        styles={
            "background": "#0d0d1a",
            "border-radius": "8px",
            "border": "1px solid #1e1e3a",
            "padding": "0 10px",
            "min-height": "300px",
            "margin-top": "6px",
        },
    )
    plot, source = crash_map(details, "")
    year = style(
        Select(title="Year", value=default_year, options=dataset.year_labels), 180
    )
    widgets = filter_controls(year, state, 180, "Hour Range")
    widgets["hour"].stylesheets.append(
        ":host .bk-slider-title { color: #e0e0e0 !important; }"
    )
    summary = Div(
        width=180,
        text="",
        styles={
            "color": "#e0e0e0",
            "font-size": "12px",
            "padding": "4px 8px",
            "background": "#1a1a2e",
            "border-radius": "12px",
            "border": "1px solid #2a2a4a",
        },
    )

    def refresh(attr, old, new):
        crashes = dataset.select(read_filters(widgets))
        count = len(crashes)
        fatalities = int(crashes["FATALS"].sum())
        summary.text = (
            f'<b style="color:#ff8c00">{count:,}</b> crashes &nbsp;|&nbsp; '
            f'<b style="color:#ff4444">{fatalities:,}</b> fatalities'
        )
        source.data = to_source(crashes)
        plot.title.text = f"{year.value}  --  {state.value}"
        on_update(side, year.value, count)

    watch_filters(widgets, refresh)
    refresh(None, None, None)
    border = "border-right" if side == "left" else "border-left"
    controls = column(
        panel_title(f"{side.title()} Map"),
        year,
        widgets["drunk"],
        widgets["ped"],
        widgets["bike"],
        widgets["age"],
        widgets["hour"],
        summary,
        details,
        width=200,
        sizing_mode="fixed",
        styles={
            "background": DARK_BG,
            "padding": "12px",
            border: "1px solid #1e1e3a",
            "height": "100%",
            "box-sizing": "border-box",
        },
    )
    return controls, plot


def build_comparison_tab(dataset):
    comp_state = style(
        Select(title="State (Both Sides)", value="All", options=dataset.states), 200
    )
    comp_search_input = style(
        TextInput(title="Search Map View", placeholder="Search both maps..."), 240
    )
    trend_div = Div(
        width=110,
        text="",
        styles={
            "font-family": "sans-serif",
            "padding": "8px 4px",
            "text-align": "center",
        },
    )

    results = {}

    def update_trend(side, year, count):
        results[side] = (year, count)
        if len(results) < 2:
            return
        left_year, left_count = results["left"]
        right_year, right_count = results["right"]
        if left_count == 0 or right_count == 0:
            trend_div.text = ""
            return
        pct = round((right_count - left_count) / left_count * 100, 1)
        if pct > 0:
            arrow, color, word = "&#9650;", "#ff4444", "more"
        elif pct < 0:
            arrow, color, word = "&#9660;", "#7bc67e", "fewer"
        else:
            arrow, color, word = "&#9654;", "#888", "same"
        trend_div.text = (
            f'<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;padding:12px 6px;font-family:sans-serif;gap:6px;">'
            f'<span style="color:#666;font-size:10px;letter-spacing:0.06em;text-transform:uppercase;">{left_year}</span>'
            f'<span style="color:{color};font-size:28px;line-height:1;">{arrow}</span>'
            f'<span style="color:{color};font-size:18px;font-weight:700;line-height:1;">{abs(pct)}%</span>'
            f'<span style="color:{color};font-size:10px;">{word} crashes</span>'
            f'<span style="color:#666;font-size:10px;letter-spacing:0.06em;text-transform:uppercase;">{right_year}</span>'
            f"</div>"
        )

    years = dataset.year_labels
    left_panel, p_left = comparison_panel(
        dataset, comp_state, years[0], "left", update_trend
    )
    right_panel, p_right = comparison_panel(
        dataset,
        comp_state,
        years[1] if len(years) > 1 else years[0],
        "right",
        update_trend,
    )
    bind_search(comp_search_input, p_left, p_right)
    state_row = row(
        comp_state,
        comp_search_input,
        sizing_mode="fixed",
        styles={
            "background": DARK_BG,
            "padding": "8px 16px",
            "border-bottom": "1px solid #1e1e3a",
            "gap": "20px",
        },
    )

    trend_panel = column(
        trend_div,
        width=120,
        sizing_mode="fixed",
        styles={
            "background": DARK_BG,
            "border-left": "1px solid #1e1e3a",
            "border-right": "1px solid #1e1e3a",
            "height": "100%",
            "display": "flex",
            "align-items": "center",
            "justify-content": "center",
            "box-sizing": "border-box",
        },
    )

    maps_row = row(
        left_panel,
        p_left,
        trend_panel,
        p_right,
        right_panel,
        sizing_mode="stretch_both",
    )
    layout = column(state_row, maps_row, sizing_mode="stretch_both")
    return layout
