"""Lifeboat proxy: JSON only. The APK never holds a CoinGecko key."""
from __future__ import annotations

import os

from flask import Flask, jsonify, request

from lifeboat import BUILD_ID, __version__
from lifeboat.config import HOST, PORT
from lifeboat.engine import CardError, Sources, card_for, demo_wallet, wallet_cards
from lifeboat.http import UpstreamError
from lifeboat.solana import is_base58_address

app = Flask(__name__)
app.json.sort_keys = False
_sources: Sources | None = None


def sources() -> Sources:
    global _sources
    if _sources is None:
        _sources = Sources.live()
    return _sources


@app.get("/healthz")
def healthz():
    return jsonify({"ok": True, "version": __version__, "build": BUILD_ID})


@app.get("/api/demo")
def api_demo():
    try:
        return jsonify(demo_wallet(sources()))
    except UpstreamError as exc:
        return jsonify({"ok": False, "error": f"upstream failure: {exc}"}), 502


@app.get("/api/wallet/<address>")
def api_wallet(address: str):
    if not is_base58_address(address):
        return jsonify({"ok": False, "error": "that is not a Solana address"}), 422
    try:
        return jsonify(wallet_cards(address, sources()))
    except UpstreamError as exc:
        return jsonify({"ok": False, "error": f"upstream failure: {exc}"}), 502


@app.get("/api/token/<mint>")
def api_token(mint: str):
    if not is_base58_address(mint):
        return jsonify({"ok": False, "error": "that is not a Solana token mint"}), 422
    try:
        value = float(request.args.get("value") or 0)
        return jsonify(card_for(mint, sources(), value_usd=value))
    except CardError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 422
    except UpstreamError as exc:
        return jsonify({"ok": False, "error": f"upstream failure: {exc}"}), 502



@app.get("/")
def landing_page():
    """The human-facing page: what the app does, the live demo cards, and the install link.

    The JSON API and the APK are unchanged; this route exists so a visitor who trims the URL
    to /lifeboat/ lands on the product rather than a 404.
    """
    from flask import send_file

    return send_file(os.path.join(app.root_path, "landing.html"), mimetype="text/html")


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=os.getenv("DEBUG") == "1")
