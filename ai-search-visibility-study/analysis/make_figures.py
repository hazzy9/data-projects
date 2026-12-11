"""Compute question-level rates, bootstrap confidence intervals and the README figures.

Reads data/geo.db (where results are stored) and writes:
    results/question_rates.csv  #mention and recommendation rate per question and platform
    results/bootstrap_confidence_intervals.csv #mean rate and 95% CI per platform (overall and by segment)
    figures/rates_by_platform.png
    figures/question_grid.png
Code to run: python analysis/make_figures.py
"""
import os
import sqlite3

import matplotlib.pyplot as plt
import pandas as pd

from bootstrap_confidence_intervals import bootstrap_mean_ci

DB = "data/geo.db"
PLATFORMS = {"chatgpt": ("ChatGPT", "#257de0"), "gemini": ("Gemini", "#f47230")}
SEGMENTS = {"core": [f"U{i:02d}" for i in list(range(1, 13)) + [19, 20]],
            "baby": ["U13", "U14", "U15"], "men": ["U16", "U17", "U18"]}
LABELS = {  # short English glosses of the Korean questions (data/queries.csv)
    "U01": "Moisturiser recommendation", "U02": "Moisturiser for winter",
    "U03": "Dry skin, non-greasy cream", "U04": "Oily-dehydrated skin, winter cream",
    "U05": "Hydrating vs moisturising cream", "U06": "Body lotion for winter",
    "U07": "Flaky legs after showering", "U08": "Long-lasting body lotion",
    "U09": "Gentle family body lotion", "U10": "Body lotion at Olive Young",
    "U11": "Lotion for face and body", "U12": "Body lotion vs body cream",
    "U19": "Moisturiser for atopic skin", "U20": "Skin-barrier cream",
    "U13": "Baby's chapped cheeks", "U14": "Lotion from newborn",
    "U15": "Baby lotion vs cream", "U16": "Men, tight skin after shaving",
    "U17": "Men's all-in-one lotion", "U18": "Gift for boyfriend, dry skin",
}

QUERY = """
SELECT r.platform, r.query_id, r.run_id,
       COALESCE(MAX(l.brand_id = 'B01'), 0) AS mentioned,
       COALESCE(MAX(l.brand_id = 'B01' AND l.rec_code IN ('direct', 'type_example')), 0) AS recommended
FROM runs r LEFT JOIN labels l ON r.run_id = l.run_id
WHERE r.status = 'ok' AND r.query_id LIKE 'U%'
GROUP BY r.run_id
"""

os.makedirs("results", exist_ok=True)
os.makedirs("figures", exist_ok=True)
runs = pd.read_sql(QUERY, sqlite3.connect(DB))
segment_of = {q: s for s, qs in SEGMENTS.items() for q in qs}
runs["segment"] = runs["query_id"].map(segment_of)
q = (runs.groupby(["platform", "segment", "query_id"])
         .agg(runs=("run_id", "count"), mention_runs=("mentioned", "sum"),
              recommendation_runs=("recommended", "sum"))
         .reset_index())
q["mention_rate"] = q["mention_runs"] / q["runs"]
q["recommendation_rate"] = q["recommendation_runs"] / q["runs"]
q.to_csv("results/question_rates.csv", index=False)

# Bootstrap over questions, overall and by segment (seeds fixed for reproducibility)
rows = []
groups = [(p, "overall", g) for p, g in q.groupby("platform")] + \
         [(p, s, g) for (p, s), g in q.groupby(["platform", "segment"])]
for i, (platform, segment, g) in enumerate(groups):
    m = bootstrap_mean_ci(g["mention_rate"], seed=42 + i)
    r = bootstrap_mean_ci(g["recommendation_rate"], seed=10_042 + i)
    rows.append({"platform": platform, "segment": segment, "questions": len(g),
                 **{f"mention_{k}_pct": round(100 * v, 1) for k, v in zip(["mean", "ci_low", "ci_high"], m)},
                 **{f"recommendation_{k}_pct": round(100 * v, 1) for k, v in zip(["mean", "ci_low", "ci_high"], r)}})
ci = pd.DataFrame(rows)
ci.to_csv("results/bootstrap_confidence_intervals.csv", index=False)
print(ci.to_string(index=False))

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#999999", "text.color": "#191919",
                     "xtick.color": "#666666", "ytick.color": "#666666"})

# Figure 1: overall rates by platform with 95% CIs
fig, ax = plt.subplots(figsize=(7.5, 3.3))
overall = ci[ci["segment"] == "overall"].set_index("platform")
for j, (metric, name) in enumerate([("mention", "Mentioned"), ("recommendation", "Recommended")]):
    for k, (p, (label, colour)) in enumerate(PLATFORMS.items()):
        row = overall.loc[p]
        y = j + (k - 0.5) * 0.36
        mean, lo, hi = row[f"{metric}_mean_pct"], row[f"{metric}_ci_low_pct"], row[f"{metric}_ci_high_pct"]
        ax.plot([lo, hi], [y, y], color=colour, lw=2, solid_capstyle="round")
        ax.plot(mean, y, "o", color=colour, ms=8, mec="white", mew=2, label=label if j == 0 else None)
        ax.text(hi + 2, y, f"{mean:.1f}%  ({lo:.1f}–{hi:.1f})", va="center", fontsize=9, color="#191919")
ax.set_yticks([0, 1], ["Mentioned", "Recommended"])
ax.set_ylim(1.5, -0.5)
ax.set_xlim(0, 118)
ax.set_xticks(range(0, 101, 20))
ax.spines["bottom"].set_bounds(0, 100)
ax.set_xlabel("Share of answers to the 20 unbranded questions (%), with 95% bootstrap CI")
ax.grid(axis="x", color="#e6e6e6", lw=0.8)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.2)
fig.tight_layout(rect=(0, 0, 1, 0.92))
fig.suptitle("Illiyoon mention and recommendation rates by platform", x=0.02, ha="left", fontsize=11)
fig.savefig("figures/rates_by_platform.png", dpi=200)

# Figure 2: runs (out of 3) that mentioned Illiyoon, per question and platform
order = [qid for s in SEGMENTS for qid in SEGMENTS[s]]
grid = q.pivot(index="query_id", columns="platform", values="mention_runs").loc[order, list(PLATFORMS)]
total = q.pivot(index="query_id", columns="platform", values="runs").loc[order, list(PLATFORMS)]
shades = ["#f2f2f2", "#b6d5f8", "#519ced", "#1b64be"]  # 0, 1, 2, 3 runs
fig, ax = plt.subplots(figsize=(5.6, 7.6))
for r, qid in enumerate(order):
    for c, p in enumerate(PLATFORMS):
        n = int(grid.loc[qid, p])
        ax.add_patch(plt.Rectangle((c + 0.04, r + 0.06), 0.92, 0.88, color=shades[min(n, 3)]))
        ax.text(c + 0.5, r + 0.5, f"{n}/{int(total.loc[qid, p])}", ha="center", va="center",
                fontsize=9, color="white" if n >= 2 else "#191919")
start = 0
for name, qids in [("Core", SEGMENTS["core"]), ("Baby", SEGMENTS["baby"]), ("Men", SEGMENTS["men"])]:
    ax.text(2.08, start + len(qids) / 2, name, va="center", fontsize=9, color="#666666")
    if start:
        ax.plot([0, 2], [start, start], color="#666666", lw=1)
    start += len(qids)
ax.set_xlim(0, 2)
ax.set_ylim(len(order), 0)
ax.set_xticks([0.5, 1.5], [v[0] for v in PLATFORMS.values()])
ax.xaxis.tick_top()
ax.set_yticks([i + 0.5 for i in range(len(order))], [f"{qid}  {LABELS[qid]}" for qid in order])
ax.tick_params(length=0)
for side in ["left", "bottom", "top"]:
    ax.spines[side].set_visible(False)
fig.tight_layout(rect=(0, 0, 1, 0.95))
fig.suptitle("Runs (of 3) in which Illiyoon was mentioned", x=0.02, ha="left", fontsize=11)
fig.savefig("figures/question_grid.png", dpi=200)
print("Saved figures/rates_by_platform.png and figures/question_grid.png")
