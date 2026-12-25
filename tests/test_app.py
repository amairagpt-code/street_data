"""Exercise the actual Bokeh entry point with a small, local Parquet cache."""

import asyncio
from pathlib import Path

import pytest
from bokeh.application import Application
from bokeh.application.handlers import ScriptHandler
from bokeh.document import Document
from bokeh.events import ButtonClick
from bokeh.models import (
    Button,
    ColumnDataSource,
    CustomJS,
    Div,
    Plot,
    Select,
    TextInput,
    TileRenderer,
)

from app import build_app
from fars import search
from fars.data import CrashDataset

ENTRY = Path(__file__).resolve().parents[1] / "app.py"


@pytest.fixture
def document(crashes, tmp_path, monkeypatch):
    path = tmp_path / "crashes.parquet"
    crashes.to_parquet(path)
    monkeypatch.setenv("FARS_CACHE_PATH", str(path))
    monkeypatch.delenv("ENABLE_STATS_TAB", raising=False)
    handler = ScriptHandler(filename=str(ENTRY))
    doc = Application(handler).create_document()
    assert not handler.failed, handler.error_detail
    return doc


def select(tab, title):
    return tab.select_one({"type": Select, "title": title})


def click(tab, label):
    btn = tab.select_one({"type": Button, "label": label})
    btn._trigger_event(ButtonClick(model=btn))


def points(tab):
    return tab.select_one({"type": ColumnDataSource}).data["x"]


def test_heatmap(document):
    tabs = document.roots[0].tabs
    assert [tab.title for tab in tabs] == [
        "Heatmap",
        "Year Comparison",
        "Charts",
        "Tour",
        "Playback",
    ]
    heat = tabs[0]
    assert points(heat) == [2, 3]
    assert select(heat, "Year Range").options == ["2019-2019", "2020-2024"]
    select(heat, "State").value = "California"
    assert points(heat) == [2]
    assert any(
        "Feb" in div.text and "12:00" in div.text for div in heat.select({"type": Div})
    )
    select(heat, "Cyclist").value = "No Cyclist"
    assert not points(heat)
    select(heat, "Year Range").value = "2019-2019"
    assert points(heat) == [1]
    select(heat, "Map Style").value = "Satellite"
    tiles = [r for r in heat.select({"type": TileRenderer}) if r.visible]
    assert len(tiles) == 1 and "World_Imagery" in tiles[0].tile_source.url


def test_comparison(document):
    tab = document.roots[0].tabs[1]

    def sides():
        return sorted([s.data["x"] for s in tab.select({"type": ColumnDataSource})])

    assert sides() == [[1], [2, 3]]
    select(tab, "State (Both Sides)").value = "Texas"
    assert sides() == [[], [3]]
    latest = next(
        w for w in tab.select({"type": Select, "title": "Year"}) if w.value == "2024"
    )
    latest.value = "2019"
    assert sides() == [[], []]


def test_charts(document):
    tab = document.roots[0].tabs[2]
    select(tab, "Year").value = "All"
    sources = list(tab.select({"type": ColumnDataSource}))
    assert any(s.data.get("y") == [1, 3] for s in sources)
    assert any(s.data["x"] == [0, 12, 23] for s in sources)
    select(tab, "State").value = "California"
    assert any(s.data.get("y") == [1, 2] for s in sources)


def test_navigation_and_playback(document):
    tabs = document.roots[0]
    heat, _, _, tour, play = tabs.tabs
    click(heat, "? Take a Tour")
    assert tabs.active == 3
    click(tour, "Next  >")
    click(tour, "Back")
    click(tour, "Return to Map")
    assert tabs.active == 0
    assert points(play) == [1]
    click(play, "▶")
    assert points(play) == [2, 3]
    click(play, "▶  Play")
    assert len(document.session_callbacks) == 1
    click(play, "⏹  Stop")
    assert not document.session_callbacks
    assert points(play) == [1]


def test_session_isolation_and_optional_stats(crashes, monkeypatch):
    monkeypatch.setenv("ENABLE_STATS_TAB", "1")
    dataset = CrashDataset(crashes)
    first, second = Document(), Document()
    for doc in (first, second):
        build_app(doc, dataset)
        assert doc.roots[0].tabs[-1].title == "Stats"
        assert doc.title == "FARS Crashes Heatmap"
        assert doc.to_json()
    heat = first.roots[0].tabs[0]
    select(heat, "State").value = "Texas"
    stats = first.roots[0].tabs[-1]
    assert any("Texas" in div.text for div in stats.select({"type": Div}))
    assert points(heat) == [3]
    assert points(second.roots[0].tabs[0]) == [2, 3]


@pytest.mark.parametrize("tab_index", [0, 1])
def test_search_updates_each_map(document, monkeypatch, tab_index):
    tab = document.roots[0].tabs[tab_index]
    widget = tab.select_one({"type": TextInput})
    lookups = []

    def fake_lookup(address):
        lookups.append(address)
        return (10, 20), (30, 40)

    monkeypatch.setattr(search, "lookup", fake_lookup)
    widget.value = "  Test  "
    (callback,) = document.session_callbacks
    asyncio.run(callback.callback())
    assert lookups == ["Test"]
    plots = list(tab.select({"type": Plot}))
    assert len(plots) == tab_index + 1
    for plot in plots:
        assert (plot.x_range.start, plot.x_range.end) == (10, 20)
        assert (plot.y_range.start, plot.y_range.end) == (30, 40)


def test_crash_details_and_playback_controls(document):
    tabs = document.roots[0].tabs
    details = list(tabs[0].select({"type": CustomJS}))
    assert any(
        "div.text = html" in js.code and "Street View" in js.code for js in details
    )
    play = tabs[4]
    click(play, "◀")
    assert points(play) == [2, 3]
    select(play, "Speed").value = "0.5s"
    click(play, "▶  Play")
    (timer,) = document.session_callbacks
    assert timer.period == 500
    timer.callback()
    assert points(play) == [1]
    click(play, "⏸  Pause")
    assert not document.session_callbacks
    select(play, "State").value = "Texas"
    assert points(play) == []
    assert any("N/A" in d.text for d in play.select({"type": Div}))
