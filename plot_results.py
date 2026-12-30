"""Draw results.png from results.csv. Needs matplotlib."""

import csv
from math import sqrt

import matplotlib.pyplot as plt

INK, MUTED, GRID, EMPTY = "#191919", "#666666", "#e4e4e4", "#ececec"
TOOLS = [("OpenAlex", "#257de0"), ("Exa", "#f47230")]
METRICS = [
    ("right_paper_in_search", "Right paper\nin search results"),
    ("right_paper", "Right paper\ncited"),
    ("citation_supports_answer", "Citation supports\nthe answer"),
]


def wilson(k, n, z=1.96):
    """95% Wilson score interval for k successes out of n."""
    centre = (k + z**2 / 2) / (n + z**2)
    half = z * sqrt(k * (n - k) / n + z**2 / 4) / (n + z**2)
    return max(0, centre - half), min(1, centre + half)


with open("results.csv", newline="") as f:
    rows = list(csv.DictReader(f))
runs = {name: [r for r in rows if r["search_tool"].startswith(name)] for name, _ in TOOLS}
questions = [r["question_id"] for r in runs[TOOLS[0][0]]]
n = len(questions)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK})
fig, (bars, grid) = plt.subplots(1, 2, figsize=(11, 4.9), width_ratios=[1, 1.15])
fig.subplots_adjust(left=0.13, right=0.985, top=0.74, bottom=0.13, wspace=0.42)

for m, (column, label) in enumerate(METRICS):
    for t, (name, colour) in enumerate(TOOLS):
        k = sum(r[column] == "yes" for r in runs[name])
        y = m + (t - 0.5) * 0.36
        low, high = wilson(k, n)
        bars.barh(y, k / n, height=0.32, color=colour, zorder=2)
        bars.plot([low, high], [y, y], color=INK, lw=1.1, zorder=3)
        bars.plot([low, high], [y, y], "|", color=INK, ms=6, zorder=3)
        bars.text(high + 0.025, y, f"{k}/{n}", va="center", fontweight="bold")
bars.set_yticks(range(len(METRICS)), [label for _, label in METRICS])
bars.set_ylim(len(METRICS) - 0.5, -0.5)
bars.set_xlim(0, 1.1)
bars.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0%", "25%", "50%", "75%", "100%"])
bars.set_xlabel("Share of questions, with 95% Wilson interval")
bars.grid(axis="x", color=GRID, lw=0.8, zorder=0)
bars.set_title("A  Score by search tool", loc="left", fontsize=11, fontweight="bold", pad=10)

for m, (column, _) in enumerate(METRICS):
    for t, (name, colour) in enumerate(TOOLS):
        y = m + (t - 0.5) * 0.4
        for x, r in enumerate(runs[name]):
            hit = r[column] == "yes"
            grid.plot(x, y, "s", ms=14, color=colour if hit else EMPTY, mec="none")
            if hit:
                grid.plot(x, y, marker="$\u2713$", ms=7, color="white", mec="none")
grid.set_yticks(range(len(METRICS)), [label for _, label in METRICS])
grid.set_ylim(len(METRICS) - 0.5, -0.5)
grid.set_xlim(-0.6, n - 0.4)
grid.set_xticks(range(n), questions, fontsize=8.5)
grid.set_title("B  Result for each question", loc="left", fontsize=11, fontweight="bold", pad=10)

for ax in (bars, grid):
    ax.tick_params(length=0)
    ax.spines[:].set_visible(False)

fig.text(0.015, 0.94, "Changing only the search tool: OpenAlex vs Exa", fontsize=15, fontweight="bold")
fig.text(0.015, 0.885, f"Qwen3.5 9B, {n} literature questions, one run per tool", color=MUTED)
handles = [plt.Rectangle((0, 0), 1, 1, color=colour) for _, colour in TOOLS]
fig.legend(handles, [name for name, _ in TOOLS], loc="upper right", bbox_to_anchor=(0.99, 0.985),
           ncols=2, frameon=False, handlelength=1, handleheight=1)
fig.savefig("results.png", dpi=200, facecolor="white")
