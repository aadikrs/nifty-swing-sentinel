import type { Badge as BadgeT, CheckItem } from "../types";

const badgeStyle: Record<BadgeT, string> = {
  Fresh: "border-gain text-gain",
  Stale: "border-amber-deep text-amber-deep bg-amber-soft",
  Incomplete: "border-loss text-loss",
};
export const QualityBadge = ({ b, title }: { b: BadgeT; title?: string }) => (
  <span title={title} className={`inline-block rounded-sm border px-1.5 py-0.5 text-xs font-medium ${badgeStyle[b]}`}>{b}</span>
);

export const SetupBadge = ({ s }: { s: "A" | "B" | null }) =>
  s ? (
    <span className="inline-block rounded-sm bg-ink px-1.5 py-0.5 text-xs font-medium text-paper">
      {s === "A" ? "20/50 pullback" : "Tight breakout"}
    </span>
  ) : <span className="text-mute">—</span>;

export const Panel = ({ title, children, right }: { title?: string; children: React.ReactNode; right?: React.ReactNode }) => (
  <section className="border border-rule bg-card p-4">
    {(title || right) && (
      <div className="mb-3 flex items-baseline justify-between gap-2">
        {title && <h2 className="font-serif text-lg">{title}</h2>}
        {right}
      </div>
    )}
    {children}
  </section>
);

export const Checklist = ({ checks }: { checks: CheckItem[] }) => (
  <ul className="space-y-2">
    {checks.map((c) => (
      <li key={c.key} className="flex gap-2 text-sm">
        <span aria-label={c.passed ? "passed" : "failed"} className={`mt-0.5 w-4 shrink-0 font-bold ${c.passed ? "text-gain" : c.required ? "text-loss" : "text-mute"}`}>
          {c.passed ? "✓" : c.required ? "✗" : "–"}
        </span>
        <span>
          {c.label}
          {!c.required && <span className="text-mute"> (optional)</span>}
          {c.detail && <span className="block text-xs text-mute">{c.detail}</span>}
        </span>
      </li>
    ))}
  </ul>
);

export const Field = ({ label, children }: { label: string; children: React.ReactNode }) => (
  <label className="block text-sm">
    <span className="mb-1 block text-mute">{label}</span>
    {children}
  </label>
);
export const inputCls = "w-full border border-rule bg-white px-2 py-2 text-sm num";
export const btnCls = "border border-ink bg-ink px-3 py-2 text-sm font-medium text-paper active:opacity-80";
export const btn2Cls = "border border-rule bg-card px-3 py-2 text-sm font-medium active:opacity-80";
