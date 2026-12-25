"""Bokeh entry point. Each document owns its controls, data and callbacks."""

import logging
import os

from bokeh.models import TabPanel, Tabs
from bokeh.plotting import curdoc
from jinja2 import Template

from fars.components import asset
from fars.constants import STATE_CODES
from fars.data import load_crashes
from fars.tabs.charts import build_charts_tab
from fars.tabs.comparison import build_comparison_tab
from fars.tabs.heatmap import build_heatmap_tab
from fars.tabs.playback import build_playback_tab
from fars.tabs.tour import build_tour_tab


def build_app(doc, dataset=None):
    if dataset is None:
        dataset = load_crashes()
    tabs = Tabs(sizing_mode="stretch_both")
    tour, start_tour = build_tour_tab(tabs)
    heatmap, filters = build_heatmap_tab(dataset, start_tour)
    tabs.tabs = [
        TabPanel(title="Heatmap", child=heatmap),
        TabPanel(title="Year Comparison", child=build_comparison_tab(dataset)),
        TabPanel(title="Charts", child=build_charts_tab(dataset)),
        TabPanel(title="Tour", child=tour),
        TabPanel(title="Playback", child=build_playback_tab(dataset, doc)),
    ]
    if os.environ.get("ENABLE_STATS_TAB") == "1":
        try:
            from stats_tab import build_stats_tab

            stats = build_stats_tab(dataset.frame, dataset.select, filters, STATE_CODES)
            tabs.tabs.append(TabPanel(title="Stats", child=stats))
        except Exception:
            logging.getLogger(__name__).exception("Stats tab disabled")
    doc.template = Template(asset("loading.html"))
    doc.add_root(tabs)
    doc.title = "FARS Crashes Heatmap"


if __name__.startswith("bokeh_app_") or __name__ == "__main__":
    build_app(curdoc())
