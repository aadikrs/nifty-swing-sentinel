import { useEffect, useState } from "react";
import type { Scan, Settings, Trade } from "./types";
import { K, useLocalState } from "./lib/storage";
import Scanner from "./components/Scanner";
import Inspector from "./components/Inspector";
import Journal from "./components/Journal";
import Backtest from "./components/Backtest";

type Tab = "scan" | "chart" | "journal" | "replay";
const TABS: { id: Tab; label: string }[] = [
  { id: "scan", label: "Scan" }, { id: "chart", label: "Chart" }, { id: "journal", label: "Journal" }, { id: "replay", label: "Replay" },
];
const DEFAULTS: Settings = { pool: 10000, riskPct: 0.02, targetMultiple: 2 };

export default function App() {
  const [tab, setTab] = useState<Tab>("scan");
  const [scan, setScan] = useState<Scan | null>(null);
  const [err, setErr] = useState("");
  const [symbol, setSymbol] = useState<string | null>(null);
  const [settings, setSettings] = useLocalState<Settings>(K.settings, DEFAULTS);
  const [trades, setTrades] = useLocalState<Trade[]>(K.journal, []);

  useEffect(() => {
    fetch(`${import.meta.env.BASE_URL}data/latest_scan.json`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((d: Scan) => setScan(d))
      .catch((e) => setErr(String(e)));
  }, []);

  const regime = scan?.regime;
  const age = scan ? Math.floor((Date.now() - new Date(scan.session_date).getTime()) / 86_400_000) : 0;

  return (
    <div className="mx-auto min-h-screen max-w-5xl pb-24">
      <header className="bg-ink px-4 pb-4 pt-[max(1rem,env(safe-area-inset-top))] text-paper">
        <h1 className="font-serif text-2xl">Nifty Swing Sentinel</h1>
        {scan && regime && (
          <p className="mt-1 text-sm">
            {regime.enabled
              ? regime.passed
                ? `Market regime is on: Nifty ${regime.close.toLocaleString("en-IN")} is above its 50 EMA (${regime.ema50.toLocaleString("en-IN")}) and the 20 EMA leads.`
                : `Market regime is off: Nifty ${regime.close.toLocaleString("en-IN")} fails the trend gate, so no new setups qualify.`
              : "Regime gate is switched off in the scanner config."}
          </p>
        )}
        {scan && (
          <p className="mt-1 text-xs text-slate-300">
            Session {scan.session_date} · {scan.summary.passed} passing of {scan.summary.scanned} · source {scan.provider}
            {age > 4 && <span className="ml-2 font-medium text-amber"> Data is {age} days old: check the scheduled scan.</span>}
          </p>
        )}
      </header>

      {scan?.demo && (
        <div role="note" className="border-b border-amber bg-amber-soft px-4 py-2 text-sm text-amber-deep">
          Showing synthetic demo data (DEMO… tickers). Real results appear after the first GitHub Actions scan.
        </div>
      )}

      <main className="space-y-4 p-4">
        {err && <p role="alert" className="border-l-4 border-loss bg-white p-3 text-sm text-loss">Couldn’t load scan data ({err}). Check that public/data/latest_scan.json exists.</p>}
        {tab === "scan" && (scan ? <Scanner scan={scan} settings={settings} onPick={(s) => { setSymbol(s); setTab("chart"); }} /> : !err && <p className="text-sm text-mute">Loading latest scan…</p>)}
        {tab === "chart" && scan && <Inspector scan={scan} settings={settings} symbol={symbol} onSelect={setSymbol} />}
        {tab === "journal" && <Journal settings={settings} setSettings={setSettings} trades={trades} setTrades={setTrades} scan={scan} />}
        {tab === "replay" && <Backtest />}
        <p className="pt-4 text-xs text-mute">Educational tool for manual decisions. Not investment advice; no returns are guaranteed and you can lose money.</p>
      </main>

      <nav aria-label="Sections" className="fixed inset-x-0 bottom-0 z-10 border-t border-rule bg-card pb-[env(safe-area-inset-bottom)]">
        <ul className="mx-auto flex max-w-5xl">
          {TABS.map((t) => (
            <li key={t.id} className="flex-1">
              <button onClick={() => setTab(t.id)} aria-current={tab === t.id ? "page" : undefined}
                className={`w-full py-3 text-sm ${tab === t.id ? "border-t-2 border-amber font-semibold" : "border-t-2 border-transparent text-mute"}`}>{t.label}</button>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}
