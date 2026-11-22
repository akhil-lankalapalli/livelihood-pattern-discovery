import { ExternalLink } from "lucide-react";
import { useMemo, useState } from "react";
import { useMeta } from "../App";
import { RecCard } from "../components/Assessment";
import { Callout, Chart, Loading, Page, Panel, Pill, Table } from "../components/ui";
import { useApi } from "../lib/api";
import { ACCENT, GRID, MUTED, groupColor, int } from "../lib/format";

export default function Skills() {
  const meta = useMeta();
  const { data: r, error } = useApi("/api/recommendations");
  const [g, setG] = useState(0);
  const plan = useMemo(() => {
    if (!r) return [];
    const rows = r.training_plan.map((q: any) => {
      const supported = q.evidence.includes("Data-supported");
      return { ...q, supported, score: q.estimated_trainee_households * (supported ? 1 : 0.5) * (q.currently_valid_on_nqr === false ? 0.5 : 1) };
    });
    const sorted = [...rows].sort((a, b) => b.score - a.score);
    const cut = sorted[Math.floor(sorted.length / 3)]?.score ?? 0;
    return sorted.map((q) => ({ ...q, priority: q.supported && q.currently_valid_on_nqr !== false && q.score >= cut ? "High" : q.supported ? "Medium" : "Validate first" }));
  }, [r]);
  if (!r) return <Page title="Skill Recommendations"><Loading error={error} /></Page>;

  const levels: Record<string, number> = {};
  plan.forEach((q: any) => (levels[q.nsqf_level] = (levels[q.nsqf_level] || 0) + q.estimated_trainee_households));
  const regions = Array.from(new Set(r.profiles.flatMap((p: any) => Object.keys(p.regions)))) as string[];
  const regionDemand = regions.map((reg) => r.groups.map((grp: any) => {
    const prof = r.profiles.find((p: any) => p.group === grp.group);
    const est = grp.recommendations.reduce((s: number, x: any) => s + (x.estimated_trainee_households || 0), 0);
    return Math.round(est * (prof.regions[reg] || 0));
  }));
  const sel = r.groups.find((x: any) => x.group === g);

  return (
    <Page kicker="Skill planning" title="NSQF-aligned skilling plan"
      lead="Each qualification is a verified record from the National Qualifications Register, linked to the livelihood activities that dominate a discovered group. Demand figures are estimates from livelihood patterns, never confirmed demand.">
      <div className="mb-5"><Callout tone="warn">Estimated trainee households = households in a group that practise the linked activity. They are not enrolments and not confirmed demand. Training providers are not verified here; check accredited centres on Skill India Digital Hub. Recommendations do not guarantee employment.</Callout></div>
      <div className="grid gap-5 xl:grid-cols-3">
        <Panel className="xl:col-span-2" title="Where training is most needed (estimated)" note="Top qualifications by estimated households; teal = data-supported, amber = needs local validation">
          <Chart height={360} option={{
            grid: { left: 4, right: 46, top: 4, bottom: 4, containLabel: true },
            yAxis: { type: "category", inverse: true, data: plan.slice(0, 12).map((q: any) => `${q.qualification} · L${q.nsqf_level}`), axisLabel: { fontSize: 10.5, width: 270, overflow: "truncate", color: "#33415C" }, axisTick: { show: false }, axisLine: { show: false } },
            xAxis: { type: "value", show: false },
            tooltip: { trigger: "axis" },
            series: [{ type: "bar", barWidth: 12, data: plan.slice(0, 12).map((q: any) => ({ value: q.estimated_trainee_households, itemStyle: { color: q.supported ? ACCENT : "#D08C45", borderRadius: 3 } })), label: { show: true, position: "right", color: MUTED, fontSize: 11, formatter: (p: any) => int(p.value) } }],
          }} />
        </Panel>
        <div className="space-y-5">
          <Panel title="NSQF level mix" note="Estimated households by entry level of recommended qualifications">
            <Chart height={150} option={{
              grid: { left: 4, right: 4, top: 10, bottom: 4, containLabel: true },
              xAxis: { type: "category", data: Object.keys(levels).sort().map((l) => `L${l}`), axisTick: { show: false }, axisLine: { lineStyle: { color: GRID } } },
              yAxis: { type: "value", show: false }, tooltip: { trigger: "axis" },
              series: [{ type: "bar", barWidth: "50%", data: Object.keys(levels).sort().map((l) => levels[l]), itemStyle: { color: "#33415C", borderRadius: [3, 3, 0, 0] } }],
            }} />
          </Panel>
          <Panel title="Estimated need by region" note="Group estimates split by each group's regional share">
            <Chart height={170} option={{
              grid: { left: 4, right: 4, top: 4, bottom: 4, containLabel: true },
              yAxis: { type: "category", data: regions, axisTick: { show: false }, axisLine: { show: false } },
              xAxis: { type: "value", show: false }, tooltip: { trigger: "axis" },
              series: r.groups.map((grp: any, k: number) => ({ name: `G${grp.group + 1}`, type: "bar", stack: "s", barWidth: 13, itemStyle: { color: groupColor(grp.group) }, data: regionDemand.map((row) => row[k]) })),
            }} />
          </Panel>
        </div>
      </div>

      <Panel className="mt-5" title="Training prioritisation" note="Priority = estimated households, halved if the evidence needs local validation or the NQR validity has lapsed. High = top third, data-supported and currently valid.">
        <Table cols={[
          { key: "q", label: "Qualification", w: "30%" }, { key: "lvl", label: "NSQF", align: "right" }, { key: "sector", label: "Sector" },
          { key: "groups", label: "Groups" }, { key: "est", label: "Est. households", align: "right" }, { key: "ev", label: "Evidence" },
          { key: "valid", label: "NQR validity" }, { key: "pri", label: "Priority" }]}
          rows={plan.map((q: any) => ({
            q: <a href={q.source_url} target="_blank" rel="noreferrer" className="group inline-flex flex-col"><span className="font-medium text-ink group-hover:text-accent">{q.qualification} <ExternalLink size={10} className="inline" /></span><span className="font-mono text-[10.5px] text-ink-3">{q.nqr_code}</span></a>,
            lvl: q.nsqf_level, sector: q.sector,
            groups: <div className="flex flex-wrap gap-1">{q.groups.map((n: string) => { const gg = meta.groups.find((x) => x.name === n); return <span key={n} title={n} className="rounded px-1.5 text-[10.5px] text-white" style={{ background: groupColor(gg?.group ?? 0) }}>G{(gg?.group ?? 0) + 1}</span>; })}</div>,
            est: int(q.estimated_trainee_households),
            ev: q.evidence.map((e: string) => <Pill key={e} tone={e === "Data-supported" ? "accent" : "warn"}>{e}</Pill>),
            valid: q.currently_valid_on_nqr === false ? <Pill tone="danger">expired</Pill> : <Pill>valid</Pill>,
            pri: <span className={q.priority === "High" ? "font-semibold text-accent" : q.priority === "Medium" ? "text-ink-2" : "text-warn"}>{q.priority}</span>,
          }))} />
      </Panel>

      <Panel className="mt-5" title="Recommendations by group" note="Why each qualification is suggested, with eligibility and validity">
        <div className="mb-4 flex flex-wrap gap-2">
          {r.groups.map((x: any) => (
            <button key={x.group} onClick={() => setG(x.group)} className={`rounded-lg border px-3 py-1.5 text-[12.5px] ${g === x.group ? "border-ink bg-ink text-white" : "border-line text-ink-2 hover:bg-canvas"}`}>G{x.group + 1} · {x.name}</button>))}
        </div>
        {sel && <>
          <div className="mb-3 grid gap-2 md:grid-cols-2">
            {sel.skill_gaps.map((s: any, i: number) => <Callout key={i}><b>{s.gap}.</b> {s.implication}</Callout>)}
          </div>
          <div className="grid gap-3 lg:grid-cols-2">{sel.recommendations.map((x: any) => <RecCard key={x.nqr_id} r={x} />)}</div>
          <p className="mt-3 text-[11.5px] text-ink-3">Missing information: {sel.missing_information.join("; ")}. {sel.disclaimer}</p>
        </>}
      </Panel>
    </Page>
  );
}
