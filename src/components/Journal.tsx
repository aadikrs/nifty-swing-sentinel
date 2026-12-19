import { useMemo, useRef, useState } from "react";
import type { Scan, Settings, Trade } from "../types";
import { inr, px } from "../lib/risk";
import { Field, Panel, btn2Cls, btnCls, inputCls } from "./ui";

interface Props { settings: Settings; setSettings: (s: Settings) => void; trades: Trade[]; setTrades: (t: Trade[]) => void; scan: Scan | null }

const today = () => new Date().toISOString().slice(0, 10);
const pnlOf = (t: Trade) => (t.exit != null ? (t.exit - t.entry) * t.shares : 0);

export default function Journal({ settings, setSettings, trades, setTrades, scan }: Props) {
  const open = trades.filter((t) => t.status === "open");
  const closed = trades.filter((t) => t.status === "closed").sort((a, b) => (a.exitDate ?? "").localeCompare(b.exitDate ?? ""));

  const stats = useMemo(() => {
    const realized = closed.reduce((s, t) => s + pnlOf(t), 0);
    let eq = settings.pool, peak = settings.pool;
    for (const t of closed) { eq += pnlOf(t); peak = Math.max(peak, eq); }
    const dd = peak > 0 ? (peak - eq) / peak : 0;
    const deployed = open.reduce((s, t) => s + t.entry * t.shares, 0);
    const wins = closed.filter((t) => pnlOf(t) > 0).length;
    return { realized, equity: settings.pool + realized, dd, deployed, free: settings.pool + realized - deployed, wins };
  }, [closed, open, settings.pool]);

  const [f, setF] = useState({ symbol: "", setup: "A" as Trade["setup"], entryDate: today(), entry: "", shares: "", stop: "", target: "", notes: "" });
  const [exits, setExits] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const prefill = (sym: string) => {
    const r = scan?.results.find((x) => x.symbol === sym);
    if (!r || r.entry == null || r.stop == null) return;
    const R = r.entry - r.stop;
    const n = Math.max(0, Math.min(Math.floor(+(settings.pool * settings.riskPct / R).toFixed(9)), Math.floor(settings.pool / r.entry)));
    setF({ ...f, symbol: r.symbol, setup: r.setup ?? "A", entry: String(r.entry), stop: String(r.stop), shares: String(n), target: (r.entry + settings.targetMultiple * R).toFixed(2) });
  };

  const addTrade = () => {
    const entry = +f.entry, shares = Math.floor(+f.shares), stop = +f.stop;
    if (!f.symbol.trim() || !(entry > 0) || !(shares > 0) || !(stop > 0) || stop >= entry) {
      setMsg("Enter a symbol, entry, whole shares, and a stop below entry.");
      return;
    }
    const target = +f.target > entry ? +f.target : +(entry + settings.targetMultiple * (entry - stop)).toFixed(2);
    setTrades([{ id: crypto.randomUUID(), symbol: f.symbol.trim().toUpperCase(), setup: f.setup, entryDate: f.entryDate, entry, shares, stop, target, status: "open", notes: f.notes }, ...trades]);
    setF({ ...f, symbol: "", entry: "", shares: "", stop: "", target: "", notes: "" });
    setMsg("Trade logged.");
  };

  const closeTrade = (id: string) => {
    const exit = +(exits[id] ?? "");
    if (!(exit > 0)) return;
    setTrades(trades.map((t) => (t.id === id ? { ...t, status: "closed", exit, exitDate: today() } : t)));
  };

  const exportJson = () => {
    const blob = new Blob([JSON.stringify({ version: 1, exported_at: new Date().toISOString(), settings, trades }, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `sentinel-journal-${today()}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  const importJson = async (file: File) => {
    try {
      const d = JSON.parse(await file.text());
      if (!Array.isArray(d.trades)) throw new Error("no trades array");
      setTrades(d.trades as Trade[]);
      if (d.settings?.pool > 0) setSettings(d.settings as Settings);
      setMsg(`Imported ${d.trades.length} trades.`);
    } catch (e) {
      setMsg("Import failed: " + (e as Error).message);
    }
  };

  const ddPct = stats.dd * 100;
  return (
    <div className="space-y-4">
      {ddPct >= 20 && (
        <div role="alert" className={`border-l-4 p-4 text-sm font-medium ${ddPct >= 25 ? "border-loss bg-red-50 text-loss" : "border-amber bg-amber-soft text-amber-deep"}`}>
          {ddPct >= 25
            ? `Pool is down ${ddPct.toFixed(1)}% from its peak. Stop opening new trades, review every loss in the journal, and only resume once you can name what changed.`
            : `Pool is down ${ddPct.toFixed(1)}% from its peak. You are approaching the 25% limit: cut size or pause, and review recent trades.`}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Panel title="Ring-fenced pool">
          <dl className="grid grid-cols-2 gap-y-2 text-sm">
            <dt className="text-mute">Starting pool</dt><dd className="num">{inr(settings.pool)}</dd>
            <dt className="text-mute">Realized P&L (before charges, tax)</dt><dd className={`num ${stats.realized >= 0 ? "text-gain" : "text-loss"}`}>{inr(stats.realized, 2)}</dd>
            <dt className="text-mute">Pool value</dt><dd className="num">{inr(stats.equity, 2)}</dd>
            <dt className="text-mute">In open trades</dt><dd className="num">{inr(stats.deployed)}</dd>
            <dt className="text-mute">Free cash</dt><dd className="num">{inr(stats.free)}</dd>
            <dt className="text-mute">Drawdown from peak</dt><dd className="num">{ddPct.toFixed(1)}%</dd>
            <dt className="text-mute">Closed trades won</dt><dd className="num">{stats.wins} of {closed.length}</dd>
          </dl>
        </Panel>

        <Panel title="Risk settings">
          <div className="grid grid-cols-3 gap-2">
            <Field label="Pool (₹)"><input className={inputCls} type="number" min={1000} step={500} value={settings.pool} onChange={(e) => setSettings({ ...settings, pool: +e.target.value })} /></Field>
            <Field label="Max risk (%)"><input className={inputCls} type="number" min={0.25} max={5} step={0.25} value={+(settings.riskPct * 100).toFixed(2)} onChange={(e) => setSettings({ ...settings, riskPct: +e.target.value / 100 })} /></Field>
            <Field label="Target (R)"><input className={inputCls} type="number" min={1} max={4} step={0.5} value={settings.targetMultiple} onChange={(e) => setSettings({ ...settings, targetMultiple: +e.target.value })} /></Field>
          </div>
          <p className="mt-3 text-xs text-mute">Use a separate ₹5k–₹10k monthly pool you can afford to lose. Cash only: no leverage, no F&O. Changing these updates share counts in the scanner instantly.</p>
        </Panel>
      </div>

      <Panel title="Log a trade">
        {scan && (
          <div className="mb-3 max-w-xs">
            <Field label="Prefill from latest scan">
              <select className={inputCls} value="" onChange={(e) => prefill(e.target.value)}>
                <option value="">Choose a passing ticker…</option>
                {scan.results.filter((r) => r.passed).map((r) => <option key={r.symbol} value={r.symbol}>{r.symbol}</option>)}
              </select>
            </Field>
          </div>
        )}
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
          <Field label="Symbol"><input className={inputCls} value={f.symbol} onChange={(e) => setF({ ...f, symbol: e.target.value })} /></Field>
          <Field label="Setup">
            <select className={inputCls} value={f.setup} onChange={(e) => setF({ ...f, setup: e.target.value as Trade["setup"] })}>
              <option value="A">A · pullback</option><option value="B">B · breakout</option><option value="Other">Other</option>
            </select>
          </Field>
          <Field label="Entry date"><input className={inputCls} type="date" value={f.entryDate} onChange={(e) => setF({ ...f, entryDate: e.target.value })} /></Field>
          <Field label="Entry price"><input className={inputCls} type="number" step="0.05" value={f.entry} onChange={(e) => setF({ ...f, entry: e.target.value })} /></Field>
          <Field label="Shares"><input className={inputCls} type="number" step="1" value={f.shares} onChange={(e) => setF({ ...f, shares: e.target.value })} /></Field>
          <Field label="Stop-loss"><input className={inputCls} type="number" step="0.05" value={f.stop} onChange={(e) => setF({ ...f, stop: e.target.value })} /></Field>
          <Field label="Target (optional)"><input className={inputCls} type="number" step="0.05" value={f.target} onChange={(e) => setF({ ...f, target: e.target.value })} /></Field>
          <Field label="Notes"><input className={inputCls} value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
        </div>
        <div className="mt-3 flex items-center gap-3">
          <button className={btnCls} onClick={addTrade}>Log trade</button>
          {msg && <span role="status" className="text-sm text-mute">{msg}</span>}
        </div>
      </Panel>

      <Panel title={`Open trades (${open.length})`}>
        {open.length === 0 ? <p className="text-sm text-mute">Nothing open. Log a trade after you place the order with your broker.</p> : (
          <ul className="divide-y divide-rule">
            {open.map((t) => (
              <li key={t.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3 text-sm">
                <b className="w-24">{t.symbol}</b>
                <span className="num">{t.shares} @ {px(t.entry)}</span>
                <span className="num text-loss">Stop {px(t.stop)}</span>
                <span className="num text-gain">Target {px(t.target)}</span>
                <span className="ml-auto flex items-center gap-2">
                  <input aria-label={`Exit price for ${t.symbol}`} className={`${inputCls} w-28`} type="number" step="0.05" placeholder="Exit price" value={exits[t.id] ?? ""} onChange={(e) => setExits({ ...exits, [t.id]: e.target.value })} />
                  <button className={btnCls} onClick={() => closeTrade(t.id)}>Close trade</button>
                  <button className={btn2Cls} onClick={() => setTrades(trades.filter((x) => x.id !== t.id))}>Delete</button>
                </span>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel title={`Closed trades (${closed.length})`}>
        {closed.length === 0 ? <p className="text-sm text-mute">No closed trades yet.</p> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-left text-sm">
              <thead className="border-b border-rule text-mute"><tr>{["Symbol", "Exit date", "Entry", "Exit", "Shares", "P&L", ""].map((h) => <th key={h} className="px-2 py-2 font-medium">{h}</th>)}</tr></thead>
              <tbody>
                {[...closed].reverse().map((t) => (
                  <tr key={t.id} className="border-b border-rule/60">
                    <td className="px-2 py-2 font-semibold">{t.symbol}</td><td className="px-2 py-2">{t.exitDate}</td>
                    <td className="px-2 py-2 num">{px(t.entry)}</td><td className="px-2 py-2 num">{px(t.exit)}</td><td className="px-2 py-2 num">{t.shares}</td>
                    <td className={`px-2 py-2 num ${pnlOf(t) >= 0 ? "text-gain" : "text-loss"}`}>{inr(pnlOf(t), 2)}</td>
                    <td className="px-2 py-2"><button className="text-xs text-mute underline" onClick={() => setTrades(trades.filter((x) => x.id !== t.id))}>Delete</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Panel title="Backup">
        <p className="mb-3 text-sm text-mute">Your journal lives only in this browser. Export a backup regularly, and import it to move to a new phone.</p>
        <div className="flex gap-2">
          <button className={btnCls} onClick={exportJson}>Export JSON</button>
          <button className={btn2Cls} onClick={() => fileRef.current?.click()}>Import JSON</button>
          <input ref={fileRef} type="file" accept="application/json" className="hidden" onChange={(e) => { const file = e.target.files?.[0]; if (file) void importJson(file); e.target.value = ""; }} />
        </div>
      </Panel>
    </div>
  );
}
