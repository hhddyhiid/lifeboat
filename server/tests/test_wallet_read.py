"""The wallet read: the endpoint's shape, and what the app does when it returns nothing.

These tests exist because the first version of the parser read a nested `attributes.token`
shape that the live endpoint no longer returns, so every wallet came back with zero priced
holdings and the signed-in screen quietly fell back to the demo book. A wallet read that
returns nothing is indistinguishable from a wallet that holds nothing unless the parser is
pinned against the real payload.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lifeboat.coingecko import CoinGecko  # noqa: E402

# One real row from /onchain/wallets/{address}/balances?networks=solana, trimmed to the
# fields the parser reads. SOL is the native token and must not become a card.
FLAT_PAYLOAD = {
    "data": {
        "id": "wallet",
        "type": "wallet",
        "attributes": {
            "balances": [
                {"network": "solana", "address": "11111111111111111111111111111111", "token_type": "native",
                 "name": "Solana", "symbol": "SOL", "decimals": 9, "balance": "4.352677086766167",
                 "price_usd": "56.43", "value_usd": "245.62", "h24_price_change_percentage": "-4.60"},
                {"network": "solana", "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
                 "token_type": "token", "name": "Bonk", "symbol": "Bonk", "decimals": 5,
                 "balance": "1500000", "price_usd": "0.0000184", "value_usd": "27.60",
                 "h24_price_change_percentage": "3.10"},
            ]
        },
    }
}


class _Stub(CoinGecko):
    def __init__(self, payload):      # no key, no network
        self.payload = payload

    def _get(self, path, params=None, ttl=None):
        return self.payload


def test_flat_balances_are_read():
    rows = _Stub(FLAT_PAYLOAD).wallet_balances("any")
    assert [r["mint"] for r in rows] == ["11111111111111111111111111111111",
                                         "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"]
    bonk = rows[1]
    assert bonk["symbol"] == "Bonk"
    assert bonk["amount"] == 1_500_000.0
    assert bonk["value_usd"] == 27.60
    assert bonk["native"] is False
    assert rows[0]["native"] is True


def test_an_empty_wallet_is_empty_not_an_error():
    rows = _Stub({"data": {"attributes": {"balances": []}}}).wallet_balances("any")
    assert rows == []
