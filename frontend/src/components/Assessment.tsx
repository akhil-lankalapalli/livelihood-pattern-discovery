import { motion } from "framer-motion";
import { ArrowRight, ExternalLink } from "lucide-react";
import { actLabel, useMeta } from "../App";
import { groupColor, num, pct } from "../lib/format";
import { Callout, Pill } from "./ui";

export function RecCard({ r }: { r: any }) {
  return (
    <div className="rounded-lg border border-line bg-white p-3.5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-[13.5px] font-semibold text-ink">{r.qualification}</div>
          <div className="mt-0.5 font-mono text-[11px] text-ink-3">{r.nqr_code}</div>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Pill tone="ink">NSQF {r.nsqf_level}</Pill>
          <Pill tone={r.evidence_status === "Data-supported" ? "accent" : "warn"}>{r.evidence_status}</Pill>
          <Pill>{r.confidence} confidence</Pill>
        </div>
      </div>
      <p className="mt-2 text-[12.5px] leading-relaxed text-ink-2">{r.reason}</p>
      <div className="mt-2 grid gap-x-4 gap-y-1 text-[11.5px] text-ink-3 sm:grid-cols-2">
        <div><span className="text-ink-2">Sector:</span> {r.sector} · {r.awarding_body}</div>
        <div><span className="text-ink-2">Duration:</span> {r.hours ? `${r.hours} hours` : "see NQR"}</div>
        <div><span className="text-ink-2">Entry:</span> {r.entry_requirement}</div>
        <div><span className="text-ink-2">Occupation:</span> {r.occupation || "–"}</div>
        {r.eligible_household_share !== null && r.eligible_household_share !== undefined &&
          <div><span className="text-ink-2">Meets entry requirement:</span> {pct(r.eligible_household_share)}</div>}
        <div><span className="text-ink-2">Training provider:</span> not verified – check Skill India Digital Hub</div>
      </div>
      {r.validity_note && <div className="mt-2 text-[11.5px] font-medium text-warn">{r.validity_note}</div>}
      {r.eligibility_note && <div className="mt-1 text-[11.5px] font-medium text-warn">{r.eligibility_note}</div>}
      <a href={r.source_url} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 text-[11.5px] font-medium text-accent hover:underline">
        Verify on NQR (retrieved {r.retrieved_on}) <ExternalLink size={11} />
      </a>
    </div>
  );
}

export default function AssessmentView({ a, activities }: { a: any; activities: string[] }) {
  const meta = useMeta();
  const conv = a.conventional, disc = a.discovered;
  const share = Object.entries(disc.effort_share as Record<string, number>).sort((x, y) => y[1] - x[1]);
  return (
    <div className="space-y-4">
      <div className="grid items-stretch gap-3 md:grid-cols-[1fr_auto_1.35fr]">
        <motion.div initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} className="rounded-xl border border-line bg-canvas p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-3">1 · Conventional grouping</div>
          <div className="mt-2 text-[20px] font-semibold text-ink">{conv.sector}</div>
          <div className="text-[12px] text-ink-3">from primary occupation: {actLabel(meta, conv.primary_occupation)}</div>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {activities.map((x) => {
              const hidden = conv.activities_hidden_by_sector_label.includes(x);
              return <span key={x} className={`rounded-md px-2 py-0.5 text-[11.5px] ${hidden ? "bg-white text-ink-3 line-through decoration-rose-400" : "bg-ink text-white"}`}>{actLabel(meta, x)}</span>;
            })}
          </div>
          <p className="mt-3 text-[12px] leading-relaxed text-ink-2">{conv.explanation}</p>
        </motion.div>
        <div className="hidden items-center md:flex"><ArrowRight className="text-ink-3" /></div>
        <motion.div initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 }}
          className="rounded-xl border-2 p-4" style={{ borderColor: groupColor(disc.group) }}>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-3">2 · Discovered livelihood group</div>
          <div className="mt-2 flex items-center gap-2">
            <span className="h-3 w-3 rounded-sm" style={{ background: groupColor(disc.group) }} />
            <span className="text-[20px] font-semibold text-ink">G{disc.group + 1} · {disc.group_name}</span>
          </div>
          <div className="text-[12px] text-ink-3">{disc.group_households.toLocaleString("en-IN")} households share this pattern · confidence <b className="text-ink-2">{disc.confidence}</b> (margin {num(disc.assignment_margin, 2)}) · next closest: G{disc.runner_up.group + 1}</div>
          <div className="mt-3 space-y-1.5">
            {share.map(([k, v]) => (
              <div key={k} className="grid grid-cols-[120px_1fr_44px] items-center gap-2 text-[12px]">
                <span className="truncate text-ink-2">{actLabel(meta, k)}</span>
                <div className="h-2 rounded-full bg-canvas"><div className="h-2 rounded-full" style={{ width: `${v * 100}%`, background: groupColor(disc.group) }} /></div>
                <span className="text-right font-mono text-ink-3">{pct(v)}</span>
              </div>))}
          </div>
          {disc.atypical && <div className="mt-2"><Pill tone="warn">Atypical: far from the group centre – review manually</Pill></div>}
          {disc.assumption && <p className="mt-2 text-[11.5px] text-warn">{disc.assumption}</p>}
          {disc.data_source_of_groups === "SYNTHETIC_DEMO" &&
            <p className="mt-2 text-[11px] text-ink-3">Groups were learnt from synthetic demonstration data.</p>}
        </motion.div>
      </div>
      <div>
        <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-ink-3">3 · NSQF-aligned recommendations for this household</div>
        <div className="grid gap-3 lg:grid-cols-2">{a.recommendations.slice(0, 6).map((r: any) => <RecCard key={r.nqr_id} r={r} />)}</div>
        <div className="mt-3"><Callout>{a.disclaimer}</Callout></div>
      </div>
    </div>
  );
}
