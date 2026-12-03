"""AI features: draft a strategy from plain English, explain a decision.

Rules that hold here:
- The AI only proposes. A draft is validated by the same schema as a hand-made
  strategy and is never saved, activated or traded by this module.
- Every call is logged with its token counts and counts toward a daily limit.
"""

import json
import logging
import uuid
from datetime import datetime, time
from zoneinfo import ZoneInfo

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.ai.client import AIClient, AIError
from app.modules.ai.models import AIRequest
from app.modules.ai.schemas import (
    AIExplanation,
    AIStatus,
    AIStrategyProposal,
    Explanation,
    StrategyDraft,
)
from app.modules.execution.models import Decision
from app.modules.strategies.models import StrategyVersion
from app.modules.strategies.schemas import StrategyConfig

log = logging.getLogger(__name__)

MARKET_TZ = ZoneInfo("America/New_York")


class DailyLimitError(Exception):
    pass


class NotFoundError(Exception):
    pass


def _field_guide() -> str:
    """Every setting with its meaning and allowed range, taken from the real schema
    so the instructions can't drift from what the app accepts."""
    schema = StrategyConfig.model_json_schema()["properties"]
    lines = []
    for name, spec in schema.items():
        if name == "template":
            continue
        bounds = []
        for key, word in (("minimum", ">="), ("exclusiveMinimum", ">"), ("maximum", "<=")):
            if key in spec:
                bounds.append(f"{word} {spec[key]}")
        default = spec.get("default")
        lines.append(
            f"- {name} ({spec.get('type')}, default {default}"
            f"{', ' + ' and '.join(bounds) if bounds else ''}): {spec.get('description', '')}"
        )
    return "\n".join(lines)


BUILDER_INSTRUCTIONS = f"""You configure a stock trading strategy for a paper-trading app.

The app has exactly one strategy template, "Trend pullback", for long-only swing
trades in US stocks and ETFs on daily bars:
- Buy when the close is above the slow moving average, the fast average is above
  the slow average, RSI is below rsi_entry_max, and (if required) the MACD
  histogram is rising, and (if min_down_days > 0) the dip included that many
  lower closes in a row. Orders go in at the next day's open.
- Sell when RSI rises above rsi_exit, when enabled exit rules fire, or after
  max_holding_days. A stop-loss sits at entry minus stop_atr_multiple x ATR(14).
- Shares are sized so hitting the stop loses about risk_per_trade_pct of equity.
- The strategy scans the symbols on the user's watchlist. There is no sector or
  industry filter in the settings: if the user names a sector, theme or specific
  tickers (for example "tech stocks"), tell them in "reasoning" to put those
  symbols on their watchlist, and do not list it as unsupported.

Settings (stay inside every range):
{_field_guide()}
Also: sma_fast must be less than sma_slow, and rsi_entry_max less than rsi_exit.

Translate the user's description into these settings. Start from the defaults
and change only what the description justifies. If the user asks for anything
this template cannot do (short selling, options, crypto, leverage or margin,
intraday trading, news or earnings signals, specific profit promises, other
indicators), list it under "unsupported" and do not pretend to provide it.
Never promise or predict returns. The user will backtest before trading."""


EXPLAIN_INSTRUCTIONS = """You explain one decision made by an automated paper-trading
strategy to a beginner investor. Use plain English, no jargon without a short
definition, and only the facts provided. Say what the strategy saw, what it
decided, and, if the risk engine blocked the order, which limit stopped it and
why that limit exists. Do not give advice, predict prices or suggest trades."""


def _start_of_today() -> datetime:
    today = datetime.now(MARKET_TZ).date()
    return datetime.combine(today, time.min, MARKET_TZ)


def used_today(db: Session, user_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(AIRequest)
            .where(AIRequest.user_id == user_id, AIRequest.created_at >= _start_of_today())
        )
        or 0
    )


def status(db: Session, user_id: uuid.UUID) -> AIStatus:
    settings = get_settings()
    return AIStatus(
        configured=settings.openai_configured,
        model=settings.openai_model,
        used_today=used_today(db, user_id),
        daily_limit=settings.ai_daily_request_limit,
    )


def _call(db: Session, ai: AIClient, user_id: uuid.UUID, kind: str, *args):  # noqa: ANN202
    """Check the daily limit, make one call, and log it whether it worked or not."""
    if used_today(db, user_id) >= get_settings().ai_daily_request_limit:
        raise DailyLimitError
    try:
        answer, usage = ai.structured(*args)
    except AIError:
        db.add(AIRequest(user_id=user_id, kind=kind, model=ai.model, status="error"))
        db.commit()
        raise
    db.add(
        AIRequest(
            user_id=user_id,
            kind=kind,
            model=usage.model,
            status="ok",
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
        )
    )
    db.commit()
    return answer


def draft_strategy(db: Session, ai: AIClient, user_id: uuid.UUID, prompt: str) -> StrategyDraft:
    """Ask for settings, validate them, and ask once more with the errors if needed."""
    request = f"User's description:\n{prompt}"
    for attempt in range(2):
        proposal: AIStrategyProposal = _call(
            db, ai, user_id, "strategy_draft", BUILDER_INSTRUCTIONS, request,
            AIStrategyProposal, 2000,
        )  # fmt: skip
        try:
            config = StrategyConfig.model_validate(proposal.settings.model_dump())
        except ValidationError as exc:
            problems = "; ".join(e["msg"] for e in exc.errors())
            log.info("AI draft failed validation (attempt %d): %s", attempt + 1, problems)
            request = (
                f"User's description:\n{prompt}\n\nYour previous settings were rejected: "
                f"{problems}. Return settings inside every allowed range."
            )
            continue
        return StrategyDraft(
            name=proposal.name.strip()[:80] or "AI strategy",
            summary=proposal.summary,
            reasoning=proposal.reasoning,
            unsupported=proposal.unsupported,
            config=config,
            model=ai.model,
        )
    raise AIError("The AI's settings were outside the allowed ranges twice. Try rewording.")


def explain_decision(
    db: Session, ai: AIClient, user_id: uuid.UUID, decision_id: uuid.UUID
) -> Explanation:
    """Plain-English explanation of one decision. Saved, so asking again is free."""
    d = db.scalar(select(Decision).where(Decision.id == decision_id, Decision.user_id == user_id))
    if d is None:
        raise NotFoundError
    if d.explanation:
        return Explanation(**d.explanation)
    version = db.get(StrategyVersion, d.strategy_version_id)
    facts = {
        "symbol": d.symbol,
        "action": d.action,
        "bar_date": d.as_of.isoformat(),
        "close": float(d.price),
        "signal_reasons": d.reasons,
        "indicators": d.indicators,
        "status": d.status,
        "shares": d.qty,
        "risk_engine_reasons": d.risk_reasons,
        "strategy_settings": version.config if version else None,
    }
    answer: AIExplanation = _call(
        db, ai, user_id, "explain_decision", EXPLAIN_INSTRUCTIONS,
        json.dumps(facts, default=str), AIExplanation, 700,
    )  # fmt: skip
    result = Explanation(summary=answer.summary, points=answer.points[:4], model=ai.model)
    d.explanation = result.model_dump()
    db.commit()
    return result
