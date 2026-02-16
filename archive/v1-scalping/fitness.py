from strategy_engine import run_backtest
import numpy as np


PERIODS = [
    ("2024-10-01", "2025-06-30"),  # Train
    ("2025-07-01", "2026-12-31")   # Validation reciente
]


def evaluate_strategy(params):

    yearly_scores = []

    for start, end in PERIODS:

        result = run_backtest(params, start, end)

        if result is None:
            return 0

        # Filtros duros
        if result["profit_factor"] <= 1:
            return 0

        if result["max_drawdown"] >= 0.35:
            return 0

        if result["trades"] < 120:
            return 0

        if result["max_drawdown"] == 0:
            return 0

        score = result["return_pct"] / result["max_drawdown"]
        yearly_scores.append(score)

    fitness = np.mean(yearly_scores)

    if fitness <= 0:
        return 0

    return fitness
