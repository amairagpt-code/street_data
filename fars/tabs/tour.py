from bokeh.layouts import column, row
from bokeh.models import Button, Div, Spacer

TOUR_STEPS = [
    (
        "Welcome to the FARS Crash Map",
        "This tool visualizes every fatal traffic crash in the US from 2001 to 2024, using data from the NHTSA Fatality Analysis Reporting System. Each dot on the map is one fatal crash.",
        "#4a90d9",
    ),
    (
        "Year Filter",
        "Use the Year dropdown in the sidebar to select the range of years you would like to view and the map will update.",
        "#4a90d9",
    ),
    (
        "State Filter",
        "Use the State dropdown to focus on a specific state, or keep it on All to see the entire country.",
        "#4a90d9",
    ),
    (
        "Crash Type Filters",
        "Filter by who was involved. Red dots = drunk driver. Yellow = pedestrian. Cyan = cyclist. Orange = other fatal crash. Use the dropdowns to isolate any type.",
        "#ff8c00",
    ),
    (
        "Age Group Filter",
        "Filter crashes by the age of any person involved. Choose Child (0-15), Youth (16-20), Adult (21-59), or Older Adult (60+).",
        "#c77dff",
    ),
    (
        "Hour Range Slider",
        "Drag the slider handles to filter by time of day. For example, set it to 22-23 to see late-night crashes, or 7-9 for morning rush hour patterns.",
        "#f5c842",
    ),
    (
        "Address Search",
        "Type any US address, city, or state and press Enter. The map zooms to that location automatically, all the way down to street level.",
        "#7bc67e",
    ),
    (
        "Clicking a Dot",
        "Click any dot on the map to inspect that crash. A panel in the sidebar shows the location, date, time, fatalities, and who was involved.",
        "#7bc67e",
    ),
    (
        "Year Comparison Tab",
        "The Year Comparison tab places two years side by side for the same state. Each side has independent filters, making year-over-year analysis easy.",
        "#4a90d9",
    ),
    (
        "Charts Tab",
        "The Charts tab shows statistical breakdowns: crashes by hour, year trend, top states, and age group distribution. Use the filters to narrow the data.",
        "#4a90d9",
    ),
    (
        "You Are All Set",
        "You now know how to use the FARS Crash Map. Use the filters to build a specific view, click dots to inspect crashes, and switch tabs to compare years or see charts. Click Return to Map to start exploring.",
        "#7bc67e",
    ),
]


def build_tour_tab(tabs):
    tour_step = 0
    tour_card_div = Div(sizing_mode="stretch_width", text="")
    tour_next_btn = Button(label="Next", button_type="primary", width=160)
    tour_back_btn = Button(label="Back", button_type="default", width=130)
    tour_exit_btn = Button(label="Return to Map", button_type="default", width=200)
    tour_btn_row = row(
        tour_exit_btn,
        tour_back_btn,
        tour_next_btn,
        sizing_mode="fixed",
        align="center",
        styles={"gap": "20px", "margin-top": "16px"},
    )
    tour_start_btn = Button(label="? Take a Tour", button_type="default", width=200)

    def refresh_tour_card():
        i = tour_step
        title, desc, color = TOUR_STEPS[i]
        n = len(TOUR_STEPS)
        pct = int((i + 1) / n * 100)
        dots = "".join(
            f'<span style="display:inline-block;width:10px;height:10px;border-radius:50%;margin:0 4px;background:{"#4a90d9" if j == i else "#2a2a4a"};transition:background 0.3s;"></span>'
            for j in range(n)
        )
        tour_card_div.text = (
            f'<div style="font-family:sans-serif;text-align:center;padding:40px 40px 20px;max-width:900px;margin:0 auto;">'
            f'<div style="display:inline-block;background:#1a1a2e;border:1px solid #2a2a4a;border-radius:20px;padding:4px 14px;margin-bottom:24px;">'
            f'<span style="color:#4a90d9;font-size:11px;text-transform:uppercase;letter-spacing:0.12em;font-weight:600;">Step {i + 1} of {n}</span></div>'
            f'<h2 style="color:{color};font-size:clamp(24px,3vw,44px);font-weight:700;margin:0 0 18px;line-height:1.2;">{title}</h2>'
            f'<div style="width:60px;height:3px;background:{color};border-radius:2px;margin:0 auto 24px;"></div>'
            f'<p style="color:#bbb;font-size:clamp(14px,1.6vw,19px);line-height:1.9;margin:0 auto 32px;max-width:680px;">{desc}</p>'
            f'<div style="margin-bottom:20px;">{dots}</div>'
            f'<div style="background:#111827;border:1px solid #1e1e3a;border-radius:12px;padding:10px 20px;display:inline-block;">'
            f'<div style="background:#1e1e3a;border-radius:8px;height:4px;width:200px;overflow:hidden;">'
            f'<div style="background:{color};width:{pct}%;height:100%;border-radius:8px;transition:width 0.4s;"></div></div>'
            f'<p style="color:#555;font-size:11px;margin:6px 0 0;">{pct}% complete</p></div>'
            f"</div>"
        )
        tour_back_btn.visible = i > 0
        tour_next_btn.label = "Finish" if i == n - 1 else "Next  >"

    def tour_start_fn(n):
        nonlocal tour_step
        tour_step = 0
        refresh_tour_card()
        tabs.active = 3

    def tour_next_fn(n):
        nonlocal tour_step
        if tour_step < len(TOUR_STEPS) - 1:
            tour_step += 1
            refresh_tour_card()
        else:
            tabs.active = 0

    def tour_back_fn(n):
        nonlocal tour_step
        if tour_step > 0:
            tour_step -= 1
            refresh_tour_card()

    def tour_exit_fn(n):
        tabs.active = 0

    tour_start_btn.on_click(tour_start_fn)
    tour_next_btn.on_click(tour_next_fn)
    tour_back_btn.on_click(tour_back_fn)
    tour_exit_btn.on_click(tour_exit_fn)

    refresh_tour_card()

    tour_layout = column(
        tour_card_div,
        row(
            Spacer(sizing_mode="stretch_width"),
            tour_btn_row,
            Spacer(sizing_mode="stretch_width"),
        ),
        sizing_mode="scale_width",
        styles={"background": "#0d0d1a", "padding-top": "0"},
    )
    return tour_layout, tour_start_btn
