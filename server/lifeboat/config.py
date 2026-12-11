"""Configuration, environment only."""
from __future__ import annotations

import os

COINGECKO_BASE = os.getenv("COINGECKO_BASE", "https://pro-api.coingecko.com/api/v3").rstrip("/")
COINGECKO_API_KEY = os.getenv("COINGECKO_API_KEY", "").strip()
SOLANA_RPCS = tuple(u.strip() for u in os.getenv("SOLANA_RPCS", "https://api.mainnet-beta.solana.com").split(",") if u.strip())
HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "15"))
CACHE_TTL = float(os.getenv("CACHE_TTL", "60"))
MAX_HOLDINGS = max(1, min(12, int(os.getenv("MAX_HOLDINGS", "6"))))
MIN_VALUE_USD = float(os.getenv("MIN_VALUE_USD", "1"))
PORT = int(os.getenv("PORT", "8813"))
HOST = os.getenv("HOST", "127.0.0.1")

SOL_MINT = "So11111111111111111111111111111111111111112"
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
DEMO_MINTS = tuple(m.strip() for m in os.getenv(
    "DEMO_MINTS",
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263,EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm,"
    "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN").split(",") if m.strip())
