"""Assemble the cards the app shows: one per holding, or one for a token."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from . import risk as riskmod
from .coingecko import Cache, CoinGecko
from .config import DEMO_MINTS, MAX_HOLDINGS, MIN_VALUE_USD, SOL_MINT, USDC_MINT
from .http import JsonClient, UpstreamError


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class CardError(ValueError):
    pass


class Sources:
    def __init__(self, gecko: CoinGecko):
        self.gecko = gecko

    @classmethod
    def live(cls) -> "Sources":
        return cls(CoinGecko(JsonClient(), Cache()))


def card_for(mint: str, sources: Sources, *, amount: float = 0.0, value_usd: float = 0.0) -> dict[str, Any]:
    gecko = sources.gecko
    info = gecko.token_info(mint)
    if not info or not info.get("symbol"):
        raise CardError("CoinGecko has no token info for that mint.")
    price = gecko.token_price(mint) or (info.get("price_usd") and float(info["price_usd"])) or 0.0
    pools = gecko.token_pools(mint)
    trades: list[dict[str, Any]] = []
    for pool in pools[:2]:
        try:
            trades.extend(gecko.pool_trades(pool["address"], 100))
        except UpstreamError:
            continue
    try:
        holders = gecko.top_holders(mint, 10)
    except UpstreamError:
        holders = []
    if not amount and price:
        amount = value_usd / price if value_usd else 0.0
    if not value_usd and amount and price:
        value_usd = amount * price
    verdict = riskmod.score(info, pools, trades, holders, value_usd, amount, price)
    return {
        "mint": mint,
        "symbol": info.get("symbol", ""),
        "name": info.get("name", ""),
        "image": (info.get("image") or {}).get("large", ""),
        "price_usd": price,
        "amount": amount,
        "value_usd": value_usd,
        "liquidity_usd": sum((p.get("reserve_usd") or 0) for p in pools),
        "pools": len(pools),
        "risk": verdict,
        "sources": ["CoinGecko token info", "CoinGecko pools", "CoinGecko pool trades", "CoinGecko top holders"],
        "fetched_at": now_iso(),
    }


DEMO_VALUES = (1500.0, 700.0, 400.0, 250.0)


def demo_mints(sources: Sources) -> list[tuple[str, float]]:
    """Two majors plus the thinnest trending pools, so the cards show the whole range."""
    picks: list[tuple[str, float]] = []
    for index, mint in enumerate(DEMO_MINTS[:2]):
        picks.append((mint, DEMO_VALUES[index]))
    thin = []
    try:
        for row in sources.gecko.trending_pools():
            if row["mint"] in (SOL_MINT, USDC_MINT) or not row["mint"]:
                continue
            if (row["reserve_usd"] or 0) < 25_000:
                thin.append(row["mint"])
            if len(thin) >= 2:
                break
    except UpstreamError:
        thin = []
    for offset, mint in enumerate(thin):
        picks.append((mint, DEMO_VALUES[2 + offset] if 2 + offset < len(DEMO_VALUES) else 100.0))
    if len(picks) < 3:
        picks.append((DEMO_MINTS[-1], 250.0))
    return picks[:MAX_HOLDINGS]


def demo_wallet(sources: Sources) -> dict[str, Any]:
    cards = []
    for mint, value in demo_mints(sources):
        try:
            cards.append(card_for(mint, sources, value_usd=value))
        except (CardError, UpstreamError) as exc:
            cards.append({"mint": mint, "symbol": "?", "error": str(exc)})
    return {"address": "", "demo": True,
            "note": ("Demo positions: two majors plus the thinnest pools in CoinGecko's trending list, "
                     "so the cards can be read without connecting a wallet."),
            "holdings": cards,
            "fetched_at": now_iso()}


def wallet_cards(address: str, sources: Sources) -> dict[str, Any]:
    balances = sources.gecko.wallet_balances(address)
    holdings = []
    for row in balances:
        mint = row["mint"]
        if mint in (SOL_MINT, USDC_MINT) or row.get("native"):
            continue
        value = row.get("value_usd") or 0.0
        if value < MIN_VALUE_USD and (row.get("amount") or 0) == 0:
            continue
        holdings.append(row)
        if len(holdings) >= MAX_HOLDINGS:
            break
    cards = []
    for row in holdings:
        try:
            cards.append(card_for(row["mint"], sources, amount=row.get("amount") or 0.0,
                                  value_usd=row.get("value_usd") or 0.0))
        except (CardError, UpstreamError) as exc:
            cards.append({"mint": row["mint"], "symbol": row.get("symbol", "?"), "error": str(exc)})
    note = ""
    if not cards:
        note = ("This wallet holds no Solana token that CoinGecko can price. Connect a wallet with a long-tail "
                "position, or open the demo to read what the cards look like.")
    return {"address": address, "demo": False, "holdings": cards, "note": note,
            "holdings_seen": len(balances), "fetched_at": now_iso()}
