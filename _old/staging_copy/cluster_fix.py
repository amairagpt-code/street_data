path = "app_staging.py"
with open(path, "r") as f:
    content = f.read()

old1 = "    grid = 40"
new1 = "    grid = 16"
assert content.count(old1) == 1, "grid=40 line not found, aborting"
content = content.replace(old1, new1, 1)

old2 = "    sizes = 8 + 34 * np.sqrt(counts.to_numpy() / max_count)"
new2 = "    sizes = 12 + 60 * np.sqrt(counts.to_numpy() / max_count)"
assert content.count(old2) == 1, "sizes line not found, aborting"
content = content.replace(old2, new2, 1)

old3 = '''cluster_renderer = p1.scatter(
    x="x", y="y", size="size", marker="circle",
    fill_color="color", line_color="#0d0d1a", line_width=1,
    fill_alpha=0.85, source=s1_cluster
)'''
new3 = '''cluster_renderer = p1.scatter(
    x="x", y="y", size="size", marker="circle",
    fill_color="color", line_color=None,
    fill_alpha=0.6, source=s1_cluster
)'''
assert old3 in content, "cluster_renderer block not found, aborting"
content = content.replace(old3, new3, 1)

with open(path, "w") as f:
    f.write(content)

print("Cluster visual fixes applied successfully.")
