#!/usr/bin/env python3
"""Draw results/combined_scores.png from results/comparison.csv. Needs matplotlib.

Each bar stacks a model's four task scores (0-100), each weighted 1/4. A task's score is its
accuracy x 100; for bioacoustics, its composite. Run scripts/run_grader.py first.
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
TASKS = {"epigenetics": ("Epigenetics", "#2a78d6"), "cancer_dependency": ("Cancer dependency", "#1baf7a"),
         "microbiome": ("Microbiome", "#eda100"), "bioacoustics": ("Bioacoustics", "#4a3aa7")}


def main():
    scores = {}
    with open(ROOT / "results" / "comparison.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r["subset"], r["measure"]) == ("all", "accuracy"):
                scores.setdefault(r["model"], {})[r["task"]] = float(r["value"]) * 100
            elif r["measure"] == "composite_0_100":
                scores.setdefault(r["model"], {})[r["task"]] = float(r["value"])
    total = lambda m: sum(scores[m].values()) / 4
    models = sorted(scores, key=lambda m: (len(scores[m]) == 4, total(m)))
    fig, ax = plt.subplots(figsize=(8, 0.8 * len(models) + 1.8))
    for y, m in enumerate(models):
        left = 0
        for task, (label, color) in TASKS.items():
            if task not in scores[m]:
                continue
            w = scores[m][task] / 4
            ax.barh(y, w, left=left, color=color, edgecolor="white", linewidth=2, height=0.6,
                    label=label if y == len(models) - 1 else None)
            if w >= 4:
                ax.text(left + w / 2, y, f"{w:.1f}", ha="center", va="center", color="white", fontsize=9)
            left += w
        note = f"{left:.1f}" if len(scores[m]) == 4 else "no combined score: bioacoustics not run"
        ax.text(left + 1, y, note, va="center", fontsize=10,
                fontweight="bold" if len(scores[m]) == 4 else "normal", color="#0b0b0b" if len(scores[m]) == 4 else "#52514e")
    ax.set_yticks(range(len(models)), models)
    ax.set_xlim(0, 80)
    ax.set_xlabel("Combined score (0-100): four tasks, 1/4 weight each")
    ax.set_title("Combined score by model", loc="left", fontweight="bold")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.xaxis.grid(True, color="#e1e0d9", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), fontsize=9)
    fig.savefig(ROOT / "results" / "combined_scores.png", dpi=160, bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    main()
