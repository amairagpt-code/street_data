"""Shared address lookup for a single map or a comparison pair."""

import asyncio
import logging
import math

import requests

EARTH_RADIUS = 6378137


def map_bounds(place):
    latitude, longitude = float(place["lat"]), float(place["lon"])
    x = longitude * (EARTH_RADIUS * math.pi / 180)
    y = math.log(math.tan((90 + latitude) * math.pi / 360)) * EARTH_RADIUS
    kind = place.get("type")
    if kind == "state":
        radius = 350000
    elif place.get("class") == "boundary" and kind == "administrative":
        radius = 25000
    elif kind in ("suburb", "neighbourhood", "quarter", "village", "town"):
        radius = 10000
    else:
        radius = 1500
    return (x - radius, x + radius), (y - radius, y + radius)


def lookup(address):
    response = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": address, "format": "json", "limit": 1},
        headers={"User-Agent": "FARS-Map/1.0"},
        timeout=5,
    )
    response.raise_for_status()
    results = response.json()
    return map_bounds(results[0]) if results else None


def bind_search(widget, *plots):
    # Property callbacks are synchronous. Bokeh awaits an async next-tick callback.
    def schedule(attr, old, new):
        if new.strip():
            widget.document.add_next_tick_callback(lambda: search(new))

    async def search(new):
        if widget.value != new:
            return
        try:
            bounds = await asyncio.get_running_loop().run_in_executor(
                None, lookup, new.strip()
            )
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
            logging.getLogger(__name__).warning("Map search failed", exc_info=True)
            return
        if bounds and widget.value == new:
            (left, right), (bottom, top) = bounds
            for plot in plots:
                plot.x_range.update(start=left, end=right)
                plot.y_range.update(start=bottom, end=top)

    widget.on_change("value", schedule)
