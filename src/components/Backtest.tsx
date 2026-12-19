import { useEffect, useState } from "react";
import type { BacktestFile } from "../types";
import { inr } from "../lib/risk";
import { Panel } from "./ui";

function Equity({ pts }: { pts: BacktestFile["equity_curve"] }) {
  if (pts.length < 2) return <p className="text-sm text-mute">Not enough closed trades to draw a curve.</p>;
  const W = 640, H = 220, P = 28;
  const vals = pts.map((p) => p.equity);
  const lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || 1;
  const x = (i: number) => P + (i / (pts.length - 1)) * (W - 2 * P);
  const y = (v: number) => H - P - ((v - lo) / span) * (H - 2 * P);
  const d = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.equity).toFixed(1)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Equity curve">
      <line x1={P} x2={W - P} y1={y(vals[0])} y2={y(vals[0])} stroke="#CBD2DB" strokeDasharray="4 4" />
      <path d={d} fill="none" stroke="#14213D" strokeWidth="2" />
      <text x={P} y={14} fontSize="11" fill="#5B6678">{inr(hi)}</text>
      <text x={P} y={H - 8} fontSize="11" fill="#5B6678">{inr(lo)}</text>
    </svg>
  );
}

export default function Backtest() {
  const [bt, setBt] = useState<BacktestFile | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    fetch(`${import.meta.env.BASE_URL}data/backtest.json`).then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status))))).then(setBt).catch((e) => setErr(String(e)));
  }, []);

  if (err) return <Panel><p className="text-sm text-loss">Couldn’t load backtest.json ({err}). Run the scanner with --backtest.</p></Panel>;
  if (!bt) return <Panel><p className="text-sm text-mute">Loading replay…</p></Panel>;
  const s = bt.stats;
  const cell = (label: string, value: string) => (
    <div className="border border-rule p-3"><div className="text-xs text-mute">{label}</div><div className="font-serif text-xl num">{value}</div></div>
  );
  return (
    <div className="space-y-4">
      <div role="note" className="border-l-4 border-amber bg-amber-soft p-4 text-sm text-amber-deep">
        {bt.demo && <b>Demo data (synthetic). </b>}{bt.disclaimer} A replay shows what the rules would have done, not what they will do.
      </div>
      <Panel title="Walk-forward replay">
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
          {cell("Trades", String(s.trades))}
          {cell("Win rate", s.win_rate == null ? "—" : `${(s.win_rate * 100).toFixed(0)}%`)}
          {cell("Average R", s.avg_r == null ? "—" : s.avg_r.toFixed(2))}
          {cell("Max drawdown", `${(s.max_drawdown_pct * 100).toFixed(1)}%`)}
          {cell("Total P&L", inr(s.total_pnl))}
          {cell("Profit factor", s.profit_factor == null ? "—" : s.profit_factor.toFixed(2))}
          {cell("Skipped (wide stop)", String(s.skipped_wide_stop))}
        </div>
      </Panel>
      <Panel title="Equity curve"><Equity pts={bt.equity_curve} /></Panel>
      <Panel title="Recent simulated trades">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="border-b border-rule text-mute"><tr>{["Symbol", "Setup", "In", "Out", "Exit reason", "R", "P&L"].map((h) => <th key={h} className="px-2 py-2 font-medium">{h}</th>)}</tr></thead>
            <tbody>
              {[...bt.trades].reverse().slice(0, 40).map((t, i) => (
                <tr key={i} className="border-b border-rule/60">
                  <td className="px-2 py-2 font-semibold">{t.symbol}</td><td className="px-2 py-2">{t.setup}</td><td className="px-2 py-2">{t.entry_date}</td><td className="px-2 py-2">{t.exit_date}</td>
                  <td className="px-2 py-2">{t.reason}</td><td className={`px-2 py-2 num ${t.r >= 0 ? "text-gain" : "text-loss"}`}>{t.r.toFixed(2)}</td><td className="px-2 py-2 num">{inr(t.pnl)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-mute">Assumes stops fill before targets when both are touched in one bar, a 15-session time exit, and ignores slippage, charges and tax. Position sizes use the scanner config.</p>
      </Panel>
    </div>
  );
}
