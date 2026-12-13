path = "app_staging.py"
with open(path, "r") as f:
    content = f.read()

# 1. Add zoom threshold constant
old1 = "DOT_LIMIT = 15000"
new1 = "DOT_LIMIT = 15000\nDETAIL_ZOOM_THRESHOLD = 800000  # meters; below this span, render individual dots instead of clusters"
assert content.count(old1) == 1, "DOT_LIMIT anchor not found or not unique, aborting"
content = content.replace(old1, new1, 1)

# 2. Make add_hover return its dot renderer so we can toggle visibility
old2 = '''    source.selected.js_on_change("indices", tap_cb)
    p.add_tools(TapTool(renderers=[pts]))'''
new2 = '''    source.selected.js_on_change("indices", tap_cb)
    p.add_tools(TapTool(renderers=[pts]))
    return pts'''
assert old2 in content, "add_hover ending anchor not found, aborting"
content = content.replace(old2, new2, 1)

# 3. Set up cluster source, renderer, click-to-zoom, and clustering/render functions
old3 = '''p1 = make_map("FARS Crashes Heatmap")
s1 = make_source()

info_div1 = Div(width=W, text="", styles={"background":"transparent","border":"none","min-height":"0px"})
add_hover(p1, s1, info_div1)'''

new3 = '''p1 = make_map("FARS Crashes Heatmap")
s1 = make_source()

info_div1 = Div(width=W, text="", styles={"background":"transparent","border":"none","min-height":"0px"})
dots_renderer = add_hover(p1, s1, info_div1)

DETAIL_ZOOM_THRESHOLD_HALF = DETAIL_ZOOM_THRESHOLD / 2

s1_cluster = ColumnDataSource(data=dict(x=[], y=[], size=[], color=[], count=[]))
cluster_renderer = p1.scatter(
    x="x", y="y", size="size", marker="circle",
    fill_color="color", line_color="#0d0d1a", line_width=1,
    fill_alpha=0.85, source=s1_cluster
)
cluster_renderer.visible = False
p1.add_tools(TapTool(renderers=[cluster_renderer]))

def cluster_click_cb(attr, old, new):
    idx = s1_cluster.selected.indices
    if not idx:
        return
    i = idx[0]
    cx = s1_cluster.data["x"][i]
    cy = s1_cluster.data["y"][i]
    p1.x_range.update(start=cx - DETAIL_ZOOM_THRESHOLD_HALF, end=cx + DETAIL_ZOOM_THRESHOLD_HALF)
    p1.y_range.update(start=cy - DETAIL_ZOOM_THRESHOLD_HALF, end=cy + DETAIL_ZOOM_THRESHOLD_HALF)
    s1_cluster.selected.indices = []

s1_cluster.selected.on_change("indices", cluster_click_cb)

def compute_clusters(t):
    if len(t) == 0:
        return dict(x=[], y=[], size=[], color=[], count=[])
    grid = 40
    xs = t["x"].to_numpy()
    ys = t["y"].to_numpy()
    x_bins = np.clip(((xs - USA_X_MIN) / (USA_X_MAX - USA_X_MIN) * grid).astype(int), 0, grid - 1)
    y_bins = np.clip(((ys - USA_Y_MIN) / (USA_Y_MAX - USA_Y_MIN) * grid).astype(int), 0, grid - 1)
    bin_id = x_bins * grid + y_bins

    drunk = (t["DRUNK_DR"].to_numpy() > 0)
    bike  = (t["PBICYC"].to_numpy() > 0)
    ped   = (t["PEDS"].to_numpy() > 0)
    cat = np.full(len(t), 3)
    cat[ped]   = 2
    cat[bike]  = 1
    cat[drunk] = 0
    color_lookup = ["#ff4444", "#00d4ff", "#ffd700", "#ff8c00"]

    tmp = pd.DataFrame({"bin": bin_id, "x": xs, "y": ys, "cat": cat})
    grouped = tmp.groupby("bin")
    counts = grouped.size()
    centers = grouped[["x", "y"]].mean()
    dominant = grouped["cat"].agg(lambda s: s.value_counts().idxmax())

    max_count = counts.max()
    sizes = 8 + 34 * np.sqrt(counts.to_numpy() / max_count)

    return dict(
        x=centers["x"].tolist(),
        y=centers["y"].tolist(),
        size=sizes.tolist(),
        color=[color_lookup[d] for d in dominant.to_numpy()],
        count=counts.to_numpy().tolist(),
    )

def render_map(t):
    span = p1.x_range.end - p1.x_range.start
    if span <= DETAIL_ZOOM_THRESHOLD:
        s1.data = to_source(t, limit=(sel_state1.value == "All"))
        s1_cluster.data = dict(x=[], y=[], size=[], color=[], count=[])
        dots_renderer.visible = True
        cluster_renderer.visible = False
    else:
        s1_cluster.data = compute_clusters(t)
        s1.data = to_source(t.iloc[0:0], limit=False)
        dots_renderer.visible = False
        cluster_renderer.visible = True'''

assert old3 in content, "p1/s1/add_hover setup block not found, aborting"
content = content.replace(old3, new3, 1)

# 4. Swap update1's direct dot-rendering line for a call to render_map
old4 = '''    s1.data = to_source(t, limit=(sel_state1.value == "All"))
    style_map = {"Dark (Default)": 0, "Satellite": 1, "Street Map": 2}'''
new4 = '''    render_map(t)
    style_map = {"Dark (Default)": 0, "Satellite": 1, "Street Map": 2}'''
assert old4 in content, "update1 dot-rendering line not found, aborting"
content = content.replace(old4, new4, 1)

# 5. Wire up pan/zoom to trigger re-rendering
old5 = 'hour_slider1.on_change("value_throttled", update1)'
new5 = '''hour_slider1.on_change("value_throttled", update1)

def on_range_change(attr, old, new):
    t = filter_df(sel_year1.value, sel_state1.value, sel_drunk1.value,
                  sel_ped1.value, sel_bike1.value, *hour_slider1.value,
                  age_val=sel_age1.value)
    render_map(t)

p1.x_range.on_change("start", on_range_change)
p1.x_range.on_change("end", on_range_change)
p1.y_range.on_change("start", on_range_change)
p1.y_range.on_change("end", on_range_change)'''
assert content.count(old5) == 1, "hour_slider1.on_change anchor not found or not unique, aborting"
content = content.replace(old5, new5, 1)

with open(path, "w") as f:
    f.write(content)

print("All 5 edits applied successfully.")
