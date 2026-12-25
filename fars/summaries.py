"""Format state and playback summaries from the full selection before sampling."""

from jinja2 import Template

from .components import asset
from .constants import TEXT_LIGHT

SUMMARY = Template(asset("summary.html"), autoescape=True)
MONTHS = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def percentage(crashes, column):
    if crashes.empty:
        return "N/A"
    count = len(crashes[crashes[column] > 0])
    return f"{round(count / len(crashes) * 100, 1)}%"


def state_summary(crashes):
    """The heatmap selection already excludes unknown hours."""
    hour = int(crashes["HOUR"].value_counts().idxmax())
    month = int(crashes["MONTH"].value_counts().idxmax())
    return SUMMARY.render(
        title="State Summary",
        size=11,
        weight=500,
        rows=[
            ("Deadliest Hour", f"{hour:02d}:00", TEXT_LIGHT),
            (
                "Deadliest Month",
                MONTHS[month] if 1 <= month <= 12 else "N/A",
                TEXT_LIGHT,
            ),
            ("Drunk Driver", percentage(crashes, "DRUNK_DR"), "#ff4444"),
            ("Pedestrian", percentage(crashes, "PEDS"), "#ffd700"),
        ],
    )


def period_summary(crashes):
    fatalities = int(crashes["FATALS"].sum())
    return SUMMARY.render(
        title="Period Summary",
        size=12,
        weight=600,
        rows=[
            ("Crashes", f"{len(crashes):,}", "#ff8c00"),
            ("Fatalities", f"{fatalities:,}", "#ff4444"),
            ("Drunk Driver %", percentage(crashes, "DRUNK_DR"), TEXT_LIGHT),
        ],
    )
