"""Risk card: six signals, one 0–100 Exit Risk, and what an exit would actually pay.

Every number here is Lifeboat's own calculation over CoinGecko's rows; the app says so.
"""
from __future__ import annotations

import math
from typing import Any

FEE_DEFAULT = 0.003


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _live_authority(value: Any) -> bool:
    """CoinGecko reports an absent authority as null, "no" or an empty string."""
    if value is None:
        return False
    text = str(value).strip().lower()
    return text not in ("", "no", "none", "null", "false", "0")


def authority_risk(info: dict[str, Any]) -> dict[str, Any]:
    mint_auth = info.get("mint_authority")
    freeze_auth = info.get("freeze_authority")
    live = [name for name, value in (("mint", mint_auth), ("freeze", freeze_auth)) if _live_authority(value)]
    danger = 0.0 if not live else (1.0 if len(live) == 2 else 0.55)
    detail = ("No mint or freeze authority: supply cannot be inflated and transfers cannot be frozen."
              if not live else f"A live {' and '.join(live)} authority exists, so the issuer can still change this token.")
    return {"key": "authority", "label": "Mint & freeze authority", "danger": danger,
            "level": "ok" if not live else ("warn" if len(live) == 1 else "bad"), "detail": detail,
            "value": ", ".join(live) or "none"}


def concentration_risk(info: dict[str, Any], holders: list[dict[str, Any]]) -> dict[str, Any]:
    pct = None
    holders_info = info.get("holders") or {}
    distribution = holders_info.get("distribution_percentage") or {}
    if isinstance(distribution, dict):
        pct = distribution.get("top_10")
    try:
        pct = float(pct) if pct is not None else None
    except (TypeError, ValueError):
        pct = None
    if pct is None and holders:
        pct = sum((h["percentage"] or 0) for h in holders[:10])
    if pct is None:
        return {"key": "holders", "label": "Top-10 holders", "danger": 0.4, "level": "unknown",
                "detail": "CoinGecko returned no holder distribution for this token.", "value": "unknown"}
    danger = _clamp((pct - 25) / 45)
    level = "ok" if pct < 40 else ("warn" if pct < 60 else "bad")
    return {"key": "holders", "label": "Top-10 holders", "danger": danger, "level": level,
            "detail": f"The ten largest accounts hold {pct:.1f}% of supply.", "value": f"{pct:.1f}%"}


def liquidity_risk(pools: list[dict[str, Any]]) -> dict[str, Any]:
    total = sum((p.get("reserve_usd") or 0) for p in pools)
    if total <= 0:
        return {"key": "liquidity", "label": "Pool liquidity", "danger": 1.0, "level": "bad",
                "detail": "CoinGecko lists no live pool with reserves for this token.", "value": "$0"}
    danger = (1.0 if total < 10_000 else 0.8 if total < 25_000 else 0.5 if total < 100_000
              else 0.25 if total < 500_000 else 0.0)
    level = "ok" if total >= 500_000 else ("warn" if total >= 25_000 else "bad")
    return {"key": "liquidity", "label": "Pool liquidity", "danger": danger, "level": level,
            "detail": f"{len(pools)} pools hold ${total:,.0f} between them.", "value": f"${total:,.0f}"}


def pressure_risk(trades: list[dict[str, Any]]) -> dict[str, Any]:
    buys = sum((t["volume_usd"] or 0) for t in trades if t["kind"] == "buy")
    sells = sum((t["volume_usd"] or 0) for t in trades if t["kind"] == "sell")
    total = buys + sells
    if total <= 0:
        return {"key": "pressure", "label": "Recent sell pressure", "danger": 0.3, "level": "unknown",
                "detail": "No trades above the size floor in the last window.", "value": "unknown"}
    net = (sells - buys) / total
    danger = _clamp((net - 0.1) / 0.35) if net > 0.1 else 0.0
    level = "ok" if net <= 0.1 else ("warn" if net <= 0.3 else "bad")
    return {"key": "pressure", "label": "Recent sell pressure", "danger": danger, "level": level,
            "detail": f"Of ${total:,.0f} traded in the window, sells were {(sells / total) * 100:.0f}%.",
            "value": f"{(sells / total) * 100:.0f}% sells"}


def volatility_risk(pools: list[dict[str, Any]]) -> dict[str, Any]:
    changes = [p["change_h24"] for p in pools if p.get("change_h24") is not None]
    if not changes:
        return {"key": "volatility", "label": "24h move", "danger": 0.3, "level": "unknown",
                "detail": "CoinGecko returned no 24h change for these pools.", "value": "unknown"}
    change = max(changes, key=abs)
    danger = _clamp((abs(change) - 15) / 45)
    level = "ok" if abs(change) < 20 else ("warn" if abs(change) < 50 else "bad")
    return {"key": "volatility", "label": "24h move", "danger": danger, "level": level,
            "detail": f"The token moved {change:+.1f}% in 24 hours.", "value": f"{change:+.1f}%"}


def exit_plan(pools: list[dict[str, Any]], token_amount: float, price_usd: float,
              max_slip: float = 0.03) -> dict[str, Any]:
    """How much of a position the pools would absorb inside a 3% average-price floor.

    Each pool is a constant-product curve anchored at its own price and given the dollar
    depth CoinGecko reports, halved across its two sides. Selling walks the pools cheapest
    first; the answer is the largest size whose average price stays above the floor.
    """
    live = [p for p in pools if (p.get("reserve_usd") or 0) > 0 and price_usd > 0]
    if not live or token_amount <= 0 or price_usd <= 0:
        return {"absorbed_pct": 0.0, "absorbed_usd": 0.0, "absorbed_tokens": 0.0, "slip": max_slip,
                "detail": "No pool with usable depth to exit through."}
    curves = []
    for pool in sorted(live, key=lambda p: (p.get("base_price_usd") or price_usd)):
        depth = pool["reserve_usd"] or 0.0
        quote_usd = depth / 2
        base_tokens = quote_usd / price_usd
        if base_tokens > 0:
            curves.append((base_tokens, quote_usd))
    price_floor = price_usd * (1 - max_slip)

    def proceeds(size: float) -> float:
        """Sell `size` tokens across the curves at the same marginal price, then price it."""
        if size <= 0 or not curves:
            return 0.0
        fee = FEE_DEFAULT

        def fill(lam: float) -> float:
            return sum(max(0.0, (math.sqrt((1 - fee) * q * b / lam) - b) / (1 - fee))
                       for b, q in curves)

        high = max((1 - fee) * q / b for b, q in curves)
        low = high * 1e-9
        for _ in range(120):
            mid = math.sqrt(low * high)
            if fill(mid) < size:
                high = mid
            else:
                low = mid
        lam = math.sqrt(low * high)
        out = 0.0
        for b, q in curves:
            sell = max(0.0, (math.sqrt((1 - fee) * q * b / lam) - b) / (1 - fee))
            effective = sell * (1 - fee)
            out += q * effective / (b + effective)
        return out

    if proceeds(token_amount) / token_amount >= price_floor:
        absorbed = token_amount
    else:
        low, high = 0.0, token_amount
        for _ in range(60):
            mid = (low + high) / 2
            if proceeds(mid) / mid >= price_floor:
                low = mid
            else:
                high = mid
        absorbed = low
    pct = absorbed / token_amount if token_amount else 0.0
    return {"absorbed_pct": pct, "absorbed_usd": absorbed * price_usd, "absorbed_tokens": absorbed,
            "slip": max_slip,
            "detail": (f"Inside a {max_slip * 100:.0f}% price floor the pools would absorb about "
                       f"{pct * 100:.0f}% of this position (${absorbed * price_usd:,.0f} of "
                       f"${token_amount * price_usd:,.0f}).")}


def score(info: dict[str, Any], pools: list[dict[str, Any]], trades: list[dict[str, Any]],
          holders: list[dict[str, Any]], position_usd: float, token_amount: float,
          price_usd: float) -> dict[str, Any]:
    factors = [authority_risk(info), concentration_risk(info, holders), liquidity_risk(pools),
               pressure_risk(trades), volatility_risk(pools)]
    plan = exit_plan(pools, token_amount, price_usd)
    exit_danger = _clamp(1.0 - (plan["absorbed_pct"] / 0.8)) if position_usd > 0 else 0.2
    factors.insert(3, {"key": "exit", "label": "Exit capacity", "danger": exit_danger,
                       "level": "ok" if plan["absorbed_pct"] >= 0.8 else ("warn" if plan["absorbed_pct"] >= 0.4 else "bad"),
                       "detail": plan["detail"], "value": f"{plan['absorbed_pct'] * 100:.0f}% absorbable"})
    weights = {"authority": 0.20, "holders": 0.20, "liquidity": 0.20, "exit": 0.20,
               "pressure": 0.10, "volatility": 0.10}
    score_value = 0.0
    total = 0.0
    for factor in factors:
        weight = weights.get(factor["key"], 0.1)
        score_value += factor["danger"] * weight
        total += weight
    score_value = (score_value / total) * 100 if total else 0
    label, level = ("calm", "ok") if score_value < 25 else (("watch", "warn") if score_value < 55 else ("danger", "bad"))
    return {"score": round(score_value, 1), "label": label, "level": level,
            "factors": factors, "exit": plan}
