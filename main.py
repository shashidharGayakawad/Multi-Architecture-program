"""Reproduce the analytical backtesting model and optionally run real timings."""
from __future__ import annotations

import argparse
import csv
import math
import multiprocessing as mp
import random
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "results"
N_VALUES = (10, 100, 1_000, 10_000)
WORKERS = (1, 2, 4, 8)
CORE_SECONDS = 0.006
STARTUP_SECONDS = 0.055
DISPATCH_SECONDS = 0.00002
EFFICIENCY = {2: 1.00, 4: 0.95, 8: 0.85}
FAST_WINDOWS = tuple(range(5, 51, 5))
SLOW_WINDOWS = tuple(range(50, 241, 10))
NUM_STOCKS = 50
NUM_DAYS = 2_470
TRANSACTION_COST = 0.001
_PRICES: tuple[tuple[float, ...], ...] = ()


def model_time(n: int, workers: int) -> float:
    if workers == 1:
        return n * CORE_SECONDS
    return workers * STARTUP_SECONDS + n * CORE_SECONDS / (workers * EFFICIENCY[workers]) + n * DISPATCH_SECONDS


def model_rows() -> list[dict[str, object]]:
    rows = []
    for n in N_VALUES:
        serial = model_time(n, 1)
        for workers in WORKERS:
            elapsed = model_time(n, workers)
            rows.append({
                "backtests": n, "mode": "serial" if workers == 1 else "parallel", "workers": workers,
                "estimated_seconds": round(elapsed, 6), "speedup": round(serial / elapsed, 6),
                "efficiency": round(serial / elapsed / workers, 6),
                "backtests_per_second": round(n / elapsed, 3),
            })
    return rows


def break_even(workers: int) -> int:
    # Solve: p*o + N*c/(p*eff) + N*i = N*c.
    slope = CORE_SECONDS - CORE_SECONDS / (workers * EFFICIENCY[workers]) - DISPATCH_SECONDS
    return math.ceil(workers * STARTUP_SECONDS / slope)


def synthetic_prices() -> tuple[tuple[float, ...], ...]:
    """Deterministic geometric random walks; illustrative data, not historical prices."""
    rng = random.Random(2025)
    stocks = []
    for stock in range(NUM_STOCKS):
        price = 100.0 + stock
        series = [price]
        drift = 0.00015 + stock * 0.000001
        for _ in range(NUM_DAYS - 1):
            price *= math.exp(drift + rng.gauss(0, 0.012))
            series.append(price)
        stocks.append(tuple(series))
    return tuple(stocks)


def load_prices(path: Path) -> tuple[tuple[float, ...], ...]:
    """Read wide CSV: first column Date, followed by one adjusted-close column per stock."""
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        columns = [[] for _ in header[1:]]
        for row in reader:
            if not row:
                continue
            for i, value in enumerate(row[1:]):
                columns[i].append(float(value))
    if not columns or not columns[0]:
        raise ValueError("Price CSV must have Date plus at least one stock column and data rows")
    lengths = {len(column) for column in columns}
    if len(lengths) != 1 or any(price <= 0 for column in columns for price in column):
        raise ValueError("Price columns must have equal lengths and positive prices")
    return tuple(tuple(column) for column in columns)


def backtest(prices: tuple[float, ...], fast: int, slow: int) -> float:
    """Return cumulative strategy return, using close-t signal on return t+1."""
    prefix = [0.0]
    for price in prices:
        prefix.append(prefix[-1] + price)
    position = 0
    equity = 1.0
    for day in range(slow - 1, len(prices) - 1):
        fast_avg = (prefix[day + 1] - prefix[day + 1 - fast]) / fast
        slow_avg = (prefix[day + 1] - prefix[day + 1 - slow]) / slow
        next_position = int(fast_avg > slow_avg)
        if next_position != position:
            equity *= 1.0 - TRANSACTION_COST
        equity *= 1.0 + next_position * (prices[day + 1] / prices[day] - 1.0)
        position = next_position
    return equity - 1.0


def init_worker(prices: tuple[tuple[float, ...], ...]) -> None:
    global _PRICES
    _PRICES = prices


def run_task(task: tuple[int, int, int]) -> tuple[int, int, int, float]:
    stock, fast, slow = task
    return stock, fast, slow, backtest(_PRICES[stock], fast, slow)


def tasks_for(n: int, stock_count: int) -> list[tuple[int, int, int]]:
    universe = [(stock, fast, slow) for stock in range(stock_count)
                for fast in FAST_WINDOWS for slow in SLOW_WINDOWS]
    return [universe[i % len(universe)] for i in range(n)]


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_model_outputs() -> None:
    rows = model_rows()
    write_csv(OUTPUT / "analytical_results.csv", rows)
    break_rows = [{"workers": p, "break_even_backtests": break_even(p)} for p in (2, 4, 8)]
    write_csv(OUTPUT / "break_even.csv", break_rows)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 5))
        for p in WORKERS:
            subset = [r for r in rows if r["workers"] == p]
            ax.plot([r["backtests"] for r in subset], [r["estimated_seconds"] for r in subset], marker="o", label=f"p={p}")
        ax.set(xscale="log", yscale="log", xlabel="Number of backtests N", ylabel="Estimated elapsed time (s)", title="Analytical execution-time model")
        ax.grid(True, which="both", alpha=.25)
        ax.legend()
        fig.tight_layout()
        fig.savefig(OUTPUT / "analytical_time.png", dpi=160)
        plt.close(fig)
    except ImportError:
        print("matplotlib not installed; skipped plot (CSV files were written).")
    print(f"Wrote analytical estimates to {OUTPUT}")
    print("Break-even workloads:", ", ".join(f"{p} workers: {break_even(p)}" for p in (2, 4, 8)))


def benchmark(args: argparse.Namespace) -> None:
    prices = load_prices(args.prices) if args.prices else synthetic_prices()
    stock_count = len(prices)
    # The paper's 50-stock workload is 10,000 tasks. Use all 50 stocks when available.
    rows = []
    reference: dict[tuple[int, int, int], float] = {}
    for n in N_VALUES:
        tasks = tasks_for(n, stock_count)
        serial_elapsed = 0.0
        for workers in WORKERS:
            start = time.perf_counter()
            if workers == 1:
                init_worker(prices)
                results = [run_task(task) for task in tasks]
            else:
                with mp.Pool(workers, initializer=init_worker, initargs=(prices,)) as pool:
                    results = pool.map(run_task, tasks, chunksize=max(1, n // (workers * 8)))
            elapsed = time.perf_counter() - start
            if workers == 1:
                serial_elapsed = elapsed
            values = {(s, f, sl): value for s, f, sl, value in results}
            if workers == 1:
                reference = values
            else:
                matching = all(math.isclose(reference[key], value, rel_tol=1e-12, abs_tol=1e-12) for key, value in values.items())
                if not matching:
                    raise RuntimeError(f"Serial/parallel result mismatch at N={n}, workers={workers}")
            rows.append({"backtests": n, "workers": workers, "measured_seconds": round(elapsed, 6),
                         "speedup_vs_serial": "" if workers == 1 else round(serial_elapsed / elapsed, 6),
                         "correctness_matches_serial": True, "dataset": "user_csv" if args.prices else "synthetic_seed_2025"})
        print(f"Completed N={n}")
    write_csv(OUTPUT / "measured_results.csv", rows)
    print(f"Wrote measured timings to {OUTPUT / 'measured_results.csv'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("model", "benchmark"), nargs="?", default="model")
    parser.add_argument("--prices", type=Path, help="wide CSV: Date,stock1,stock2,... adjusted closes")
    args = parser.parse_args()
    if args.command == "model":
        write_model_outputs()
    else:
        benchmark(args)


if __name__ == "__main__":
    mp.freeze_support()
    main()
