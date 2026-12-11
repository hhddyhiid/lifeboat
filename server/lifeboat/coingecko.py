"""CoinGecko reads used by the Lifeboat proxy."""
from __future__ import annotations

import threading
import time
from typing import Any

from .config import CACHE_TTL, COINGECKO_API_KEY, COINGECKO_BASE, SOL_MINT
from .http import JsonClient, UpstreamError


class Cache:
    def __init__(self, ttl: float = CACHE_TTL):
        self.ttl = ttl
        self._data: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str):
        with self._lock:
            hit = self._data.get(key)
            if not hit:
                return None
            stamp, value = hit
            if time.time() - stamp > self.ttl:
                self._data.pop(key, None)
                return None
            return value

    def put(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = (time.time(), value)


def _f(value: Any) -> float | None:
    try:
        return None if value in (None, "") else float(value)
    except (TypeError, ValueError):
        return None


class CoinGecko:
    def __init__(self, http: JsonClient, cache: Cache | None = None, api_key: str = ""):
        self.http = http
        self.cache = cache or Cache()
        self.api_key = api_key or COINGECKO_API_KEY

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise UpstreamError("no CoinGecko API key configured", source="coingecko")
        return {"x-cg-pro-api-key": self.api_key, "accept": "application/json"}

    def _get(self, path: str, params: dict[str, Any] | None = None, ttl: float | None = None) -> Any:
        key = f"{path}|{sorted((params or {}).items())}"
        ttl = CACHE_TTL if ttl is None else ttl
        if ttl:
            hit = self.cache.get(key)
            if hit is not None:
                return hit
        payload = self.http.get_json(f"{COINGECKO_BASE}{path}", params, headers=self._headers(),
                                     source=f"coingecko{path}")
        if ttl:
            self.cache.put(key, payload)
        return payload

    def trending_pools(self) -> list[dict[str, Any]]:
        data = self._get("/onchain/networks/solana/trending_pools", {"duration": "24h", "page": 1})
        rows = []
        for item in data.get("data", []):
            attrs = item.get("attributes", {}) or {}
            rel = item.get("relationships", {}) or {}
            rows.append({
                "mint": ((rel.get("base_token", {}).get("data") or {}).get("id", "") or "").split("_", 1)[-1],
                "name": attrs.get("name", ""),
                "reserve_usd": _f(attrs.get("reserve_in_usd")),
                "change_h24": _f((attrs.get("price_change_percentage") or {}).get("h24")),
            })
        return rows

    def ping(self) -> str:
        return self._get("/ping", ttl=0).get("gecko_says", "")

    def token_info(self, mint: str) -> dict[str, Any]:
        return (self._get(f"/onchain/networks/solana/tokens/{mint}/info").get("data", {})
                .get("attributes", {}) or {})

    def token_pools(self, mint: str) -> list[dict[str, Any]]:
        data = self._get(f"/onchain/networks/solana/tokens/{mint}/pools", {"page": 1})
        rows = []
        for item in data.get("data", []):
            attrs = item.get("attributes", {}) or {}
            rel = item.get("relationships", {}) or {}
            rows.append({
                "address": attrs.get("address", ""),
                "name": attrs.get("name", ""),
                "dex": ((rel.get("dex", {}).get("data") or {}).get("id", "") or ""),
                "base_token": ((rel.get("base_token", {}).get("data") or {}).get("id", "") or "").split("_", 1)[-1],
                "quote_token": ((rel.get("quote_token", {}).get("data") or {}).get("id", "") or "").split("_", 1)[-1],
                "reserve_usd": _f(attrs.get("reserve_in_usd")),
                "volume_h24": _f((attrs.get("volume_usd") or {}).get("h24")),
                "base_price_usd": _f(attrs.get("base_token_price_usd")),
                "base_price_native": _f(attrs.get("base_token_price_native_currency")),
                "change_h24": _f((attrs.get("price_change_percentage") or {}).get("h24")),
                "created_at": attrs.get("pool_created_at", ""),
            })
        rows.sort(key=lambda r: r["reserve_usd"] or 0, reverse=True)
        return rows

    def token_price(self, mint: str) -> float | None:
        data = self._get(f"/onchain/simple/networks/solana/token_price/{mint}")
        return _f((((data.get("data") or {}).get("attributes") or {}).get("token_prices") or {}).get(mint))

    def sol_price(self) -> float | None:
        data = self._get("/simple/price", {"ids": "solana", "vs_currencies": "usd"})
        return _f((data.get("solana") or {}).get("usd"))

    def wallet_balances(self, address: str) -> list[dict[str, Any]]:
        payload = self._get(f"/onchain/wallets/{address}/balances", {"networks": "solana"}, ttl=45)
        node = payload.get("data") or {}
        items = (node.get("attributes") or {}).get("balances") if isinstance(node, dict) else node
        rows = []
        for item in items or []:
            # The endpoint returns flat rows (address / symbol / balance / value_usd on the item
            # itself); an older shape nested a `token` object under `attributes`. Accept both.
            # The first version of this parser read only the nested shape, so every wallet came
            # back with zero priced holdings and the signed-in screen fell back to the demo.
            attrs = item.get("attributes") if isinstance(item.get("attributes"), dict) else item
            token = attrs.get("token") or {}
            rows.append({
                "mint": token.get("address") or attrs.get("address", ""),
                "symbol": token.get("symbol") or attrs.get("symbol", ""),
                "name": token.get("name") or attrs.get("name", ""),
                "image": token.get("image") or attrs.get("image_url", ""),
                "amount": _f(attrs.get("balance")),
                "value_usd": _f(attrs.get("value_usd")),
                "price_usd": _f(attrs.get("price_usd")),
                "change_h24": _f(attrs.get("h24_price_change_percentage")
                                 if attrs.get("h24_price_change_percentage") is not None
                                 else attrs.get("price_change_percentage_24h")),
                "native": attrs.get("token_type") == "native",
            })
        rows.sort(key=lambda r: r["value_usd"] or 0, reverse=True)
        return rows

    def top_holders(self, mint: str, holders: int = 10) -> list[dict[str, Any]]:
        data = self._get(f"/onchain/networks/solana/tokens/{mint}/top_holders", {"holders": holders})
        payload = data.get("data") or {}
        rows = []
        for item in (payload.get("attributes") or {}).get("holders", []) or []:
            rows.append({"address": item.get("address", ""), "label": item.get("label"),
                         "percentage": _f(item.get("percentage")), "value_usd": _f(item.get("value"))})
        return rows

    def pool_trades(self, pool: str, min_usd: int = 100) -> list[dict[str, Any]]:
        data = self._get(f"/onchain/networks/solana/pools/{pool}/trades",
                         {"trade_volume_in_usd_greater_than": min_usd})
        rows = []
        for item in data.get("data", []):
            attrs = item.get("attributes", {}) or {}
            rows.append({"kind": attrs.get("kind", ""), "volume_usd": _f(attrs.get("volume_in_usd")),
                         "trader": attrs.get("tx_from_address", "")})
        return rows
