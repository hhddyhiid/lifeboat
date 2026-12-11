"""Lifeboat proxy: the CoinGecko reads the Android app is not allowed to make itself.

The APK carries no CoinGecko key. It calls this service, which holds the key server-side,
caches aggressively (Analyst limits are finite) and returns a compact risk card per token.
"""
from __future__ import annotations

__version__ = "0.3.0"
BUILD_ID = "0.3.0-2026-12-12"
