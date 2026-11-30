# Multicore backtesting project

This project follows the supplied paper, **Performance and Correctness of Serial and Parallel Backtesting of Trading Strategies on Multicore Systems**. It has two separate paths:

1. `model` reproduces the paper's analytical estimates from its assumed costs. These are modeled values, not measurements.
2. `benchmark` executes the moving-average crossover strategy serially and with worker processes, records measured wall time, and checks that each result agrees with the serial result.

## Requirements

- Python 3.10 or newer
- Matplotlib for the analytical plot (optional; result CSVs do not require it)

## Reproduce the paper's model

```powershell
python main.py model
```

This writes `results/analytical_results.csv`, `results/break_even.csv`, and (when Matplotlib is installed) `results/analytical_time.png`.

The model uses `T1 = N*c` and `Tp = p*o + N*c/(p*ep) + N*i`, with `c=6 ms`, `o=55 ms`, `i=0.02 ms`, and the paper's efficiencies. Break-even is the first integer N for which the modeled parallel time is no greater than serial time.

## Run real benchmark timings

```powershell
python main.py benchmark
```

This runs workloads of 10, 100, 1,000, and 10,000 backtests at 1, 2, 4, and 8 workers, then writes `results/measured_results.csv`. By default it uses deterministic synthetic price series (seed 2025), clearly labeled in the output. Synthetic prices make the run repeatable but are not the paper's NIFTY 50 historical dataset, so measured returns are illustrative.

To use historical adjusted closes, provide a wide CSV with a date column followed by one positive adjusted-close column per stock:

```powershell
python main.py benchmark --prices path\to\adjusted_closes.csv
```

The strategy enters long when the fast simple moving average is above the slow average and otherwise holds cash. The close-of-day signal is applied to the following day's return. A 0.1% cost is charged on each position change, including entry and exit. The parameter grid has 10 fast windows (5 through 50 days, in steps of 5) and 20 slow windows (50 through 240 days, in steps of 10). The 50-day/50-day pair is retained because the paper specifies the full 10-by-20 grid.

## Paper assumptions and limits

The paper does not include its historical price data or measured timings. Its model estimates speedups at 10,000 backtests of approximately 1.98x, 3.70x, and 6.34x for 2, 4, and 8 workers. The modeled memory figures in the paper (120, 300, 480, and 840 MB for 1, 2, 4, and 8 workers) are estimates only and are not reported as process memory measurements here. Actual benchmark speed depends on the machine, Python version, process startup, and data transfer costs.
