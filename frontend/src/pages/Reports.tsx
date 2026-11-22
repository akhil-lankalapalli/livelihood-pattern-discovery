import { Download, FileSpreadsheet, FileText, Lock } from "lucide-react";
import { useMeta } from "../App";
import { Callout, Page, Panel } from "../components/ui";

const ITEMS = [
  { href: "/api/reports/pdf", icon: FileText, title: "Full analytical report (PDF)", desc: "Dataset, preprocessing, baseline, methods, selected algorithm, evaluation, groups and combinations, NSQF recommendations, limitations." },
  { href: "/api/exports/cluster_summary.csv", icon: FileSpreadsheet, title: "Cluster-level summary (CSV)", desc: "One row per discovered group: size, dominant / secondary / distinguishing activities, migration, training, stability." },
  { href: "/api/exports/recommendations.csv", icon: FileSpreadsheet, title: "Group recommendations (CSV)", desc: "Every recommended qualification per group with NQR code, NSQF level, evidence status, confidence, eligibility and validity." },
  { href: "/api/exports/skill_plan.csv", icon: FileSpreadsheet, title: "Skill planning report (CSV)", desc: "Qualifications ranked by estimated trainee households across groups (estimated, not confirmed demand)." },
];

export default function Reports() {
  const meta = useMeta();
  return (
    <Page kicker="Reports" title="Downloadable reports and exports"
      lead="All reports are generated on request from the saved experiment artifacts. No figure is typed by hand.">
      {meta.data_source === "SYNTHETIC_DEMO" && <div className="mb-5"><Callout tone="warn">Exports are stamped with data_source = SYNTHETIC_DEMO and the PDF carries a warning banner, so they cannot be mistaken for findings about real households.</Callout></div>}
      <div className="grid gap-4 md:grid-cols-2">
        {ITEMS.map((it) => (
          <a key={it.href} href={it.href} className="group flex gap-4 rounded-xl border border-line bg-white p-5 shadow-card transition hover:border-accent">
            <div className="grid h-11 w-11 shrink-0 place-items-center rounded-lg bg-accent-soft text-accent"><it.icon size={20} /></div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2"><div className="text-[14px] font-semibold text-ink">{it.title}</div><Download size={16} className="text-ink-3 group-hover:text-accent" /></div>
              <p className="mt-1 text-[12.5px] leading-relaxed text-ink-3">{it.desc}</p>
            </div>
          </a>))}
      </div>
      <Panel className="mt-5" title={<span className="flex items-center gap-2"><Lock size={15} /> Household-level export (restricted)</span>}
        note="Per-household assignments are available only through an authorised API key (header X-API-Key, configured with LIVELIHOOD_ADMIN_KEY). The dashboard shows aggregates only.">
        <code className="rounded bg-canvas px-2 py-1 font-mono text-[12px] text-ink-2">GET /api/exports-restricted/households.csv</code>
      </Panel>
      <Panel className="mt-5" title="Reproducibility">
        <dl className="grid gap-3 text-[12.5px] md:grid-cols-3">
          <div><dt className="text-ink-3">Pipeline version</dt><dd className="font-mono text-ink">{meta.run.pipeline_version}</dd></div>
          <div><dt className="text-ink-3">Random seed</dt><dd className="font-mono text-ink">{meta.run.seed}</dd></div>
          <div><dt className="text-ink-3">Data file</dt><dd className="font-mono text-ink">{meta.run.data_file}</dd></div>
          <div className="md:col-span-3"><dt className="text-ink-3">Data SHA-256</dt><dd className="break-all font-mono text-[11.5px] text-ink">{meta.run.data_sha256}</dd></div>
        </dl>
      </Panel>
    </Page>
  );
}
