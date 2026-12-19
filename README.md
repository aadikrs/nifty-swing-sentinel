# Nifty Swing Sentinel

Manual-only NSE cash-market swing scanner. No auto-orders, no leverage, no F&O. ₹0/month, no credit card.

```
GitHub Actions cron (4:15 PM IST, Mon-Fri)
  -> scanner/scan.py (yfinance -> strategy -> JSON)
  -> commits public/data/*.json  -> Cloudflare Pages rebuilds the static PWA
  -> Telegram alert (deduplicated)
Phone/PC: React PWA reads /data/latest_scan.json; journal lives in localStorage.
```

## Run locally

```bash
npm install
npm run dev                 # opens with seeded DEMO data (synthetic DEMO… tickers)
npm run test:py             # pip install -r scanner/requirements.txt first
npm run scan                # live scan without Telegram (writes public/data/)
npm run seed                # regenerate the synthetic fixtures
```

## Setup (one time)

**1. GitHub repo.** Push this folder to a new repository. Public repos get free Actions minutes; private repos get a monthly free quota that this job fits inside. Settings → Actions → General → Workflow permissions → *Read and write*.

**2. Telegram bot.**
1. In Telegram, message `@BotFather` → `/newbot` → copy the token.
2. Send any message to your new bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `message.chat.id`.
3. Repo → Settings → Secrets and variables → Actions → add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.

**3. First scan.** Actions tab → *Daily NSE scan* → *Run workflow* (tick *force* if outside market days). It replaces the demo data with real data and commits it. Tick *backtest* to build the replay file (it also refreshes automatically on Fridays).

**4. Cloudflare Pages.** Workers & Pages → Create → Pages → Connect to Git → pick the repo.
- Build command: `npm run build`
- Output directory: `dist`
- Environment variable: `NODE_VERSION` = `20`

Every data commit from the scanner triggers a rebuild. On your phone, open the Pages URL and use *Add to Home Screen* to install it.

## Strategy rules (all unit-tested)

- **Regime gate** (toggle `regime_gate`): Nifty close > 50 EMA and 20 EMA > 50 EMA. Prepended to every checklist.
- **Setup A, 20/50 pullback:** 20 EMA > 50 EMA, both rising over 5 sessions; a low at/below the 20 EMA with the close still ≥ 50 EMA within the last 3 sessions; no close below the prior structural swing low (lowest low of the 15 bars before the pullback); green trigger candle (hammer, engulfing and lower-wick rejection are shown, and can be made mandatory). Stop = lowest low of the pullback. `trigger_mode`: `green_only` (entry = trigger high + ₹0.05) or `follow_through` (next session must close above the trigger high; entry = that close).
- **Setup B, tight breakout:** base of 10 sessions with range ≤ 8%, recent true range ≤ 0.85× the prior 15 sessions, close above base resistance, volume ≥ 1.5× the 20-day average. Stop = base low.
- **Sizing:** `R = entry − stop`, `N = floor(pool × risk% / R)` capped so `N × entry ≤ pool`; `N < 1` → **SKIP — Wide Stop**. `Target = entry + M × R`. The UI recomputes this live from your Journal settings; costs/STCG notes are estimates (rates change, verify with your broker).
- **Checklist score** is rules passed ÷ rules required. It is not a probability.

Tune any value in an optional `scanner/config.json` (field names as in `scanner/sentinel/config.py`).

## Data and alerts

- `yfinance` is unofficial and can break, rate-limit or return gaps. Each ticker gets a badge: **Fresh**, **Stale** (older than the index session; never alerts) or **Incomplete** (too short, gaps, or a >30% one-day jump that suggests an unadjusted split).
- Swap providers by implementing `MarketDataProvider` in `scanner/sentinel/providers.py` (`BhavcopyProvider` and `KiteProvider` are stubs).
- Holidays: `scanner/nse_holidays.json` is a best-effort pre-filter. **Verify it against NSE's circular.** The authoritative check is data-driven: if `^NSEI` shows no new session, the scan exits without changes.
- Alert dedupe: state is stored in `public/data/alert_state.json`. A ticker+setup alerts once; it alerts again if its entry/stop changes or if it drops out and later returns.
- Universe: `scanner/sentinel/universe.py` is a best-effort list of Nifty 50 (+ Next 50 via `include_next50`). Constituents and tickers change, so override with `scanner/universe.json` (a JSON array of symbols). Failed tickers show as *Incomplete*.
- GitHub cron can run several minutes late, and GitHub may pause scheduled workflows in quiet repos: re-enable in the Actions tab if that happens.

## Journal

Stored in your browser's `localStorage` (per device). Use **Export JSON** regularly. A Postgres sync sketch (Render/Neon) is documented, not implemented, in `src/lib/storage.ts`.

## Disclaimer

Educational software for manual decision support. Not investment advice. Backtests are historical replays with simplifying assumptions and guarantee nothing.
