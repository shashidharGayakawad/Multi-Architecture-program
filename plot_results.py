"""Create presentation-ready plots from the generated CSV result files."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
COLORS = {1: "#34495e", 2: "#2980b9", 4: "#e67e22", 8: "#c0392b"}


def read_rows(name):
    with (RESULTS / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def save(fig, name):
    fig.tight_layout()
    fig.savefig(RESULTS / name, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(RESULTS / name)


def main():
    analytical = read_rows("analytical_results.csv")
    measured_path = RESULTS / "measured_results.csv"

    # Recreate the four results plots from the original research paper as a single
    # IEEE-friendly 2x2 figure: elapsed time, worker-count speedup, break-even,
    # and the paper's assumed memory estimates.
    fig, axs = plt.subplots(2, 2, figsize=(11, 7.4))
    ax = axs[0, 0]
    for p in (1, 2, 4, 8):
        group = [r for r in analytical if int(r["workers"]) == p]
        ax.plot([int(r["backtests"]) for r in group], [float(r["estimated_seconds"]) for r in group],
                marker="o", linewidth=1.8, color=COLORS[p], label=f"p={p}")
    ax.set(xscale="log", yscale="log", xlabel="Backtests N", ylabel="Elapsed time (s)", title="(a) Estimated execution time")
    ax.grid(True, which="both", alpha=.22)
    ax.legend(frameon=False, fontsize=8)

    ax = axs[0, 1]
    pvals = [1, 2, 4, 8]
    speedups_at_max = [float(next(r["speedup"] for r in analytical if int(r["backtests"]) == 10_000 and int(r["workers"]) == p)) for p in pvals]
    amdahl = [1 / ((1 - .9967) + .9967 / p) for p in pvals]
    ax.plot(pvals, pvals, linestyle="--", color="#777777", label="Ideal linear")
    ax.plot(pvals, amdahl, marker="s", color="#27ae60", label="Amdahl (f=0.9967)")
    ax.plot(pvals, speedups_at_max, marker="o", color="#c0392b", label="Parallel model")
    ax.set(xlabel="Workers p", ylabel="Speedup", title="(b) Speedup at 10,000 backtests", xticks=pvals)
    ax.grid(True, alpha=.22)
    ax.legend(frameon=False, fontsize=7)

    ax = axs[1, 0]
    break_even = {2: 37, 4: 50, 8: 87}
    for p in (2, 4, 8):
        group = [r for r in analytical if int(r["workers"]) == p]
        ax.plot([int(r["backtests"]) for r in group], [float(r["speedup"]) for r in group],
                marker="o", linewidth=1.8, color=COLORS[p], label=f"p={p}")
        ax.axvline(break_even[p], color=COLORS[p], linestyle=":", alpha=.45, linewidth=1)
    ax.axhline(1, color="#555555", linestyle="--", linewidth=1)
    ax.set(xscale="log", xlabel="Backtests N", ylabel="Speedup vs. serial", title="(c) Speedup and break-even")
    ax.grid(True, which="both", alpha=.22)
    ax.legend(frameon=False, fontsize=8)

    ax = axs[1, 1]
    worker_counts = [1, 2, 4, 8]
    memory_mb = [120, 300, 480, 840]
    ax.bar([str(p) for p in worker_counts], memory_mb, color=[COLORS[p] for p in worker_counts], width=.62)
    ax.set(xlabel="Workers p", ylabel="Estimated memory (MB)", title="(d) Paper's assumed memory estimates")
    ax.grid(axis="y", alpha=.22)
    save(fig, "original_paper_results.png")

    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    for p in (1, 2, 4, 8):
        group = [r for r in analytical if int(r["workers"]) == p]
        ax.plot([int(r["backtests"]) for r in group], [float(r["estimated_seconds"]) for r in group],
                marker="o", linewidth=2.2, color=COLORS[p], label=f"{p} worker" if p == 1 else f"{p} workers")
    ax.set(xscale="log", yscale="log", xlabel="Number of backtests", ylabel="Estimated elapsed time (seconds)",
           title="Analytical model: estimated execution time")
    ax.grid(True, which="both", alpha=.25)
    ax.legend(frameon=False)
    save(fig, "analytical_time.png")

    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    for p in (1, 2, 4, 8):
        group = [r for r in analytical if int(r["workers"]) == p]
        ax.plot([int(r["backtests"]) for r in group], [float(r["speedup"]) for r in group],
                marker="o", linewidth=2.2, color=COLORS[p], label=f"{p} worker" if p == 1 else f"{p} workers")
    ax.axhline(1, color="#777777", linestyle="--", linewidth=1)
    ax.set(xscale="log", xlabel="Number of backtests", ylabel="Speedup versus serial", title="Analytical model: speedup")
    ax.grid(True, which="both", alpha=.25)
    ax.legend(frameon=False)
    save(fig, "analytical_speedup.png")

    if measured_path.exists():
        measured = read_rows("measured_results.csv")
        fig, ax = plt.subplots(figsize=(8.5, 5.2))
        for p in (1, 2, 4, 8):
            group = [r for r in measured if int(r["workers"]) == p]
            ax.plot([int(r["backtests"]) for r in group], [float(r["measured_seconds"]) for r in group],
                    marker="o", linewidth=2.2, color=COLORS[p], label=f"{p} worker" if p == 1 else f"{p} workers")
        ax.set(xscale="log", yscale="log", xlabel="Number of backtests", ylabel="Measured wall time (seconds)",
               title="Measured benchmark: execution time\nDeterministic synthetic prices; this machine")
        ax.grid(True, which="both", alpha=.25)
        ax.legend(frameon=False)
        save(fig, "measured_time.png")

        fig, ax = plt.subplots(figsize=(8.5, 5.2))
        for p in (2, 4, 8):
            group = [r for r in measured if int(r["workers"]) == p]
            ax.plot([int(r["backtests"]) for r in group], [float(r["speedup_vs_serial"]) for r in group],
                    marker="o", linewidth=2.2, color=COLORS[p], label=f"{p} workers")
        ax.axhline(1, color="#333333", linestyle="--", linewidth=1.3, label="serial break-even")
        ax.set(xscale="log", xlabel="Number of backtests", ylabel="Measured speedup versus serial",
               title="Measured benchmark: parallel speedup\nDeterministic synthetic prices; this machine")
        ax.grid(True, which="both", alpha=.25)
        ax.legend(frameon=False)
        save(fig, "measured_speedup.png")

        n_max = max(int(r["backtests"]) for r in measured)
        model_max = [r for r in analytical if int(r["backtests"]) == n_max]
        measured_max = [r for r in measured if int(r["backtests"]) == n_max]
        ps = (2, 4, 8)
        fig, ax = plt.subplots(figsize=(8.5, 5.2))
        positions = range(len(ps))
        width = .36
        model_values = [float(next(r["speedup"] for r in model_max if int(r["workers"]) == p)) for p in ps]
        measured_values = [float(next(r["speedup_vs_serial"] for r in measured_max if int(r["workers"]) == p)) for p in ps]
        ax.bar([x - width/2 for x in positions], model_values, width, label="Paper analytical model", color="#2980b9")
        ax.bar([x + width/2 for x in positions], measured_values, width, label="Measured synthetic benchmark", color="#e67e22")
        ax.set_xticks(list(positions), [f"{p} workers" for p in ps])
        ax.set(ylabel="Speedup versus serial", title=f"Model and measured speedup at {n_max:,} backtests")
        ax.axhline(1, color="#555555", linestyle="--", linewidth=1)
        ax.grid(axis="y", alpha=.25)
        ax.legend(frameon=False)
        save(fig, "model_vs_measured_speedup.png")


if __name__ == "__main__":
    main()
