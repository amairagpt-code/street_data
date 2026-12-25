from bokeh.layouts import column, row
from bokeh.models import Button, Div, Select

from ..components import (
    divider,
    involvement_controls,
    make_sidebar,
    sidebar_title,
    style,
)
from ..data import CrashFilters
from ..maps import crash_map, to_source
from ..summaries import period_summary


def build_playback_tab(dataset, doc):
    details = Div(
        width=200,
        text="",
        styles={
            "background": "#111827",
            "border-radius": "8px",
            "border": "1px solid #1e1e3a",
            "min-height": "300px",
        },
    )
    plot, source = crash_map(details, "")

    year_div = Div(sizing_mode="stretch_width")

    play_btn = Button(label="▶  Play", button_type="primary", width=120)
    stop_btn = Button(label="⏹  Stop", button_type="danger", width=120)
    prev_btn = Button(label="◀", button_type="default", width=60)
    next_btn = Button(label="▶", button_type="default", width=60)
    speed_sel = style(
        Select(title="Speed", value="1.5s", options=["0.5s", "1s", "1.5s", "2s", "3s"]),
        120,
    )
    state_sel = style(Select(title="State", value="All", options=dataset.states), 160)
    drunk_sel, ped_sel, bike_sel = involvement_controls(160)
    stats_div = Div(
        width=200,
        text="",
        styles={
            "background": "#111827",
            "border-radius": "8px",
            "border": "1px solid #1e1e3a",
            "padding": "10px 12px",
            "font-family": "sans-serif",
        },
    )

    year_index = 0
    timer = None

    def update_map():
        year = str(dataset.years[year_index])
        year_div.text = (
            '<div style="font-family:sans-serif;text-align:center;padding:10px 0 4px;">'
            '<span style="color:#4a90d9;font-size:52px;font-weight:700;letter-spacing:0.04em;">'
            + year
            + "</span>"
            '<span style="color:#555;font-size:13px;display:block;margin-top:2px;text-transform:uppercase;letter-spacing:0.1em;">Showing fatal crashes</span>'
            "</div>"
        )
        crashes = dataset.select(
            CrashFilters(
                year=year,
                state=state_sel.value,
                drunk=drunk_sel.value,
                pedestrian=ped_sel.value,
                cyclist=bike_sel.value,
            )
        )
        stats_div.text = period_summary(crashes)
        source.data = to_source(crashes, limit=(state_sel.value == "All"))

    def advance(delta=1):
        nonlocal year_index
        year_index = (year_index + delta) % len(dataset.years)
        update_map()

    def pause():
        nonlocal timer
        if timer is not None:
            doc.remove_periodic_callback(timer)
            timer = None
        play_btn.label = "▶  Play"

    def toggle():
        nonlocal timer
        if timer is not None:
            pause()
        else:
            milliseconds = int(float(speed_sel.value.rstrip("s")) * 1000)
            timer = doc.add_periodic_callback(advance, milliseconds)
            play_btn.label = "⏸  Pause"

    def stop():
        nonlocal year_index
        pause()
        year_index = 0
        update_map()

    def filter_change(attr, old, new):
        update_map()

    play_btn.on_click(toggle)
    stop_btn.on_click(stop)
    prev_btn.on_click(lambda: advance(-1))
    next_btn.on_click(lambda: advance())
    for w in [state_sel, drunk_sel, ped_sel, bike_sel]:
        w.on_change("value", filter_change)

    controls_row = row(
        prev_btn,
        play_btn,
        next_btn,
        stop_btn,
        speed_sel,
        sizing_mode="fixed",
        styles={
            "gap": "8px",
            "align-items": "flex-end",
            "padding": "8px 16px",
            "background": "#0d0d1a",
            "border-bottom": "1px solid #1e1e3a",
        },
    )

    sidebar = make_sidebar(
        sidebar_title("Playback", "Animate crashes by year"),
        state_sel,
        drunk_sel,
        ped_sel,
        bike_sel,
        divider(),
        stats_div,
        divider(),
        Div(
            width=200,
            text='<p style="color:#555;font-size:10px;font-family:sans-serif;text-transform:uppercase;letter-spacing:0.05em;margin:10px 0 4px;">Click a dot to inspect</p>',
        ),
        details,
    )

    top = column(
        year_div,
        controls_row,
        sizing_mode="stretch_width",
        styles={"background": "#0d0d1a"},
    )

    map_col = column(top, plot, sizing_mode="stretch_both")
    layout = row(sidebar, map_col, sizing_mode="stretch_both")

    update_map()
    return layout
