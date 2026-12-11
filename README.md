# Lifeboat

**The exit risk of the long tail, in your pocket.**

Lifeboat is a native Android app for Seeker and any Android phone. Connect a Solana wallet and every long-tail token you
hold gets a card: an **Exit Risk** from 0 to 100, the six signals behind it, and the number a wallet never shows — **how
much of this position the covered SOL pools would absorb in the model**, inside a 3 % price floor on the modelled average output.

- **Landing page (install link, live cards, screenshots)** → https://check.amerb.com/lifeboat/
- **APK (install this)** → https://check.amerb.com/lifeboat/lifeboat.apk (8.8 MB, Android 8.0+ / minSdk 26, arm64 + x86_64) — **v0.4.0**
- **Demo video (2 min 13 s)** → https://check.amerb.com/lifeboat/demo.mp4 — recorded before v0.4.0: it shows the
  wallet flow and the demo book, not the address field. The wallet read it depends on is described under *How the
  CoinGecko API is used*, and the screenshots below are from the current build.
- **The proxy the app talks to** → https://check.amerb.com/lifeboat/api/demo
- Repo layout: the Android app in `app/`, the proxy that serves it in `server/`.

| Watchlist | One token, with receipts | Signed in through the wallet adapter |
|---|---|---|
| ![Home](docs/screenshots/home.png) | ![Detail](docs/screenshots/detail.png) | ![Signed in](docs/screenshots/signed-in.png) |

The wallet prompt itself (`docs/screenshots/wallet.png`) is the demo wallet's SIWS sheet; the line "Verification failed"
on it is that wallet app's own dApp-registry check for an unlisted origin, not the signature — the signed screen on the
right is the result the app shows.

---

## Why a phone app

A wallet screen multiplies your balance by the last traded price. It cannot tell you that the token's only pool holds
$4,000, that the top ten wallets own 60 % of supply, that the mint can still be inflated tomorrow, or that your position
is five times the depth of the market you would have to sell into. Those are the numbers that decide whether a long-tail
holding is an asset or a number on a screen.

That question is asked in the hand, usually at a bad moment. Lifeboat answers it there: one card per token, one tap for
the evidence, and a wallet connection that proves the account is yours without moving anything.

## What the app does

- **Watchlist** — the tokens this wallet holds, by value, each with its Exit Risk badge, the share of the position that
  is sellable inside 3 %, and the token's price. Without a wallet it opens on a **demo book**: two majors plus the two
  thinnest pools in CoinGecko's trending list, so the whole range is visible before connecting anything.
- **Watch any address** — a field on the watchlist takes a Solana address and shows *that* address's positions, read-only
  and with nothing signed. It is how the demo shows a real position without a funded demo wallet: every card on that
  screen belongs to the address, not to the demo book.
- **An empty wallet says so** — a signed-in wallet with nothing CoinGecko can price gets the message *No CoinGecko-priced
  holdings found for this address* and a separate button for the demo book; the demo is never swapped in under a label
  that reads as the user's own wallet.
- **Token detail** — the score with the six signals that produced it, each with its value and one plain sentence:
  mint & freeze authority, top-10 holder share, pool liquidity, exit capacity, recent sell pressure, 24h move.
- **Exit panel** — “if you sold right now”: the share of the position the covered SOL pools absorb in the model inside a
  3 % floor on the modelled average output, in percent and dollars, next to the position and the liquidity it would be
  sold into. The panel says what it is: a constant-product model at a 0.30 % fee, not an executable quote.
- **Wallet flow** — one tap connects through the **Solana Mobile Wallet Adapter** and signs a message. No transaction is
  built, no token moves, no approval is granted; the app shows the address the wallet returned.
- **Honesty on the surface** — every card says where its numbers came from, the score is labelled as Lifeboat's own
  calculation, and the footer carries the CoinGecko and GeckoTerminal attribution.

## How the CoinGecko API is used

The app never calls CoinGecko. It calls our proxy (`server/`), which holds the Analyst key server-side — **no key is in
the APK**, which is a hard requirement of this track and a rule of the hackathon.

| Endpoint | What the proxy does with it |
|---|---|
| `/onchain/networks/solana/tokens/{mint}/info` | Name, symbol, logo, price, GT score, mint and freeze authority, holder distribution — the top of every card |
| `/onchain/networks/solana/tokens/{mint}/pools` | Every pool's reserve, 24h volume and price change — pool liquidity, and the depth the exit estimate is built on |
| `/onchain/networks/solana/pools/{pool}/trades?trade_volume_in_usd_greater_than=100` | Recent trades in the token's two busiest pools — the sell-pressure signal |
| `/onchain/networks/solana/tokens/{mint}/top_holders?holders=10` | The ten largest accounts — holder concentration |
| `/onchain/simple/networks/solana/token_price/{mint}` and `/simple/price` | The token and SOL prices |
| `/onchain/wallets/{address}/balances?networks=solana` | The holdings the watchlist is built from, already priced |
| `/onchain/networks/solana/trending_pools` | Picks the thin tokens the demo book shows |

Caching is per mint (60 s) because the app re-reads while you scroll, and the proxy returns a compact card, not the raw
payloads: the phone gets what it draws.

## How Solana Mobile is used

The app is built on the official Solana Mobile template (`kotlin-compose-minimal`, generated with
`npx solana-mobile@latest create lifeboat --template kotlin-compose-minimal`) and extends it with the
**Mobile Wallet Adapter** client library (`com.solanamobile:mobile-wallet-adapter-clientlib-ktx:2.2.1`):

- `MobileWalletAdapter.transact(sender, SignInWithSolana.Payload(domain, statement))` — one association that authorises
  the app and signs a Sign-In-With-Solana message. The wallet shows the app's identity, the domain and the exact
  statement being signed.
- The account returned by the association is base58-encoded in the app (`Base58.kt`) and used to fetch that wallet's
  holdings from the proxy; starting from the wallet is what makes the cards this user's, not a generic list.
- `ActivityResultSender` is created in `onCreate`, before the activity is STARTED — registering an activity result later
  throws `IllegalStateException`, which is a real crash this build hit and fixed.
- Verified end to end on an Android 11 emulator with Solana Mobile's Fake Wallet: connect → SIGN IN WITH SOLANA → the app
  shows “Signed a message with this wallet (no transaction, no funds moved)” and the returned address. No production wallet
  has been exercised on a physical device for this entry, so the README does not claim Phantom, Solflare or Backpack work;
  they speak the same adapter, and that is a fact about the standard, not a test this project ran.

Nothing is signed except that message. There is no `signAndSendTransactions`, no transfer, no approve.

## Run it

**The proxy** (needed by the app):

```bash
cd server
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # COINGECKO_API_KEY=your Analyst key
python3 app.py            # http://127.0.0.1:8813
python3 -m pytest -q      # 14 tests, no network
```

**The app**:

```bash
./gradlew :app:assembleDebug          # or assembleRelease with keystore.properties
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

`app/src/main/java/com/lifeboat/Api.kt` holds the proxy URL (`BASE`) — point it at your own deployment if you run the
proxy elsewhere. The APK published above talks to https://check.amerb.com/lifeboat.

`keystore.properties` (not committed) holds the release keystore; the repo ships no signing material.

## What changed in v0.4.0 (and the bug behind it)

The wallet endpoint's payload is flat — `address`, `symbol`, `balance`, `value_usd` and
`h24_price_change_percentage` sit on each row — and the first parser read a nested
`attributes.token` shape. The result was that **every** wallet came back with zero priced
holdings, and the app fell back to the demo book, which is why the recorded demo ends on demo
cards. `server/lifeboat/coingecko.py` now reads the flat shape (and still accepts the nested one),
skips the native SOL row, and `server/tests/test_wallet_read.py` pins both shapes so it cannot
regress silently. On a real wallet the API now returns its actual positions (e.g. a 6-card
watchlist for a public address that holds TRUMP, WIF, BONK, PENGU and POPCAT).

v0.4.0 also adds the read-only **watch any address** field and the honest empty-wallet message.

## The risk model, in the open

Each signal maps to a 0–1 danger, weighted, and printed on the card with the number that produced it:

| Signal | Weight | How it is scored |
|---|---|---|
| Mint & freeze authority | 0.20 | both live 1.0, one live 0.55, neither 0.0 (CoinGecko's `"no"` is read as absent) |
| Top-10 holder share | 0.20 | 0 at 25 %, 1.0 at 70 % |
| Pool liquidity | 0.20 | 1.0 under $10k, 0.8 under $25k, 0.5 under $100k, 0.25 under $500k, 0 above |
| Exit capacity | 0.20 | 1.0 when the position cannot be sold inside a 3 % floor at all, 0 above 80 % absorbable |
| Recent sell pressure | 0.10 | 0 until 10 % of window volume is net selling, 1.0 at 45 % |
| 24h move | 0.10 | 0 under 15 %, 1.0 at 60 % |

The exit estimate sells the position across every SOL pool at the same marginal price (constant product, 30 bps fee),
starting from each pool's own price and the dollar depth CoinGecko reports, and bisects for the largest size whose
average price stays inside the floor.

**What it is not:** not a prediction, not a route, not financial advice, and not a substitute for reading the mint. A
wallet is an address. A score of 7 on a deep token means the market is deep today, not that the token is good.

## Attribution

Market and pool data provided by [CoinGecko](https://www.coingecko.com/en/api) ·
On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com/) ·
Wallet connection through Solana Mobile's Mobile Wallet Adapter.

Exit Risk, the exit estimate and every label in the app are Lifeboat's own calculations, not CoinGecko fields.

Built for the CoinGecko × Superteam **Long Tail** hackathon, Seeker Mobile Apps track, 1–15 December 2026. New work,
started 11 December 2026, on the official Solana Mobile Kotlin template.

## Layout

```
app/src/main/java/com/lifeboat/
  MainActivity.kt        the three screens (watchlist, token, wallet) in Compose
  MainViewModel.kt       state, loading, connect, demo fallback
  Api.kt                 the proxy client: JSON in, data classes out
  Wallet.kt              Mobile Wallet Adapter flow + Base58
server/
  app.py                 Flask JSON API: /api/demo, /api/wallet/<address>, /api/token/<mint>, and "/" (the landing page)
  landing.html           the page at https://check.amerb.com/lifeboat/
  lifeboat/risk.py       the six signals, the score, the exit estimate (pure, tested)
  lifeboat/engine.py     assemble a card from CoinGecko reads
  lifeboat/coingecko.py  the endpoints above, with a 60 s cache
tests/                   the risk model's own tests (server/tests/test_risk.py)
ops/demo.py              records the demo on an emulator and narrates it
```
