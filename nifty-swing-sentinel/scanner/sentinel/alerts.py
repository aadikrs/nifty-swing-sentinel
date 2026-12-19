"""Telegram alerts with ticker+setup deduplication."""
from __future__ import annotations

import html
import json
import os
from pathlib import Path

import requests


def signal_sig(r: dict) -> str:
    return f"{r['setup']}:{round(r['entry'], 1)}:{round(r['stop'], 1)}"


def select_new_alerts(passing: list[dict], state: dict) -> tuple[list[dict], dict]:
    """Alert only when ticker+setup is new OR its entry/stop changed.
    Keys that stop passing are dropped, so a later re-appearance alerts again."""
    new_state, to_send = {}, []
    for r in passing:
        key = f"{r['symbol']}|{r['setup']}"
        sig = signal_sig(r)
        new_state[key] = sig
        if state.get(key) != sig:
            to_send.append(r)
    return to_send, new_state


def load_state(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def format_message(session: str, regime: dict, rows: list[dict]) -> str:
    e = html.escape
    lines = [f"<b>Nifty Swing Sentinel</b> — {e(session)}", f"Regime: {'ON' if regime['passed'] else 'OFF'}", ""]
    for r in rows:
        p = r["plan"] or {}
        name = "20/50 Pullback" if r["setup"] == "A" else "Tight Breakout"
        if p.get("flag"):
            lines.append(f"<b>{e(r['symbol'])}</b> ({name}) — {e(p['flag'])}")
            continue
        lines.append(
            f"<b>{e(r['symbol'])}</b> ({name}) score {e(r['score'])}\n"
            f"Entry {r['entry']:.2f} | Stop {r['stop']:.2f} | Target {r['target']:.2f}\n"
            f"Qty {p['shares']} | Capital ₹{p['capital']:.0f} | Risk ₹{p['risk_amount']:.0f}"
        )
    lines.append("\nManual orders only. Not advice; no guarantee.")
    return "\n".join(lines)


def send_telegram(text: str) -> bool:
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print("Telegram secrets missing; skipping alert.")
        return False
    resp = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                         json={"chat_id": chat, "text": text[:4000], "parse_mode": "HTML", "disable_web_page_preview": True},
                         timeout=20)
    print("Telegram:", resp.status_code)
    return resp.ok
