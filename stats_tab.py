"""Stats tab: global Moran's I on EB-smoothed county crash rates.

UI only. All statistics live in county_stats.py (numpy + pandas).
app.py calls build_stats_tab(...) and adds the result as one TabPanel.

The test runs on the crashes selected by the HEATMAP tab filters, using the
existing filter_df. Nothing here changes those widgets; it only reads them.
"""
import csv
import html
import io
from datetime import datetime, timezone

import numpy as np
from bokeh.models import (Button, ColumnDataSource, CustomJS, Div, HoverTool,
                          Span, TextInput)
from bokeh.layouts import column, row
from bokeh.plotting import figure

import county_stats as cs

STATS_VERSION = "phase1-1"
PERMUTATIONS = cs.DEFAULT_PERMUTATIONS
DEFAULT_SEED = cs.DEFAULT_SEED

DARK_BG, DARK_PANEL, DARK_BORDER = "#0d0d1a", "#1a1a2e", "#2a2a4a"
TEXT_DIM, TEXT_LIGHT, ACCENT = "#666666", "#e0e0e0", "#4a90d9"

# Shared, read-only across sessions (Bokeh imports this module once per process).
_COUNTY_DATA = None
_CACHE_RECON = {}   # fingerprint of the full cache -> (ct_years, summary)


def _county_data():
    global _COUNTY_DATA
    if _COUNTY_DATA is None:
        _COUNTY_DATA = cs.load_county_data()
    return _COUNTY_DATA


def _whole_cache_reconciliation(df):
    """Computed once per loaded cache (about a second), then reused."""
    key = (len(df), int(df["YEAR"].min()), int(df["YEAR"].max()), int(df["ST_CASE"].sum()))
    if key not in _CACHE_RECON:
        data = _county_data()
        base = df[["STATE", "COUNTY", "YEAR"]]
        ct_years = cs.ct_region_years(base, data)
        _CACHE_RECON.clear()
        _CACHE_RECON[key] = (ct_years, cs.reconciliation_summary(base, data, ct_years))
    return _CACHE_RECON[key]


def _years_from_label(label):
    """'2020-2024' -> [2020..2024]; '2021' -> [2021]. Mirrors the year widget format."""
    label = str(label)
    if "-" in label and len(label) == 9:
        y1, y2 = int(label[:4]), int(label[5:])
        return list(range(y1, y2 + 1))
    return [int(label)]


def _panel(text, extra=""):
    return (f'<div style="font-family:sans-serif;background:{DARK_PANEL};border:1px solid {DARK_BORDER};'
            f'border-radius:8px;padding:12px 14px;color:{TEXT_LIGHT};{extra}">{text}</div>')


def _kv(label, value, color=TEXT_LIGHT):
    return (f'<tr><td style="color:#888;font-size:11px;padding:3px 12px 3px 0;white-space:nowrap;">{label}</td>'
            f'<td style="color:{color};font-size:12px;font-weight:500;padding:3px 0;">{value}</td></tr>')


FIXED_CAVEATS = [
    "Fatal crashes only (FARS). Non-fatal crashes are not in this data.",
    "FARS records without usable coordinates, or outside the US map area, were removed when the "
    "data cache was built, so they are not counted here. Crashes with unknown hour are also excluded "
    "by the existing filters.",
    "Results depend on the county scale (modifiable areal unit problem). A different set of areas "
    "could give a different answer.",
    "This is one test among possibly many. If you try many filter combinations, some will look "
    "significant by chance (multiple testing). The counter shows how many tests you have run.",
    "Rates are per 100,000 person-years from Census estimates, smoothed with empirical Bayes so small "
    "counties do not dominate. Counties with no land neighbor are excluded.",
    "Connecticut: Census population data switched Connecticut from counties to planning regions, "
    "but FARS still reports the old county codes through 2024. Connecticut population for 2021 to "
    "2024 is therefore estimated here (state total split by 2020 county shares) and is not a Census "
    "count.",
    "Units with very few crashes (some Alaska areas, small independent cities in Virginia) give "
    "noisy rates. Smoothing reduces this but does not remove it.",
]


def build_stats_tab(df, filter_df, widgets, state_codes):
    """Return the Stats tab layout.

    df: the full crash cache (needs STATE, COUNTY, YEAR, ST_CASE).
    filter_df: the app's existing filter function.
    widgets: dict with keys year, state, drunk, ped, bike, age, hour (Heatmap widgets).
    state_codes: {int FIPS: state name}, the app's STATE_CODES.
    """
    name_to_fips = {v: f"{k:02d}" for k, v in state_codes.items()}
    fips_to_name = {f"{k:02d}": v for k, v in state_codes.items()}

    def states_label(state_fips_list):
        """['09'] -> 'Connecticut (09)'; [] -> ''."""
        return ", ".join(f"{fips_to_name.get(s, 'State')} ({s})" for s in state_fips_list)
    session = {"tests_run": 0, "refused": 0}

    header = Div(sizing_mode="stretch_width", text=(
        f'<div style="font-family:sans-serif;padding:4px 0 10px;border-bottom:1px solid #1e1e3a;">'
        f'<p style="color:{TEXT_LIGHT};font-size:16px;font-weight:600;margin:0 0 4px;">'
        f'Spatial autocorrelation: Global Moran\'s I</p>'
        f'<p style="color:#999;font-size:12px;margin:0;">Do counties with high fatal crash rates '
        f'border other high-rate counties more than chance would predict? Uses the crashes selected '
        f'by the <b>Heatmap</b> tab filters. Change the filters there, then run the test here.</p></div>'))

    if "COUNTY" not in df.columns:
        return column(header, Div(sizing_mode="stretch_width", text=_panel(
            "County data is not available in the current data cache, so the test cannot run yet. "
            "The cache needs the FARS COUNTY column (rebuild pending).", "margin-top:12px;")),
            sizing_mode="stretch_both",
            styles={"background": DARK_BG, "padding": "16px 24px", "overflow-y": "auto"})

    selection_div = Div(sizing_mode="stretch_width")
    seed_input = TextInput(title="Random seed", value=str(DEFAULT_SEED), width=140)
    seed_input.stylesheets = [f""":host .bk-input {{ background:{DARK_PANEL}; color:{TEXT_LIGHT};
        border:1px solid {DARK_BORDER}; border-radius:20px; padding:5px 12px; font-size:12px; }}
        :host label {{ color:{TEXT_DIM}; font-size:10px; text-transform:uppercase; }}"""]
    run_btn = Button(label="Run test", button_type="primary", width=140)
    dl_btn = Button(label="Download results CSV", button_type="default", width=200, disabled=True)
    counter_div = Div(width=260)
    result_div = Div(sizing_mode="stretch_width")
    caveat_div = Div(sizing_mode="stretch_width")

    # ---- Moran scatterplot ----
    pts = ColumnDataSource(dict(FIPS=[], NAME=[], rate=[], lag=[], crashes=[]))
    fit = ColumnDataSource(dict(x=[], y=[]))
    p = figure(height=420, sizing_mode="stretch_width", tools="pan,wheel_zoom,box_zoom,reset",
               title="Moran scatterplot", toolbar_location="right")
    p.background_fill_color, p.border_fill_color, p.outline_line_color = DARK_PANEL, DARK_BG, DARK_BORDER
    p.title.text_color = TEXT_LIGHT
    for ax in (p.xaxis, p.yaxis):
        ax.major_label_text_color = "#888"; ax.axis_label_text_color = "#aaa"; ax.axis_line_color = DARK_BORDER
    p.xgrid.grid_line_color = p.ygrid.grid_line_color = "#1e1e3a"
    p.xaxis.axis_label = "EB-smoothed rate (per 100,000 person-years)"
    p.yaxis.axis_label = "Spatial lag (mean of neighbors)"
    r = p.scatter("rate", "lag", source=pts, size=4, fill_color=ACCENT, fill_alpha=0.5, line_color=None)
    p.line("x", "y", source=fit, color="#ff8c00", line_width=2)
    vmean = Span(dimension="height", line_color="#555", line_dash="dashed")
    hmean = Span(dimension="width", line_color="#555", line_dash="dashed")
    p.add_layout(vmean); p.add_layout(hmean)
    p.add_tools(HoverTool(renderers=[r], tooltips=[("County", "@NAME (@FIPS)"), ("Crashes", "@crashes"),
                                                   ("Rate", "@rate{0.00}"), ("Neighbor mean", "@lag{0.00}")]))
    p.visible = False

    csv_src = ColumnDataSource(dict(csv=[""], name=["results.csv"]))
    dl_btn.js_on_click(CustomJS(args=dict(src=csv_src), code="""
        const text = src.data.csv[0];
        if (!text) { return; }
        const blob = new Blob([text], {type: "text/csv;charset=utf-8"});
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url; a.download = src.data.name[0];
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
    """))

    def filter_state():
        h0, h1 = widgets["hour"].value
        return {"year_range": widgets["year"].value, "state": widgets["state"].value,
                "drunk_driver": widgets["drunk"].value, "pedestrian": widgets["ped"].value,
                "cyclist": widgets["bike"].value, "age_group": widgets["age"].value,
                "hour_range": f"{int(h0)}-{int(h1)}"}

    def show_selection():
        fs = filter_state()
        rows = "".join(_kv(k.replace("_", " ").title(), html.escape(str(v))) for k, v in fs.items())
        selection_div.text = _panel(
            f'<p style="color:#888;font-size:10px;text-transform:uppercase;letter-spacing:0.05em;margin:0 0 6px;">'
            f'Current selection (from Heatmap filters)</p><table>{rows}</table>')

    def show_counter():
        counter_div.text = _panel(
            f'<span style="font-size:11px;color:#888;text-transform:uppercase;">Tests run this session</span>'
            f'<div style="font-size:26px;font-weight:700;color:#ffd700;">{session["tests_run"]}</div>'
            f'<span style="font-size:11px;color:#888;">Refused (too small): {session["refused"]}</span>')

    def show_caveats(summary=None):
        items = list(FIXED_CAVEATS)
        if summary is not None:
            items += cs.reconciliation_caveat_lines(summary)
        else:
            items.append("County matching details appear after the first run.")
        lis = "".join(f'<li style="margin:4px 0;">{html.escape(t)}</li>' for t in items)
        caveat_div.text = _panel(
            f'<p style="color:#ffd700;font-size:11px;text-transform:uppercase;letter-spacing:0.05em;'
            f'margin:0 0 6px;font-weight:600;">Read before interpreting</p>'
            f'<ul style="margin:0;padding-left:18px;font-size:12px;color:#bbb;line-height:1.5;">{lis}</ul>',
            "border-color:#5a4a1a;")

    def build_csv(res, fs, summary):
        buf = io.StringIO()
        wr = csv.writer(buf)
        wr.writerow(["key", "value"])
        params = [
            ("generated_utc", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
            ("site", "usaccidentheatmap.org"), ("stats_version", STATS_VERSION),
            ("test", "Global Moran's I"),
            ("statistic_I", repr(res["I"])), ("expected_I", repr(res["EI"])),
            ("z_permutation", repr(res["z_sim"])), ("p_pseudo", repr(res["p_sim"])),
            ("count_extreme", res["count_extreme"]),
            ("p_formula", "(count_extreme + 1) / (permutations + 1), one-sided in the direction of I"),
            ("permutations", res["permutations"]), ("seed", res["seed"]),
            ("rng", "numpy.random.default_rng(seed).permutation, full relabelling"),
            ("weights", res["weights"]), ("smoothing", res["smoothing"]),
            ("rate_unit", res["rate_unit"]),
            ("global_rate_per_100k", repr(res["global_rate"] * cs.RATE_SCALE)),
            ("between_county_variance", repr(res["between_variance"])),
            ("years", ";".join(map(str, res["years"]))),
            ("state_fips", res["state_fips"] or "all"),
        ]
        params += [(f"filter_{k}", v) for k, v in fs.items()]
        params += [
            ("crashes_selected", res["crashes_selected"]),
            ("crashes_assigned_to_counties", res["crashes_assigned"]),
            ("crashes_used", res["crashes_used"]),
            ("crashes_in_dropped_counties", res["crashes_in_dropped_units"]),
            ("counties_used", res["n_units"]),
            ("counties_with_at_least_one_crash", res["n_units_with_crash"]),
            ("counties_dropped", res["n_units_dropped"]),
        ]
        params += [(f"crashes_dropped_{k}", v) for k, v in sorted(res["drop_by_category"].items())]
        params += [(f"counties_dropped_{k}", ";".join(v)) for k, v in res["dropped_units"].items()]
        params += [("states_with_every_county_dropped", states_label(res["states_fully_dropped"]) or "none")]
        params += [("connecticut_excluded_years", ";".join(map(str, summary["ct_years"])) or "none"),
                   ("whole_cache_crashes_unassignable_share", f"{summary['dropped_share']:.6f}"),
                   ("whole_cache_crashes_recoded_share", f"{summary['recoded_share']:.6f}"),
                   ("tests_run_this_session", session["tests_run"]),
                   ("population_source", "Census intercensal 2000-2010, intercensal 2010-2020, Vintage 2024"),
                   ("boundary_source", "Census cb_2020_us_county_500k, queen contiguity")]
        for k, v in params:
            wr.writerow([k, v])
        wr.writerow([])
        wr.writerow(["dropped_county_FIPS", "NAME", "reason", "crashes"])
        for d in res["dropped_county_detail"]:
            wr.writerow([d["FIPS"], d["NAME"], d["reason"], d["crashes"]])
        wr.writerow([])
        wr.writerow(["FIPS", "NAME", "crashes", "person_years", "eb_rate_per_100k", "spatial_lag"])
        names = _county_data()["meta"].set_index("FIPS").NAME
        sc = res["scatter"]
        for f, c, e, rt, lg in zip(sc.FIPS, sc.crashes, sc.person_years, sc.rate, sc.lag):
            wr.writerow([f, names.get(f, ""), int(c), int(e), repr(float(rt)), repr(float(lg))])
        return buf.getvalue()

    def render_result(res, fs):
        I, EI, z, pval = res["I"], res["EI"], res["z_sim"], res["p_sim"]
        direction = ("clustered: high-rate counties tend to border high-rate counties"
                     if I > EI else "dispersed: high-rate counties tend to border low-rate counties")
        drop_lines = "".join(
            f"<li>{html.escape(cs.CATEGORIES[k][1] if k in cs.CATEGORIES else 'Outside the selected state')}: "
            f"{v:,} crashes</li>" for k, v in sorted(res["drop_by_category"].items()) if v)
        unit_lines = ""
        for reason in res["dropped_units"]:
            ds = [d for d in res["dropped_county_detail"] if d["reason"] == reason]
            items = "".join(f"<li>{html.escape(d['NAME'])} ({d['FIPS']}): {d['crashes']:,} crashes</li>" for d in ds)
            unit_lines += (f"<li>{html.escape(reason)}: {len(ds)} counties, "
                           f"{sum(d['crashes'] for d in ds):,} crashes"
                           f'<ul style="margin:2px 0 4px;padding-left:16px;">{items}</ul></li>')
        full = states_label(res["states_fully_dropped"])
        full_note = (f'<p style="color:#ffd700;font-size:12px;margin:10px 0 2px;">'
                     f'Every county in {html.escape(full)} was dropped, so '
                     f'{"this state is" if len(res["states_fully_dropped"]) == 1 else "these states are"} '
                     f'not represented in this test.</p>') if full else ""
        stats_tbl = "".join([
            _kv("Moran's I", f"{I:.4f}", "#ff8c00"),
            _kv("Expected I under no pattern", f"{EI:.5f}"),
            _kv("z (from permutations)", f"{z:.2f}"),
            _kv("Pseudo p-value", f"{pval:.4f}", "#ff4444" if pval <= 0.05 else TEXT_LIGHT),
            _kv("Permutations / seed", f"{res['permutations']} / {res['seed']}"),
            _kv("Weights", res["weights"]),
            _kv("Rate", f"{res['smoothing']}; {res['rate_unit']}"),
            _kv("Years", f"{res['years'][0]}-{res['years'][-1]}" if len(res["years"]) > 1 else str(res["years"][0])),
            _kv("Crashes selected", f"{res['crashes_selected']:,}"),
            _kv("Crashes used", f"{res['crashes_used']:,}"),
            _kv("Counties used", f"{res['n_units']:,} ({res['n_units_with_crash']:,} with at least one crash)"),
            _kv("Counties dropped", f"{res['n_units_dropped']:,}"),
            _kv("Crashes in dropped counties", f"{res['crashes_in_dropped_units']:,}"),
        ])
        floor = 1.0 / (res["permutations"] + 1)
        p_note = (f"p = {floor:.3f} is the smallest value {res['permutations']} permutations can give: "
                  f"no random relabelling was as extreme as the observed I." if res["count_extreme"] == 0 else
                  f"{res['count_extreme']} of {res['permutations']} random relabellings were at least as extreme.")
        result_div.text = _panel(
            f'<p style="color:#888;font-size:10px;text-transform:uppercase;letter-spacing:0.05em;margin:0 0 6px;">Result</p>'
            f'<p style="font-size:13px;margin:0 0 10px;">Pattern is <b>{direction}</b> '
            f'({"I above" if I > EI else "I below"} its expected value). {html.escape(p_note)}</p>'
            f'<table>{stats_tbl}</table>'
            + (f'<p style="color:#888;font-size:11px;margin:10px 0 2px;">Crashes not used</p>'
               f'<ul style="font-size:11px;color:#aaa;margin:0;padding-left:18px;">{drop_lines}</ul>' if drop_lines else "")
            + (f'<p style="color:#888;font-size:11px;margin:10px 0 2px;">Counties dropped, and why</p>'
               f'<ul style="font-size:11px;color:#aaa;margin:0;padding-left:18px;">{unit_lines}</ul>' if unit_lines else "")
            + full_note)
        sc = res["scatter"]
        names = _county_data()["meta"].set_index("FIPS").NAME
        pts.data = dict(FIPS=list(sc.FIPS), NAME=[names.get(f, "") for f in sc.FIPS],
                        rate=list(sc.rate), lag=list(sc.lag), crashes=[int(c) for c in sc.crashes])
        mx, my = float(sc.rate.mean()), float(sc.lag.mean())
        xs = np.array([sc.rate.min(), sc.rate.max()])
        fit.data = dict(x=list(xs), y=list(my + I * (xs - mx)))
        vmean.location, hmean.location = mx, my
        p.title.text = f"Moran scatterplot (slope = I = {I:.4f})"
        p.visible = True

    def refuse(msg):
        result_div.text = _panel(f'<b style="color:#ffd700;">Not run.</b> {html.escape(msg)} '
                                 f'No statistic is shown for selections this small.', "border-color:#5a4a1a;")
        p.visible = False
        dl_btn.disabled = True
        csv_src.data = dict(csv=[""], name=["results.csv"])

    def on_run():
        try:
            seed = int(seed_input.value.strip())
            if not (0 <= seed < 2 ** 32):
                raise ValueError
        except ValueError:
            refuse("The seed must be a whole number from 0 to 4294967295.")
            return
        fs = filter_state()
        ct_years, summary = _whole_cache_reconciliation(df)
        show_caveats(summary)
        h0, h1 = widgets["hour"].value
        t = filter_df(widgets["year"].value, widgets["state"].value, widgets["drunk"].value,
                      widgets["ped"].value, widgets["bike"].value, h0, h1, age_val=widgets["age"].value)
        state = widgets["state"].value
        res = cs.run_moran_test(t[["STATE", "COUNTY", "YEAR"]], _county_data(),
                                _years_from_label(widgets["year"].value), ct_years,
                                None if state == "All" else name_to_fips.get(state),
                                permutations=PERMUTATIONS, seed=seed)
        if res["refused"]:
            session["refused"] += 1
            show_counter()
            refuse(res["refused"])
            return
        session["tests_run"] += 1
        show_counter()
        render_result(res, fs)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        csv_src.data = dict(csv=[build_csv(res, fs, summary)], name=[f"fars_morans_i_{stamp}.csv"])
        dl_btn.disabled = False

    def on_filter_change(attr, old, new):
        show_selection()

    show_selection(); show_counter(); show_caveats()
    result_div.text = _panel('<span style="color:#888;">Press <b>Run test</b> to compute Moran\'s I '
                             'for the current selection.</span>')

    controls = row(seed_input, column(Div(height=18), run_btn), column(Div(height=18), dl_btn),
                   styles={"gap": "12px"})
    left = column(selection_div, controls, counter_div, caveat_div, width=420, sizing_mode="fixed",
                  styles={"gap": "12px"})
    right = column(result_div, p, sizing_mode="stretch_width", styles={"gap": "12px"})
    layout = column(header, row(left, right, sizing_mode="stretch_width", styles={"gap": "20px"}),
                    sizing_mode="stretch_both",
                    styles={"background": DARK_BG, "padding": "16px 24px", "overflow-y": "auto"})

    # Attach handlers LAST. Everything above can fail without leaving anything
    # attached to the app's Heatmap widgets. Look up every widget first, so a
    # missing key fails before the first handler is attached.
    targets = [(widgets[k], "value") for k in ("year", "state", "drunk", "ped", "bike", "age")]
    targets.append((widgets["hour"], "value_throttled"))
    run_btn.on_click(lambda: on_run())
    for widget, prop in targets:
        widget.on_change(prop, on_filter_change)
    return layout
