path = "app_staging.py"
with open(path, "r") as f:
    content = f.read()

# 1. Remove the clustering block entirely (start/end markers, not exact-match,
#    since cluster_fix.py already changed some numbers inside it)
start_marker = 'p1 = make_map("FARS Crashes Heatmap")'
end_marker   = '        cluster_renderer.visible = True'

start_idx = content.find(start_marker)
end_idx   = content.find(end_marker)
assert start_idx != -1, "start marker not found, aborting"
assert end_idx != -1, "end marker not found, aborting"
end_idx_full = end_idx + len(end_marker)

simple_block = '''p1 = make_map("FARS Crashes Heatmap")
s1 = make_source()

info_div1 = Div(width=W, text="", styles={"background":"transparent","border":"none","min-height":"0px"})
dots_renderer = add_hover(p1, s1, info_div1)'''

content = content[:start_idx] + simple_block + content[end_idx_full:]

# 2. Revert update1's render_map(t) call back to direct dot rendering
old4 = "    render_map(t)\n    style_map = {\"Dark (Default)\": 0, \"Satellite\": 1, \"Street Map\": 2}"
new4 = "    s1.data = to_source(t, limit=(sel_state1.value == \"All\"))\n    style_map = {\"Dark (Default)\": 0, \"Satellite\": 1, \"Street Map\": 2}"
assert old4 in content, "render_map(t) call not found, aborting"
content = content.replace(old4, new4, 1)

# 3. Remove the pan/zoom re-render handlers
old5 = '''hour_slider1.on_change("value_throttled", update1)

def on_range_change(attr, old, new):
    t = filter_df(sel_year1.value, sel_state1.value, sel_drunk1.value,
                  sel_ped1.value, sel_bike1.value, *hour_slider1.value,
                  age_val=sel_age1.value)
    render_map(t)

p1.x_range.on_change("start", on_range_change)
p1.x_range.on_change("end", on_range_change)
p1.y_range.on_change("start", on_range_change)
p1.y_range.on_change("end", on_range_change)'''
new5 = 'hour_slider1.on_change("value_throttled", update1)'
assert old5 in content, "range-change handlers not found, aborting"
content = content.replace(old5, new5, 1)

# 4. Remove DOT_LIMIT cap entirely
old6 = "DOT_LIMIT = 15000\nDETAIL_ZOOM_THRESHOLD = 800000  # meters; below this span, render individual dots instead of clusters"
new6 = "DOT_LIMIT = 10_000_000  # effectively unlimited, per explicit request to show every point"
assert old6 in content, "DOT_LIMIT block not found, aborting"
content = content.replace(old6, new6, 1)

# 5. Switch to WebGL rendering for better performance with large point counts
old7 = '''    p = figure(
        x_axis_type="mercator", y_axis_type="mercator",
        x_range=(USA_X_MIN, USA_X_MAX), y_range=(USA_Y_MIN, USA_Y_MAX),
        sizing_mode="stretch_both",
        tools="pan,wheel_zoom,box_zoom,reset", active_scroll="wheel_zoom"
    )'''
new7 = '''    p = figure(
        x_axis_type="mercator", y_axis_type="mercator",
        x_range=(USA_X_MIN, USA_X_MAX), y_range=(USA_Y_MIN, USA_Y_MAX),
        sizing_mode="stretch_both",
        tools="pan,wheel_zoom,box_zoom,reset", active_scroll="wheel_zoom",
        output_backend="webgl"
    )'''
assert old7 in content, "figure() call not found, aborting"
content = content.replace(old7, new7, 1)

with open(path, "w") as f:
    f.write(content)

print("Reverted clustering and removed DOT_LIMIT successfully.")
