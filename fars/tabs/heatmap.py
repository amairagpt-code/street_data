from bokeh.layouts import row
from bokeh.models import Div, Select, TextInput

from ..components import (
    asset,
    divider,
    filter_controls,
    make_sidebar,
    read_filters,
    sidebar_title,
    style,
    watch_filters,
)
from ..constants import (
    DARK_BORDER,
    DARK_PANEL,
    DOT_LIMIT,
    TEXT_DIM,
    TEXT_LIGHT,
    TILE_OPTIONS,
)
from ..maps import crash_map, to_source
from ..search import bind_search
from ..summaries import state_summary


def build_heatmap_tab(dataset, tour_start_btn):
    minimal_css = Div(
        sizing_mode="stretch_width", text="<style>" + asset("app.css") + "</style>"
    )
    legend_div = Div(width=200, text=asset("legend.html").format(TEXT_DIM=TEXT_DIM))
    width = 200

    details = Div(
        width=width,
        text="",
        styles={"background": "transparent", "border": "none", "min-height": "0px"},
    )
    plot, source = crash_map(details, "FARS Crashes Heatmap")

    address_input = style(
        TextInput(title="Search Location", placeholder="Search address or city...")
    )
    period = style(
        Select(title="Year Range", value=dataset.periods[-1], options=dataset.periods)
    )
    state = style(Select(title="State", value="All", options=dataset.states))

    widgets = filter_controls(period, state, width, "Time of Day")
    widgets["hour"].stylesheets.append(asset("slider.css"))
    normalization = style(
        Select(
            title="View As", value="Raw Count", options=["Raw Count", "Per 100k People"]
        )
    )
    map_style = style(
        Select(
            title="Map Style", value="Dark (Default)", options=list(TILE_OPTIONS.keys())
        )
    )

    stats_div = Div(
        width=width,
        text="",
        styles={
            "background": "#111827",
            "border-radius": "8px",
            "border": "1px solid #1e1e3a",
            "padding": "10px 12px",
            "margin-top": "6px",
            "font-family": "sans-serif",
        },
    )

    crash_div = Div(
        width=width,
        text="",
        stylesheets=[
            f"""
        :host div {{ color:{TEXT_LIGHT}; font-size:13px; padding:6px 10px;
                     background:{DARK_PANEL}; border-radius:12px;
                     border:1px solid {DARK_BORDER}; margin-top:4px; }}
    """
        ],
    )

    def refresh(attr, old, new):
        crashes = dataset.select(read_filters(widgets))
        count = len(crashes)
        fatals = int(crashes["FATALS"].sum())
        sampled = count > DOT_LIMIT
        if normalization.value == "Per 100k People" and state.value != "All":
            crash_div.text = f'<b style="color:#ff8c00">{count:,}</b> crashes (raw)'
        elif normalization.value == "Per 100k People" and state.value == "All":
            crash_div.text = '<span style="color:#888;font-size:11px;">Select a state for per-100k view</span>'
        else:
            sample_note = (
                f' <span style="color:#555;font-size:10px;">(showing {DOT_LIMIT:,})</span>'
                if sampled
                else ""
            )
            crash_div.text = (
                f'<b style="color:#ff8c00">{count:,}</b> crashes &nbsp;|&nbsp; '
                f'<b style="color:#ff4444">{fatals:,}</b> fatalities{sample_note}'
            )
        stats_div.visible = state.value != "All" and not crashes.empty
        stats_div.text = state_summary(crashes) if stats_div.visible else ""
        source.data = to_source(crashes, limit=(state.value == "All"))
        chosen = list(TILE_OPTIONS).index(map_style.value)
        tile_renderers = [r for r in plot.renderers if hasattr(r, "tile_source")]
        for idx, tr in enumerate(tile_renderers):
            tr.visible = idx == chosen

    bind_search(address_input, plot)
    watch_filters(widgets, refresh)
    for widget in (normalization, map_style):
        widget.on_change("value", refresh)
    sidebar = make_sidebar(
        minimal_css,
        sidebar_title(
            "FARS Fatal Crashes", f"{dataset.years[0]} - {dataset.years[-1]} · NHTSA"
        ),
        tour_start_btn,
        legend_div,
        divider(),
        address_input,
        crash_div,
        stats_div,
        Div(
            width=width,
            text='<p style="color:#555;font-size:10px;font-family:sans-serif;text-transform:uppercase;letter-spacing:0.05em;margin:10px 0 4px;">Click a dot to inspect</p>',
        ),
        details,
        divider(),
        Div(
            text='<p style="color:#555;font-size:11px;font-family:sans-serif;text-transform:uppercase;letter-spacing:0.05em;margin:10px 0 8px;font-weight:bold;">Filters</p>'
        ),
        map_style,
        period,
        state,
        widgets["drunk"],
        widgets["ped"],
        widgets["bike"],
        widgets["age"],
        normalization,
        widgets["hour"],
        Div(
            width=200,
            text='<div style="display:flex;justify-content:space-between;font-family:sans-serif;color:#555;font-size:10px;margin-top:-6px;padding:0 2px;"><span>0</span><span>12</span><span>24</span></div>',
        ),
    )

    layout = row(sidebar, plot, sizing_mode="stretch_both")

    refresh(None, None, None)
    return layout, widgets
