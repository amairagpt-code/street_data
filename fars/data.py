"""Crash selection and aggregation. No Bokeh models or file reads at import."""

import os
from dataclasses import dataclass

import pandas as pd

from .constants import STATE_POP

AGE_COLUMNS = {
    "Child (0-15)": "HAS_CHILD",
    "Youth (16-20)": "HAS_YOUTH",
    "Adult (21-59)": "HAS_ADULT",
    "Older Adult (60+)": "HAS_OLDER",
}
DRIVER_OPTIONS = ("Drunk Drivers Involved", "No Drunk Drivers")
PEDESTRIAN_OPTIONS = ("Pedestrian Involved", "No Pedestrian")
CYCLIST_OPTIONS = ("Cyclist Involved", "No Cyclist")


def years_from_label(label):
    start, _, end = str(label).partition("-")
    return list(range(int(start), int(end or start) + 1))


@dataclass(frozen=True)
class CrashFilters:
    year: str
    state: str = "All"
    drunk: str = "All"
    pedestrian: str = "All"
    cyclist: str = "All"
    age: str = "All"
    hours: tuple = (0, 23)


class CrashDataset:
    """Index the cache once per session. Charts include unknown hours in overall totals."""

    def __init__(self, frame):
        if frame.empty:
            raise ValueError("The FARS cache contains no crashes")
        self.frame = frame
        self.by_year = {
            year: group.reset_index(drop=True) for year, group in frame.groupby("YEAR")
        }
        self.years = sorted(self.by_year)
        self.year_labels = [str(year) for year in reversed(self.years)]
        self.states = ["All", *sorted(frame["STATE_NAME"].unique())]
        first, last = self.years[0], self.years[-1]
        self.periods = [
            f"{max(start, first)}-{min(start + 4, last)}"
            for start in range(first - first % 5, last + 1, 5)
        ]

    def rows(self, year, state="All"):
        if year == "All":
            rows = self.frame
        else:
            chunks = [
                self.by_year[y] for y in years_from_label(year) if y in self.by_year
            ]
            if not chunks:
                return self.frame.iloc[:0]
            rows = (
                chunks[0] if len(chunks) == 1 else pd.concat(chunks, ignore_index=True)
            )
        return rows if state == "All" else rows[rows["STATE_NAME"] == state]

    def select(self, filters: CrashFilters):
        rows = self.rows(filters.year, filters.state)
        mask = rows["HOUR"].between(*filters.hours) & (rows["HOUR"] < 99)
        for field, choice, options in (
            ("DRUNK_DR", filters.drunk, DRIVER_OPTIONS),
            ("PEDS", filters.pedestrian, PEDESTRIAN_OPTIONS),
            ("PBICYC", filters.cyclist, CYCLIST_OPTIONS),
        ):
            if choice == options[0]:
                mask &= rows[field] > 0
            elif choice == options[1]:
                mask &= rows[field] == 0
        if filters.age in AGE_COLUMNS:
            mask &= rows[AGE_COLUMNS[filters.age]] > 0
        return rows[mask]


def load_crashes():
    path = os.environ.get("FARS_CACHE_PATH", "/home/ubuntu/fars_cache.parquet")
    return CrashDataset(pd.read_parquet(path))


def state_rankings(rows, per_capita):
    counts = rows["STATE_NAME"].value_counts()
    if per_capita:
        rates = {
            state: round(count / STATE_POP[state] * 100000, 2)
            for state, count in counts.items()
            if STATE_POP.get(state, 0) > 0
        }
        return pd.Series(rates).sort_values(ascending=False).head(15)
    return counts.head(15).sort_values(ascending=False)
