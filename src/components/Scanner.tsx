import { useMemo, useState } from "react";
import type { Result, Scan, Settings } from "../types";
import { inr, px, sizePosition } from "../lib/risk";
import { Panel, QualityBadge, SetupBadge, btn2Cls, inputCls } from "./ui";

interface Props { scan: Scan; settings: Settings; onPick: (symbol: string) => void }

export default function Scanner({ scan, settings, onPick }: Props) {
  const [setup, setSetup] = useState<"all" | "A" | "B">("all");
  const [q, setQ] = useState("");
  const [showAll, setShowAll] = useState(false);
  const [hideSkips, setHideSkips] = useState(false);

  const rows = useMemo(() => {
    return scan.results
      .filter((r) => showAll || r.passed)
      .filter((r) => setup === "all" || r.setup === setup)
      .filter((r) => !q || r.symbol.toLowerCase().includes(q.toLowerCase()))
      .map((r) => ({ r, plan: r.entry != null && r.stop != null ? sizePosition(settings.pool, settings.riskPct, r.entry, r.stop, settings.targetMultiple) : null }))
      .filter(({ plan }) => !(hideSkips && plan?.flag));
  }, [scan, settings, setup, q, showAll, hideSkips]);

  return (
    <Panel title={showAll ? "All scanned tickers" : "Passing setups"} right={<span className="text-sm text-mute">{rows.length} shown</span>}>
      <div className="mb-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <select aria-label="Setup filter" className={inputCls} value={setup} onChange={(e) => setSetup(e.target.value as "all" | "A" | "B")}>
          <option value="all">All setups</option>
          <option value="A">A · 20/50 pullback</option>
          <option value="B">B · Tight breakout</option>
        </select>
        <input aria-label="Search symbol" className={inputCls} placeholder="Search symbol" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className={btn2Cls} onClick={() => setShowAll((v) => !v)}>{showAll ? "Only passing" : "Include failing"}</button>
        <button className={btn2Cls} onClick={() => setHideSkips((v) => !v)}>{hideSkips ? "Show skipped" : "Hide skipped"}</button>
      </div>

      {rows.length === 0 && (
        <p className="py-6 text-sm text-mute">
          {scan.regime.enabled && !scan.regime.passed
            ? "Market regime is off, so no setups can pass today. Use “Include failing” to see how close each ticker is."
            : "No ticker passed every required check this session. Use “Include failing” to review near-misses."}
        </p>
      )}

      <div className="overflow-x-auto">
        <table className="w-full min-w-[820px] text-left text-sm">
          <thead className="border-b border-rule text-mute">
            <tr>{["Ticker", "Setup", "Checks", "RS 20d", "Entry", "Stop", "Target", "Shares", "Capital", "Data"].map((h) => <th key={h} className="px-2 py-2 font-medium">{h}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map(({ r, plan }) => <Row key={r.symbol} r={r} plan={plan} onPick={onPick} />)}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-xs text-mute">
        Checks = rules passed out of rules required (an explainable checklist, not a win probability). RS 20d above 1.00 means the stock beat Nifty over 20 sessions; passing rows are sorted strongest first. Share counts use your Journal settings ({inr(settings.pool)} pool, {(settings.riskPct * 100).toFixed(1)}% risk, {settings.targetMultiple}R).
      </p>
    </Panel>
  );
}

function Row({ r, plan, onPick }: { r: Result; plan: ReturnType<typeof sizePosition> | null; onPick: (s: string) => void }) {
  return (
    <tr className="cursor-pointer border-b border-rule/60 hover:bg-paper" onClick={() => onPick(r.symbol)}>
      <td className="px-2 py-2 font-semibold"><button className="underline decoration-rule underline-offset-4" onClick={() => onPick(r.symbol)}>{r.symbol}</button></td>
      <td className="px-2 py-2"><SetupBadge s={r.setup} /></td>
      <td className={`px-2 py-2 ${r.passed ? "text-gain" : "text-loss"}`}>{r.score}</td>
      <td className={`px-2 py-2 num ${r.rs20 != null && r.rs20 >= 1 ? "text-gain" : "text-mute"}`} title="20-session return vs Nifty 50 (1.00 = in line)">{r.rs20 != null ? r.rs20.toFixed(2) : "—"}</td>
      <td className="px-2 py-2 num">{px(r.entry)}</td>
      <td className="px-2 py-2 num">{px(r.stop)}</td>
      <td className="px-2 py-2 num">{px(plan?.target ?? null)}</td>
      <td className="px-2 py-2 num">{plan?.flag ? <span className="font-medium text-loss">{plan.flag}</span> : plan?.shares ?? "—"}</td>
      <td className="px-2 py-2 num">{plan && !plan.flag ? inr(plan.capital) : "—"}</td>
      <td className="px-2 py-2"><QualityBadge b={r.quality.badge} title={r.quality.notes.join("; ")} /></td>
    </tr>
  );
}
