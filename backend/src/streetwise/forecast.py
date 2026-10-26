"""Expected reports per zone for the next 7 days, from the history.

The method is deliberately simple: the average reports per day over the last 21 complete
days, times 7. To show how far to trust it, the same method predicts last week from the
3 weeks before it, and the answer is compared with what really happened (a backtest).
"""

from statistics import mean

HISTORY_DAYS = 21
HORIZON_DAYS = 7
WINDOW_DAYS = HISTORY_DAYS + HORIZON_DAYS  # what forecast_zone needs: 4 weeks of complete days


def forecast_zone(daily: list[int]) -> dict[str, object]:
    """daily: reports per day for the last 28 complete days, oldest first."""
    if len(daily) != WINDOW_DAYS:
        raise ValueError(f"need {WINDOW_DAYS} days, got {len(daily)}")
    before_last_week, last_week = daily[:HISTORY_DAYS], daily[HISTORY_DAYS:]
    predicted = mean(before_last_week) * HORIZON_DAYS
    actual = sum(last_week)
    return {
        "expected": round(mean(daily[-HISTORY_DAYS:]) * HORIZON_DAYS, 1),
        "last_week": {"predicted": round(predicted, 1), "actual": actual, "error": round(abs(predicted - actual), 1)},
    }
