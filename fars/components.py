from pathlib import Path

from bokeh.layouts import column
from bokeh.models import Div, RangeSlider, Select

from .constants import DARK_BG, DARK_BORDER, DARK_PANEL, TEXT_DIM, TEXT_LIGHT
from .data import (
    AGE_COLUMNS,
    CYCLIST_OPTIONS,
    DRIVER_OPTIONS,
    PEDESTRIAN_OPTIONS,
    CrashFilters,
)


def asset(filename):
    return (Path(__file__).parent / "assets" / filename).read_text(encoding="utf-8")


def style(widget, width=200):
    widget.width = width
    widget.stylesheets = [
        f"""
        :host .bk-input {{
            background: {DARK_PANEL};
            color: {TEXT_LIGHT};
            border: 1px solid {DARK_BORDER};
            border-radius: 20px;
            padding: 5px 12px;
            font-size: 12px;
        }}
        :host .bk-input:hover {{ border-color: #555; }}
        :host label {{
            color: {TEXT_DIM};
            font-size: 10px;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
    """
    ]
    return widget


def divider(width=200):
    return Div(
        width=width,
        text='<div style="border-top:1px solid #1e1e3a;margin:8px 0;"></div>',
    )


def involvement_controls(width):
    return tuple(
        style(Select(title=title, value="All", options=["All", *choices]), width)
        for title, choices in (
            ("Drunk Drivers", DRIVER_OPTIONS),
            ("Pedestrian", PEDESTRIAN_OPTIONS),
            ("Cyclist", CYCLIST_OPTIONS),
        )
    )


def filter_controls(year, state, width, hour_title):
    drunk, ped, bike = involvement_controls(width)
    age = style(
        Select(title="Age Group", value="All", options=["All", *AGE_COLUMNS]), width
    )
    hour = style(
        RangeSlider(start=0, end=23, value=(0, 23), step=1, title=hour_title), width
    )
    return {
        "year": year,
        "state": state,
        "drunk": drunk,
        "ped": ped,
        "bike": bike,
        "age": age,
        "hour": hour,
    }


def read_filters(widgets):
    return CrashFilters(
        year=widgets["year"].value,
        state=widgets["state"].value,
        drunk=widgets["drunk"].value,
        pedestrian=widgets["ped"].value,
        cyclist=widgets["bike"].value,
        age=widgets["age"].value,
        hours=widgets["hour"].value,
    )


def watch_filters(widgets, callback):
    for key, widget in widgets.items():
        widget.on_change("value_throttled" if key == "hour" else "value", callback)


def sidebar_title(title, subtitle):
    return Div(
        width=200,
        text=f"""
        <div style="padding:4px 0 12px;border-bottom:1px solid #1e1e3a;font-family:sans-serif;">
            <p style="color:{TEXT_LIGHT};font-size:14px;font-weight:600;margin:0 0 2px;">{title}</p>
            <p style="color:{TEXT_DIM};font-size:11px;margin:0;">{subtitle}</p>
        </div>
    """,
    )


def make_sidebar(*children):
    return column(
        *children,
        width=220,
        sizing_mode="fixed",
        styles={
            "background": DARK_BG,
            "padding": "16px 14px",
            "overflow-y": "auto",
            "height": "100vh",
            "border-right": "1px solid #1e1e3a",
            "box-sizing": "border-box",
        },
    )
