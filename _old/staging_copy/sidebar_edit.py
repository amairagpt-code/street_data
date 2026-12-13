path = "app_staging.py"
with open(path, "r") as f:
    content = f.read()

old_divider = '''def divider(width=200):
    return Div(width=width, text='<div style="border-top:1px solid #1e1e3a;margin:8px 0;"></div>')'''

new_divider = old_divider + '''

def section_label(text):
    return Div(width=200, text=f'<p style="color:{TEXT_DIM};font-size:10px;font-family:sans-serif;text-transform:uppercase;letter-spacing:0.08em;margin:14px 0 6px;font-weight:600;">{text}</p>')'''

assert old_divider in content, "divider() block not found, aborting"
content = content.replace(old_divider, new_divider, 1)

old_sidebar = '''sidebar1 = column(
    minimal_css, sidebar_title, tour_start_btn,
    legend_div, divider(),
    address_input, crash_div, stats_div,
    Div(width=W, text='<p style="color:#555;font-size:10px;font-family:sans-serif;text-transform:uppercase;letter-spacing:0.05em;margin:10px 0 4px;">Click a dot to inspect</p>'),
    info_div1, divider(),
    Div(text='<p style="color:#555;font-size:11px;font-family:sans-serif;text-transform:uppercase;letter-spacing:0.05em;margin:10px 0 8px;font-weight:bold;">Filters</p>'),
    sel_year1, sel_state1, sel_drunk1, sel_ped1, sel_bike1, sel_age1, sel_norm1, hour_slider1,
    width=220, sizing_mode="fixed",
    styles={"background":DARK_BG,"padding":"16px 14px","overflow-y":"auto","height":"100vh","border-right":"1px solid #1e1e3a","box-sizing":"border-box"}
)'''

new_sidebar = '''primary_filters = column(
    section_label("Location & Time"),
    sel_year1, sel_state1,
    styles={"background":"#15152a","border-radius":"10px","padding":"10px 12px 4px","margin-bottom":"6px","border":"1px solid #262646"}
)

crash_type_filters = column(
    section_label("Crash Type"),
    sel_drunk1, sel_ped1, sel_bike1,
)

demo_display_filters = column(
    section_label("Demographics"),
    sel_age1,
    section_label("Display"),
    sel_norm1, hour_slider1,
)

sidebar1 = column(
    minimal_css, sidebar_title, tour_start_btn,
    legend_div, divider(),
    address_input, crash_div, stats_div,
    Div(width=W, text='<p style="color:#555;font-size:10px;font-family:sans-serif;text-transform:uppercase;letter-spacing:0.05em;margin:10px 0 4px;">Click a dot to inspect</p>'),
    info_div1, divider(),
    primary_filters, crash_type_filters, demo_display_filters,
    width=220, sizing_mode="fixed",
    styles={"background":DARK_BG,"padding":"16px 14px","overflow-y":"auto","height":"100vh","border-right":"1px solid #1e1e3a","box-sizing":"border-box"}
)'''

assert old_sidebar in content, "sidebar1 block not found, aborting"
content = content.replace(old_sidebar, new_sidebar, 1)

with open(path, "w") as f:
    f.write(content)

print("Edit applied successfully.")
