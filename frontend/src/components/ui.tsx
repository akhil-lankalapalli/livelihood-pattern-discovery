import ReactECharts from "echarts-for-react";
import { motion } from "framer-motion";
import { AlertTriangle, Info, Loader2 } from "lucide-react";
import type { ReactNode } from "react";
import { baseChart } from "../lib/format";

export function Page({ title, kicker, lead, children, actions }: {
  title: string; kicker?: string; lead?: ReactNode; children: ReactNode; actions?: ReactNode;
}) {
  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}
      className="mx-auto max-w-[1280px] px-6 pb-16 pt-7 lg:px-10">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          {kicker && <div className="mb-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-accent">{kicker}</div>}
          <h1 className="text-[26px] font-semibold tracking-tight text-ink">{title}</h1>
          {lead && <p className="mt-1.5 max-w-3xl text-[14px] leading-relaxed text-ink-3">{lead}</p>}
        </div>
        {actions}
      </header>
      {children}
    </motion.div>
  );
}

export function Panel({ title, note, children, className = "", right }: {
  title?: ReactNode; note?: ReactNode; children: ReactNode; className?: string; right?: ReactNode;
}) {
  return (
    <section className={`rounded-xl border border-line bg-white p-5 shadow-card ${className}`}>
      {(title || right) && (
        <div className="mb-3 flex items-start justify-between gap-3">
          <div>
            {title && <h2 className="text-[15px] font-semibold text-ink">{title}</h2>}
            {note && <p className="mt-0.5 text-[12.5px] leading-snug text-ink-3">{note}</p>}
          </div>
          {right}
        </div>
      )}
      {children}
    </section>
  );
}

export function Metric({ label, value, sub, hint, tone = "ink" }: {
  label: string; value: ReactNode; sub?: ReactNode; hint?: string; tone?: "ink" | "accent" | "warn";
}) {
  const color = tone === "accent" ? "text-accent" : tone === "warn" ? "text-warn" : "text-ink";
  return (
    <div className="min-w-0">
      <div className="flex items-center gap-1 text-[12px] font-medium text-ink-3">
        {label}
        {hint && <span title={hint} className="cursor-help text-ink-3/70"><Info size={12} /></span>}
      </div>
      <div className={`mt-1 font-mono text-[26px] font-medium leading-none tracking-tight ${color}`}>{value}</div>
      {sub && <div className="mt-1.5 text-[12px] leading-snug text-ink-3">{sub}</div>}
    </div>
  );
}

export function Chart({ option, height = 300 }: { option: any; height?: number }) {
  return <ReactECharts option={{ ...baseChart, ...option, tooltip: { ...baseChart.tooltip, ...(option.tooltip || {}) } }}
    style={{ height, width: "100%" }} notMerge opts={{ renderer: "svg" }} />;
}

export function Pill({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "accent" | "warn" | "ink" | "danger" }) {
  const cls = {
    neutral: "bg-canvas text-ink-2 border-line", accent: "bg-accent-soft text-accent-deep border-accent/20",
    warn: "bg-warn-soft text-warn border-warn/25", ink: "bg-ink text-white border-ink",
    danger: "bg-rose-50 text-rose-700 border-rose-200",
  }[tone];
  return <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2 py-[2px] text-[11px] font-medium ${cls}`}>{children}</span>;
}

export function Loading({ error }: { error?: string | null }) {
  if (error) return (
    <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
      <AlertTriangle size={16} /> Could not load data: {error}. Is the API running on port 8000?
    </div>);
  return <div className="flex items-center gap-2 p-8 text-sm text-ink-3"><Loader2 className="animate-spin" size={16} /> Loading…</div>;
}

export function Callout({ children, tone = "info" }: { children: ReactNode; tone?: "info" | "warn" }) {
  return (
    <div className={`flex gap-2.5 rounded-lg border px-3.5 py-2.5 text-[12.5px] leading-relaxed ${tone === "warn"
      ? "border-warn/25 bg-warn-soft text-[#7C3A06]" : "border-line bg-canvas text-ink-2"}`}>
      {tone === "warn" ? <AlertTriangle size={15} className="mt-0.5 shrink-0" /> : <Info size={15} className="mt-0.5 shrink-0" />}
      <div>{children}</div>
    </div>
  );
}

export function Select({ value, onChange, options, label }: {
  value: string; onChange: (v: string) => void; options: { value: string; label: string }[]; label: string;
}) {
  return (
    <label className="flex flex-col gap-1 text-[11.5px] font-medium text-ink-3">
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)}
        className="h-9 min-w-[150px] rounded-lg border border-line bg-white px-2.5 text-[13px] text-ink outline-none focus:border-accent focus:ring-2 focus:ring-accent/15">
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  );
}

export function Table({ cols, rows, dense = false }: { cols: { key: string; label: ReactNode; align?: "right" | "left"; w?: string }[]; rows: any[]; dense?: boolean }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-[12.5px]">
        <thead>
          <tr>{cols.map((c) => (
            <th key={c.key} style={{ width: c.w }} className={`border-b border-ink/80 px-2.5 pb-2 pt-1 text-[11px] font-semibold uppercase tracking-wide text-ink-3 ${c.align === "right" ? "text-right" : "text-left"}`}>{c.label}</th>))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-line/80 hover:bg-canvas/60">
              {cols.map((c) => (
                <td key={c.key} className={`px-2.5 ${dense ? "py-1.5" : "py-2.5"} align-top text-ink-2 ${c.align === "right" ? "text-right font-mono" : ""}`}>{r[c.key]}</td>))}
            </tr>))}
        </tbody>
      </table>
    </div>
  );
}
