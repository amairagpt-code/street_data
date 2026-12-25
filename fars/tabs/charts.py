from bokeh.layouts import column, row
from bokeh.models import ColumnDataSource, FactorRange, Select
from bokeh.plotting import figure

from ..components import make_sidebar, sidebar_title, style
from ..constants import DARK_BG
from ..data import AGE_COLUMNS, state_rankings


def make_chart(title, height=280, **kwargs):
    p = figure(
        title=title,
        height=height,
        sizing_mode="stretch_width",
        tools="",
        toolbar_location=None,
        **kwargs,
    )
    p.background_fill_color = "#1a1a2e"
    p.border_fill_color = "#0d0d1a"
    p.outline_line_color = "#2a2a4a"
    p.title.text_color = "#e0e0e0"
    p.title.text_font_size = "12pt"
    p.xaxis.major_label_text_color = "#888"
    p.yaxis.major_label_text_color = "#888"
    p.xaxis.axis_line_color = "#2a2a4a"
    p.yaxis.axis_line_color = "#2a2a4a"
    p.xgrid.grid_line_color = "#1e1e3a"
    p.ygrid.grid_line_color = "#1e1e3a"
    return p


def build_charts_tab(dataset):
    chart_year = style(
        Select(
            title="Year",
            value=dataset.year_labels[0],
            options=["All"] + dataset.year_labels,
        ),
        200,
    )
    chart_state = style(Select(title="State", value="All", options=dataset.states), 200)
    chart_norm = style(
        Select(
            title="State Ranking",
            value="Raw Count",
            options=["Raw Count", "Per 100k People"],
        ),
        200,
    )
    age_groups = list(AGE_COLUMNS)
    age_colors = ["#ff6b9d", "#c77dff", "#4a90d9", "#f5a623"]
    init_states = dataset.states[1:16]
    hour_chart = make_chart("Crashes by Hour of Day")
    hour_chart.xaxis.axis_label = "Hour"
    hour_chart.yaxis.axis_label = "Crashes"
    src_hour = ColumnDataSource(data={"x": [], "top": []})
    hour_chart.vbar(
        x="x", top="top", width=0.8, source=src_hour, color="#4a90d9", alpha=0.8
    )

    year_chart = make_chart("Crashes by Year")
    year_chart.xaxis.axis_label = "Year"
    year_chart.yaxis.axis_label = "Crashes"
    src_year_chart = ColumnDataSource(data={"x": [], "y": []})
    year_chart.line(x="x", y="y", source=src_year_chart, color="#f5c842", line_width=2)
    year_chart.scatter(x="x", y="y", source=src_year_chart, color="#f5c842", size=7)

    state_chart = make_chart(
        "Top 15 States by Crashes", 320, x_range=FactorRange(factors=init_states)
    )
    state_chart.xaxis.axis_label = "State"
    state_chart.xaxis.major_label_orientation = 1.0
    src_state_chart = ColumnDataSource(
        data={"x": init_states, "top": [0] * len(init_states)}
    )
    state_chart.vbar(
        x="x", top="top", width=0.8, source=src_state_chart, color="#7bc67e", alpha=0.8
    )

    age_chart = make_chart(
        "Crashes by Age Group", x_range=FactorRange(factors=age_groups)
    )
    age_chart.xaxis.axis_label = "Age Group"
    age_chart.yaxis.axis_label = "Crashes"
    src_age = ColumnDataSource(
        data={"x": age_groups, "top": [0] * 4, "color": age_colors}
    )
    age_chart.vbar(
        x="x", top="top", width=0.6, source=src_age, color="color", alpha=0.85
    )

    def update_charts(attr, old, new):
        year = chart_year.value
        state = chart_state.value
        crashes = dataset.rows(year, state)
        known_hours = crashes[crashes["HOUR"] < 99]
        if len(known_hours) > 0:
            hour_counts = known_hours["HOUR"].value_counts().sort_index()
            src_hour.data = {
                "x": hour_counts.index.tolist(),
                "top": hour_counts.values.tolist(),
            }
        else:
            src_hour.data = {"x": [], "top": []}
        if year == "All":
            year_counts = crashes.groupby("YEAR_STR")["ST_CASE"].count().sort_index()
            src_year_chart.data = {
                "x": year_counts.index.tolist(),
                "y": year_counts.values.tolist(),
            }
            year_chart.visible = True
        else:
            year_chart.visible = False
        if state == "All":
            norm_mode = chart_norm.value
            ranking = state_rankings(crashes, norm_mode == "Per 100k People")
            new_states = ranking.index.tolist()
            new_tops = ranking.values.tolist()
            if norm_mode == "Per 100k People":
                state_chart.title.text = "Top 15 States by Crashes (per 100k people)"
                state_chart.yaxis.axis_label = "Crashes per 100k"
            else:
                state_chart.title.text = "Top 15 States by Crashes"
                state_chart.yaxis.axis_label = "Crashes"
            if new_states:
                state_chart.x_range.factors = new_states
                src_state_chart.data = {"x": new_states, "top": new_tops}
            state_chart.visible = True
        else:
            state_chart.visible = False
        age_vals = [int(crashes[field].sum()) for field in AGE_COLUMNS.values()]
        src_age.data = {"x": age_groups, "top": age_vals, "color": age_colors}

    chart_year.on_change("value", update_charts)
    chart_state.on_change("value", update_charts)
    chart_norm.on_change("value", update_charts)

    chart_sidebar = make_sidebar(
        sidebar_title("Charts", "Filter the data below"),
        chart_year,
        chart_state,
        chart_norm,
    )

    chart_grid = column(
        row(hour_chart, year_chart, sizing_mode="stretch_width"),
        row(age_chart, sizing_mode="stretch_width"),
        state_chart,
        sizing_mode="stretch_both",
        styles={"padding": "16px", "background": DARK_BG, "overflow-y": "auto"},
    )

    layout = row(chart_sidebar, chart_grid, sizing_mode="stretch_both")
    update_charts(None, None, None)
    return layout
