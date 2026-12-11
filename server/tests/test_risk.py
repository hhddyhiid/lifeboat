"""The risk card's own math: every claim the app makes is pinned here."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lifeboat import risk  # noqa: E402
from lifeboat.solana import is_base58_address  # noqa: E402

BONK = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"


def pool(reserve=500_000.0, price=1e-6, quote="So11111111111111111111111111111111111111112", change=2.0):
    return {"address": "p", "name": "pool", "dex": "orca", "quote_token": quote,
            "reserve_usd": reserve, "base_price_usd": price, "base_price_native": price / 50,
            "change_h24": change, "volume_h24": reserve * 0.2}


def test_authority_reads_coin_geckos_no_as_absent():
    assert risk.authority_risk({"mint_authority": "no", "freeze_authority": "no"})["level"] == "ok"
    assert risk.authority_risk({"mint_authority": None, "freeze_authority": None})["level"] == "ok"
    one = risk.authority_risk({"mint_authority": "9xQ", "freeze_authority": "no"})
    assert one["level"] == "warn" and one["danger"] == pytest.approx(0.55)
    both = risk.authority_risk({"mint_authority": "9xQ", "freeze_authority": "9xQ"})
    assert both["level"] == "bad" and both["danger"] == 1.0


def test_concentration_survives_a_string_percentage():
    info = {"holders": {"distribution_percentage": {"top_10": "40.5"}}}
    factor = risk.concentration_risk(info, [])
    assert factor["value"] == "40.5%"
    assert factor["level"] == "warn"


def test_concentration_falls_back_to_the_holder_rows():
    holders = [{"percentage": 5.0} for _ in range(10)]
    factor = risk.concentration_risk({}, holders)
    assert factor["value"] == "50.0%"
    assert factor["level"] == "warn"


def test_concentration_unknown_is_not_zero():
    factor = risk.concentration_risk({}, [])
    assert factor["level"] == "unknown"
    assert factor["danger"] == 0.4


def test_liquidity_bands():
    assert risk.liquidity_risk([pool(1_000_000)])["level"] == "ok"
    assert risk.liquidity_risk([pool(60_000)])["level"] == "warn"
    assert risk.liquidity_risk([pool(5_000)])["level"] == "bad"
    assert risk.liquidity_risk([])["danger"] == 1.0


def test_pressure_reads_sell_share():
    trades = [{"kind": "sell", "volume_usd": 80.0}, {"kind": "buy", "volume_usd": 20.0}]
    factor = risk.pressure_risk(trades)
    assert "80%" in factor["value"]
    assert factor["level"] == "bad"
    calm = risk.pressure_risk([{"kind": "buy", "volume_usd": 90.0}, {"kind": "sell", "volume_usd": 10.0}])
    assert calm["level"] == "ok"


def test_exit_absorbs_a_small_position_whole():
    plan = risk.exit_plan([pool(500_000, 1e-6)], 100_000.0, 1e-6)
    assert plan["absorbed_pct"] == pytest.approx(1.0)
    assert plan["absorbed_usd"] == pytest.approx(0.1, abs=0.01)


def test_exit_shrinks_as_the_position_grows():
    small = risk.exit_plan([pool(50_000, 1e-6)], 1_000_000.0, 1e-6)
    large = risk.exit_plan([pool(50_000, 1e-6)], 40_000_000_000.0, 1e-6)
    assert small["absorbed_pct"] > large["absorbed_pct"]
    assert large["absorbed_pct"] < 0.5


def test_exit_uses_every_pool_not_just_the_cheapest():
    one = risk.exit_plan([pool(50_000, 1e-6)], 100_000_000.0, 1e-6)
    two = risk.exit_plan([pool(50_000, 1e-6), pool(50_000, 1e-6)], 100_000_000.0, 1e-6)
    assert two["absorbed_pct"] >= one["absorbed_pct"]


def test_score_reports_its_factors_and_label():
    info = {"mint_authority": "9xQ", "freeze_authority": "9xQ",
            "holders": {"distribution_percentage": {"top_10": 70}}}
    verdict = risk.score(info, [pool(5_000, 1e-6, change=-80.0)], [], [], 500.0, 1.0, 1e-6)
    assert verdict["label"] == "danger"
    assert len(verdict["factors"]) == 6
    assert all(0 <= factor["danger"] <= 1 for factor in verdict["factors"])
    assert any(factor["key"] == "exit" for factor in verdict["factors"])


def test_score_is_low_for_a_deep_clean_token():
    info = {"mint_authority": "no", "freeze_authority": "no",
            "holders": {"distribution_percentage": {"top_10": 20}}}
    verdict = risk.score(info, [pool(2_000_000, 1e-6)], [], [], 200.0, 1.0, 1e-6)
    assert verdict["label"] == "calm"


def test_address_check():
    assert is_base58_address(BONK)
    assert not is_base58_address("0OIl")
    assert not is_base58_address("")
    assert not is_base58_address("x" * 31)
