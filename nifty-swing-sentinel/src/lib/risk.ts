import type { Plan } from "../types";

/** Mirrors scanner/sentinel/sizing.py — keep the two in sync. */
export function sizePosition(pool: number, riskPct: number, entry: number, stop: number, multiple: number): Plan {
  const r = entry - stop;
  if (!(r > 0) || !(entry > 0) || !(pool > 0)) {
    return { entry, stop, target: null, risk_per_share: r, shares: 0, capital: 0, risk_amount: 0, flag: "SKIP — Invalid Stop" };
  }
  const nRisk = Math.floor(+(pool * riskPct / r).toFixed(9));
  const nCap = Math.floor(+(pool / entry).toFixed(9));
  const n = Math.max(0, Math.min(nRisk, nCap));
  return {
    entry, stop, target: +(entry + multiple * r).toFixed(2), risk_per_share: +r.toFixed(4), shares: n,
    capital: +(n * entry).toFixed(2), risk_amount: +(n * r).toFixed(2),
    flag: n < 1 ? (nRisk < 1 ? "SKIP — Wide Stop" : "SKIP — Price Exceeds Pool") : null,
  };
}

/** ROUGH delivery-trade cost estimate. Rates change; verify with your broker. */
export function estimateCosts(entry: number, exit: number, shares: number) {
  const buy = entry * shares, sell = exit * shares, turnover = buy + sell;
  const stt = 0.001 * turnover, exch = 0.0000297 * turnover, sebi = 0.000001 * turnover, stamp = 0.00015 * buy;
  const gst = 0.18 * (exch + sebi), dp = shares > 0 ? 15.34 : 0;
  const costs = stt + exch + sebi + stamp + gst + dp;
  const gross = sell - buy;
  const tax = 0.2 * Math.max(0, gross - costs);
  return { gross, costs, tax, net: gross - costs - tax };
}

export const inr = (x: number | null | undefined, digits = 0) =>
  x == null ? "—" : "₹" + x.toLocaleString("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const px = (x: number | null | undefined) => (x == null ? "—" : x.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
