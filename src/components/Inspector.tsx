import type { Scan, Settings } from "../types";
import { estimateCosts, inr, px, sizePosition } from "../lib/risk";
import PriceChart from "./PriceChart";
import { Checklist, Panel, QualityBadge, SetupBadge, inputCls } from "./ui";

interface Props { scan: Scan; settings: Settings; symbol: string | null; onSelect: (s: string) => void }

export default function Inspector({ scan, settings, symbol, onSelect }: Props) {
  const r = scan.results.find((x) => x.symbol === symbol) ?? scan.results[0];
  if (!r) return <Panel><p className="text-sm text-mute">No tickers in the latest scan.</p></Panel>;
  const plan = r.entry != null && r.stop != null ? sizePosition(settings.pool, settings.riskPct, r.entry, r.stop, settings.targetMultiple) : null;
  const win = plan && plan.target != null && plan.shares > 0 ? estimateCosts(plan.entry, plan.target, plan.shares) : null;
  const loss = plan && plan.shares > 0 ? estimateCosts(plan.entry, plan.stop, plan.shares) : null;

  return (
    <div className="space-y-4">
      <Panel>
        <div className="flex flex-wrap items-center gap-3">
          <select aria-label="Choose ticker" className={`${inputCls} max-w-[12rem]`} value={r.symbol} onChange={(e) => onSelect(e.target.value)}>
            {scan.results.map((x) => <option key={x.symbol} value={x.symbol}>{x.passed ? "● " : ""}{x.symbol}</option>)}
          </select>
          <SetupBadge s={r.setup} />
          <QualityBadge b={r.quality.badge} title={r.quality.notes.join("; ")} />
          <span className={`text-sm font-medium ${r.passed ? "text-gain" : "text-loss"}`}>{r.passed ? "Passed" : "Did not pass"} · {r.score}</span>
        </div>
        {r.quality.notes.length > 0 && <p className="mt-2 text-xs text-amber-deep">Data note: {r.quality.notes.join("; ")}</p>}
      </Panel>

      <Panel title="Daily chart">
        <PriceChart r={r} entry={plan ? plan.entry : null} stop={plan ? plan.stop : null} target={plan?.target ?? null} />
      </Panel>

      <div className="grid gap-4 md:grid-cols-2">
        <Panel title={r.passed ? "Why it passed" : "Why didn’t this pass?"}>
          <Checklist checks={r.checks} />
        </Panel>

        <Panel title="Trade plan (manual orders only)">
          {plan ? (
            <dl className="grid grid-cols-2 gap-y-2 text-sm">
              <dt className="text-mute">Entry</dt><dd className="num">{px(plan.entry)}</dd>
              <dt className="text-mute">Stop-loss (swing low)</dt><dd className="num">{px(plan.stop)}</dd>
              <dt className="text-mute">Risk per share (R)</dt><dd className="num">{px(plan.risk_per_share)}</dd>
              <dt className="text-mute">Target ({settings.targetMultiple}R)</dt><dd className="num">{px(plan.target)}</dd>
              <dt className="text-mute">Shares</dt><dd className="num">{plan.flag ? <b className="text-loss">{plan.flag}</b> : plan.shares}</dd>
              <dt className="text-mute">Capital deployed</dt><dd className="num">{inr(plan.capital)}</dd>
              <dt className="text-mute">Money at risk</dt><dd className="num">{inr(plan.risk_amount)}</dd>
            </dl>
          ) : <p className="text-sm text-mute">No entry/stop computed for this ticker.</p>}
          {win && loss && (
            <p className="mt-4 border-t border-rule pt-3 text-xs text-mute">
              Estimate only: at target you’d net about {inr(win.net)} after ~{inr(win.costs)} in STT/exchange/stamp/DP charges and ~{inr(win.tax)} short-term capital gains tax (20%).
              At the stop, the loss is about {inr(loss.net)} including charges. Rates change and brokerages differ; confirm with your broker.
            </p>
          )}
        </Panel>
      </div>
    </div>
  );
}
