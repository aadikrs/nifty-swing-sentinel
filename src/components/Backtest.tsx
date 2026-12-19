import { useEffect, useState } from "react";
import type { BacktestFile, Group } from "../types";
import { inr } from "../lib/risk";
import { Panel } from "./ui";

function Equity({ pts }: { pts: { date: string; equity: number }[] }) {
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

const pct = (v: number | null) => (v == null ? "—" : `${(v * 100).toFixed(0)}%`);
const num = (v: number | null, d = 2) => (v == null ? "—" : v.toFixed(d));
const th = "px-2 py-2 font-medium";

function GroupRow({ label, g }: { label: string; g: Group }) {
  return (
    <tr className="border-b border-rule/60">
      <td className="px-2 py-2 font-semibold">{label}</td>
      <td className="px-2 py-2 num">{g.trades}</td>
      <td className="px-2 py-2 num">{pct(g.win_rate)}</td>
      <td className="px-2 py-2 num">{num(g.avg_r)}</td>
      <td className="px-2 py-2 num">{num(g.profit_factor)}</td>
      <td className={`px-2 py-2 num ${g.total_pnl >= 0 ? "text-gain" : "text-loss"}`}>{inr(g.total_pnl)}</td>
    </tr>
  );
}

export default function Backtest() {
  const [bt, setBt] = useState<BacktestFile | null>(null);
  const [err, setErr] = useState("");
  const [net, setNet] = useState(true);
  useEffect(() => {
    fetch(`${import.meta.env.BASE_URL}data/backtest.json`).then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status))))).then(setBt).catch((e) => setErr(String(e)));
  }, []);

  if (err) return <Panel><p className="text-sm text-loss">Couldn’t load backtest.json ({err}). Run the scanner with --backtest.</p></Panel>;
  if (!bt) return <Panel><p className="text-sm text-mute">Loading replay…</p></Panel>;
  if (!bt.views) return <Panel><p className="text-sm text-loss">This backtest.json is from an older version. Run the workflow with “backtest” ticked to rebuild it.</p></Panel>;

  const v = net ? bt.views.net : bt.views.gross;
  const s = v.stats;
  const c = bt.config;
  const cell = (label: string, value: string) => (
    <div className="border border-rule p-3"><div className="text-xs text-mute">{label}</div><div className="font-serif text-xl num">{value}</div></div>
  );

  return (
    <div className="space-y-4">
      <div role="note" className="border-l-4 border-amber bg-amber-soft p-4 text-sm text-amber-deep">
        {bt.demo && <b>Demo data (synthetic). </b>}{bt.disclaimer} A replay shows what the rules would have done, not what they will do. Tuning settings to one replay period can overfit it.
      </div>

      <Panel title="Replay assumptions">
        <p className="text-sm text-mute">
          Max {c.max_open_positions} open positions, {c.max_per_sector} per sector, strongest {c.rs_lookback}-day relative strength first, cash only.
          Trigger: {c.trigger_mode.replace(/_/g, " ")}{c.require_rejection_pattern ? " + rejection pattern" : ""}. Target {c.target_multiple}R,
          time exit after {c.time_exit_sessions} sessions{c.trend_exit === "close_below_ema50" ? ", or a close below the 50 EMA" : ""}.
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <div role="group" aria-label="Result basis" className="inline-flex border border-ink">
            <button aria-pressed={!net} onClick={() => setNet(false)} className={`px-3 py-2 text-sm ${!net ? "bg-ink text-paper" : ""}`}>Gross</button>
            <button aria-pressed={net} onClick={() => setNet(true)} className={`px-3 py-2 text-sm ${net ? "bg-ink text-paper" : ""}`}>After estimated costs</button>
          </div>
          {net && <p className="max-w-xl text-xs text-mute">{bt.cost_note}</p>}
        </div>
      </Panel>

      <Panel title={net ? "Overall (after estimated costs)" : "Overall (gross)"}>
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
          {cell("Trades", String(s.trades))}
          {cell("Win rate", pct(s.win_rate))}
          {cell("Average R", num(s.avg_r))}
          {cell("Profit factor", num(s.profit_factor))}
          {cell("Total P&L", inr(s.total_pnl))}
          {cell("Max drawdown", `${(s.max_drawdown_pct * 100).toFixed(1)}%`)}
          {cell("Skipped (wide stop / no cash)", `${bt.counts.skipped_wide_stop ?? 0} / ${bt.counts.skipped_no_cash ?? 0}`)}
          {cell("Unfinished at data end", String(bt.counts.still_open_at_end ?? 0))}
        </div>
      </Panel>

      <div className="grid gap-4 md:grid-cols-2">
        <Panel title="By setup">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[380px] text-left text-sm">
              <thead className="border-b border-rule text-mute"><tr>{["Setup", "Trades", "Win", "Avg R", "PF", "P&L"].map((h) => <th key={h} className={th}>{h}</th>)}</tr></thead>
              <tbody>
                <GroupRow label="A · 20/50 pullback" g={v.by_setup.A} />
                <GroupRow label="B · Tight breakout" g={v.by_setup.B} />
              </tbody>
            </table>
          </div>
        </Panel>
        <Panel title="By exit reason">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-rule text-mute"><tr>{["Exit", "Trades", "Avg R", "P&L"].map((h) => <th key={h} className={th}>{h}</th>)}</tr></thead>
            <tbody>
              {(["target", "stop", "time", "ema50"] as const).map((k) => (
                <tr key={k} className="border-b border-rule/60">
                  <td className="px-2 py-2 font-semibold">{k === "ema50" ? "close < 50 EMA" : k}</td>
                  <td className="px-2 py-2 num">{v.by_exit[k].trades}</td>
                  <td className="px-2 py-2 num">{num(v.by_exit[k].avg_r)}</td>
                  <td className={`px-2 py-2 num ${v.by_exit[k].total_pnl >= 0 ? "text-gain" : "text-loss"}`}>{inr(v.by_exit[k].total_pnl)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      </div>

      {bt.compare && bt.compare.length > 0 && (
        <Panel title="Variant comparison">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[460px] text-left text-sm">
              <thead className="border-b border-rule text-mute"><tr>{["Variant", "Trades", "Win", "Avg R", "PF", "P&L"].map((h) => <th key={h} className={th}>{h}</th>)}</tr></thead>
              <tbody>
                {bt.compare.map((o) => {
                  const g = net ? o.net : o.gross;
                  return <GroupRow key={o.label} label={o.label} g={g} />;
                })}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-xs text-mute">All variants run on the same history, so picking the best one is in-sample. Prefer settings that look reasonable across variants over the single top row.</p>
        </Panel>
      )}

      <Panel title="Equity curve"><Equity pts={v.equity_curve} /></Panel>

      <Panel title="Recent simulated trades">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[620px] text-left text-sm">
            <thead className="border-b border-rule text-mute"><tr>{["Symbol", "Setup", "In", "Out", "Exit", "RS", "R", "P&L"].map((h) => <th key={h} className={th}>{h}</th>)}</tr></thead>
            <tbody>
              {[...bt.trades].reverse().slice(0, 40).map((t, i) => {
                const r = net ? t.r_net : t.r, p = net ? t.pnl_net : t.pnl;
                return (
                  <tr key={i} className="border-b border-rule/60">
                    <td className="px-2 py-2 font-semibold">{t.symbol}</td><td className="px-2 py-2">{t.setup}</td><td className="px-2 py-2">{t.entry_date}</td><td className="px-2 py-2">{t.exit_date}</td>
                    <td className="px-2 py-2">{t.reason}</td><td className="px-2 py-2 num">{num(t.rs)}</td>
                    <td className={`px-2 py-2 num ${r >= 0 ? "text-gain" : "text-loss"}`}>{r.toFixed(2)}</td><td className="px-2 py-2 num">{inr(p)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-mute">Stops fill before targets when both are touched in one bar. Entries after a confirmation close fill at the next open. Position size uses your risk % on the pool, capped by free cash.</p>
      </Panel>
    </div>
  );
}
