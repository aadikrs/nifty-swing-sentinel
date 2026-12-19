export interface CheckItem { key: string; label: string; passed: boolean; detail: string; required: boolean }
export interface Plan { entry: number; stop: number; target: number | null; risk_per_share: number; shares: number; capital: number; risk_amount: number; flag: string | null }
export interface Bar { t: string; o: number; h: number; l: number; c: number; v: number }
export type Badge = "Fresh" | "Stale" | "Incomplete";
export interface Result {
  symbol: string; passed: boolean; setup: "A" | "B" | null; score: string;
  quality: { badge: Badge; notes: string[] };
  checks: CheckItem[]; close: number | null; entry: number | null; stop: number | null; target: number | null; plan: Plan | null;
  bars?: Bar[]; ema20?: (number | null)[]; ema50?: (number | null)[];
}
export interface Regime { enabled: boolean; passed: boolean; close: number; ema20: number; ema50: number; detail: string }
export interface Scan {
  generated_at: string; session_date: string; provider: string; demo: boolean; regime: Regime;
  summary: { scanned: number; passed: number; setup_a: number; setup_b: number; skipped_wide_stop: number; stale: number; incomplete: number };
  results: Result[];
}
export interface Settings { pool: number; riskPct: number; targetMultiple: number }
export interface Trade {
  id: string; symbol: string; setup: "A" | "B" | "Other"; entryDate: string; entry: number; shares: number; stop: number; target: number;
  status: "open" | "closed"; exitDate?: string; exit?: number; notes?: string;
}
export interface BacktestFile {
  demo?: boolean; disclaimer: string;
  stats: { trades: number; skipped_wide_stop: number; win_rate: number | null; avg_r: number | null; max_drawdown_pct: number; total_pnl: number; profit_factor: number | null };
  equity_curve: { date: string; equity: number }[];
  trades: { symbol: string; setup: string; entry_date: string; exit_date: string; entry: number; exit: number; r: number; reason: string; shares: number; pnl: number }[];
}
