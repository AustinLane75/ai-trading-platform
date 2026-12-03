"""The strategy report card: one letter grade for a backtest.

Pure function of the saved results, so every past run gets a grade too. The
checks are the questions a careful trader asks of any backtest; each earns
points, and too few trades caps the grade because the result could be luck.
"""

from app.modules.backtest.schemas import BacktestResults, Segment
from app.modules.scorecard.schemas import GradeCheck, ReportCard

BANDS = [(85, "A"), (70, "B"), (55, "C"), (40, "D")]
SUMMARIES = {
    "A": "Strong on every check, including the period it never saw.",
    "B": "Solid, with a weak spot or two worth understanding.",
    "C": "Mixed. Paper trade it before trusting it.",
    "D": "Weak. Most checks failed.",
    "F": "Failing. Simply holding SPY would have been better.",
}
MIN_TRUSTED_TRADES = 10


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:+.1f}%"


def _segment(results: BacktestResults, name: str) -> Segment | None:
    return next((s for s in results.segments if s.name == name), None)


def grade(results: BacktestResults) -> ReportCard | None:
    full = _segment(results, "full")
    if full is None or full.strategy.total_return is None:
        return None
    s, b = full.strategy, full.benchmark
    bench = results.benchmark_symbol
    checks: list[GradeCheck] = []

    def add(key: str, label: str, points: int, max_points: int, detail: str) -> None:
        mark = "pass" if points == max_points else "partial" if points > 0 else "fail"
        checks.append(GradeCheck(key=key, label=label, mark=mark, points=points,
                                 max_points=max_points, detail=detail))  # fmt: skip

    # 1. Did it beat simply buying and holding the benchmark?
    if b.total_return is not None and s.total_return >= b.total_return:
        pts = 25
    elif s.total_return > 0:
        pts = 10
    else:
        pts = 0
    add("benchmark", f"Beat buying and holding {bench}", pts, 25,
        f"{_pct(s.total_return)} vs {bench} {_pct(b.total_return)}")  # fmt: skip

    # 2. Did it hold up on the last slice, which nothing was tuned on?
    test, train = _segment(results, "test"), _segment(results, "train")
    t_ret = test.strategy.total_return if test else None
    t_cagr = test.strategy.cagr if test else None
    tr_cagr = train.strategy.cagr if train else None
    if t_ret is None:
        pts, detail = 0, "No out-of-sample period"
    elif t_ret > 0 and (tr_cagr is None or tr_cagr <= 0 or (t_cagr or 0) >= 0.5 * tr_cagr):
        pts, detail = 30, f"Out-of-sample {_pct(t_ret)}, in line with earlier years"
    elif t_ret > 0:
        pts, detail = 12, f"Out-of-sample {_pct(t_ret)}, but well below earlier years"
    else:
        pts, detail = 0, f"Out-of-sample {_pct(t_ret)}: it lost money on unseen data"
    add("out_of_sample", "Held up on data it never saw", pts, 30, detail)

    # 3. Was the worst losing stretch survivable compared with the market's?
    dd, bdd = s.max_drawdown, b.max_drawdown
    if dd is None:
        pts = 0
    elif bdd is None or abs(dd) <= abs(bdd):
        pts = 15
    elif abs(dd) <= 1.5 * abs(bdd):
        pts = 7
    else:
        pts = 0
    add("drawdown", "Worst drop no deeper than the market's", pts, 15,
        f"Worst drop {_pct(dd)} vs {bench} {_pct(bdd)}")  # fmt: skip

    # 4. Return for the bumpiness of the ride.
    sharpe = s.sharpe
    pts = (
        0
        if sharpe is None
        else 15
        if sharpe >= 1
        else 10
        if sharpe >= 0.5
        else 5
        if sharpe > 0
        else 0
    )
    add("sharpe", "Smooth enough for its return", pts, 15,
        f"Sharpe {sharpe:.2f}" if sharpe is not None else "Sharpe n/a")  # fmt: skip

    # 5. Enough trades that the result isn't luck.
    n = s.trades or 0
    pts = 15 if n >= 30 else 8 if n >= MIN_TRUSTED_TRADES else 0
    add("sample", "Enough trades to trust", pts, 15, f"{n} completed trades (30+ is best)")

    score = sum(c.points for c in checks)
    letter = next((g for floor, g in BANDS if score >= floor), "F")
    summary = SUMMARIES[letter]
    if n < MIN_TRUSTED_TRADES and letter in ("A", "B"):
        letter, summary = "C", "Looks good, but too few trades to rule out luck."
    elif checks[0].mark != "pass" and letter in ("A", "B"):
        letter = "C"
        summary = f"Decent on paper, but simply holding {bench} did better. Capped at C."
    return ReportCard(grade=letter, score=score, summary=summary, checks=checks)
