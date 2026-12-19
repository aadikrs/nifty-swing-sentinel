import { useEffect, useState } from "react";

export function readLS<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export function useLocalState<T>(key: string, initial: T) {
  const [v, setV] = useState<T>(() => readLS(key, initial));
  useEffect(() => {
    try { localStorage.setItem(key, JSON.stringify(v)); } catch { /* private mode / quota */ }
  }, [key, v]);
  return [v, setV] as const;
}

export const K = { settings: "nss.settings.v1", journal: "nss.journal.v1" };

/* ------------------------------------------------------------------
 * OPTIONAL future upgrade (NOT used): sync the journal to Postgres.
 * Free tiers (Neon / Render) can sleep or expire — keep localStorage as the source of truth
 * and treat a DB as a backup. A minimal sketch:
 *   POST {API}/journal  body: { trades: Trade[] }   (upsert by id)
 *   GET  {API}/journal  -> { trades: Trade[] }
 * Table: trades(id text primary key, payload jsonb, updated_at timestamptz).
 * ------------------------------------------------------------------ */
