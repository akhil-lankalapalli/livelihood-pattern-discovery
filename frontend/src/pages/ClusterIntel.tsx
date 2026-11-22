import { useState } from "react";
import { actLabel, useMeta } from "../App";
import { Callout, Chart, Loading, Metric, Page, Panel, Pill, Table } from "../components/ui";
import { useApi } from "../lib/api";
import { ACCENT, GRID, MUTED, groupColor, int, num, pct } from "../lib/format";

const EDU = ["none", "primary", "middle", "secondary", "higher_secondary", "graduate"];
const EDU_S: Record<string, string> = { none: "None", primary: "Primary", middle: "Middle", secondary: "Class 10", higher_secondary: "Class 12", graduate: "Graduate" };

export default function ClusterIntel() {
  const meta = useMeta();
  const { data: c, error } = useApi("/api/clusters");
  const { data: recs } = useApi("/api/recommendations");
  const [sel, setSel] = useState(0);
  const { data: dsel } = useApi(`/api/discovery?group=${sel}`);
  if (!c) return <Page title="Cluster Intelligence"><Loading error={error} /></Page>;
  const P = c.profiles as any[];
  const ids = meta.activities.map((a) => a.id);
  const p = P.find((x) => x.group === sel) ?? P[0];
  const gaps = recs?.groups.find((g: any) => g.group === p.group);
  const topActs = ids.filter((a) => p.activity_prevalence[a] >= 0.05).sort((a, b) => p.activity_lift[b] - p.activity_lift[a]);

  return (
    <Page kicker="Cluster intelligence" title="What defines each livelihood group"
      lead="Each group was discovered from data; names are generated from the activities that dominate it. Select a group to inspect its activity combinations, seasonality, education, skills and how confident the assignment is.">
      <div className="mb-5 flex flex-wrap gap-2">
        {P.map((g) => (
          <button key={g.group} onClick={() => setSel(g.group)}
            className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-left transition ${sel === g.group ? "border-ink bg-white shadow-card" : "border-line bg-white/60 hover:bg-white"}`}>
            <span className="h-2.5 w-2.5 rounded-sm" style={{ background: groupColor(g.group) }} />
            <span className="text-[12.5px] font-semibold text-ink">G{g.group + 1}</span>
            <span className="max-w-[210px] truncate text-[12.5px] text-ink-2">{g.name}</span>
            <span className="font-mono text-[11.5px] text-ink-3">{int(g.households)}</span>
          </button>))}
      </div>

      <div className="grid gap-5 xl:grid-cols-5">
        <Panel className="xl:col-span-3" title="Activity composition by group" note="Share of each group's households practising the activity. Darker = more common.">
          <Chart height={360} option={{
            grid: { left: 4, right: 8, top: 4, bottom: 4, containLabel: true },
            tooltip: { formatter: (q: any) => `G${q.value[1] + 1} · ${actLabel(meta, ids[q.value[0]])}: <b>${pct(q.value[2], 0)}</b>` },
            xAxis: { type: "category", data: ids.map((a) => actLabel(meta, a)), axisLabel: { rotate: 45, fontSize: 10, color: MUTED }, axisTick: { show: false }, axisLine: { show: false } },
            yAxis: { type: "category", inverse: true, data: P.map((g) => `G${g.group + 1} ${g.name}`), axisLabel: { fontSize: 10.5, width: 190, overflow: "truncate", color: "#33415C" }, axisTick: { show: false }, axisLine: { show: false } },
            visualMap: { show: false, min: 0, max: 1, inRange: { color: ["#F6F7F9", "#B9DDD8", ACCENT, "#0B3F3B"] } },
            series: [{ type: "heatmap", data: P.flatMap((g, i) => ids.map((a, j) => [j, i, g.activity_prevalence[a]])),
              label: { show: true, formatter: (q: any) => (q.value[2] >= 0.25 ? Math.round(q.value[2] * 100) : ""), fontSize: 9.5, color: "#fff" },
              itemStyle: { borderColor: "#fff", borderWidth: 1.5 } }],
          }} />
        </Panel>
        <Panel className="xl:col-span-2" title="How similar are the groups?" note="Cosine similarity of mean activity mixes (1 = identical)">
          <Chart height={360} option={{
            grid: { left: 4, right: 8, top: 4, bottom: 4, containLabel: true },
            xAxis: { type: "category", data: P.map((g) => `G${g.group + 1}`), axisTick: { show: false }, axisLine: { show: false } },
            yAxis: { type: "category", inverse: true, data: P.map((g) => `G${g.group + 1}`), axisTick: { show: false }, axisLine: { show: false } },
            visualMap: { show: false, min: 0, max: 1, inRange: { color: ["#F6F7F9", "#C9D2E3", "#33415C"] } },
            tooltip: { formatter: (q: any) => `G${q.value[0] + 1} vs G${q.value[1] + 1}: ${num(q.value[2], 2)}` },
            series: [{ type: "heatmap", data: c.similarity.flatMap((r: number[], i: number) => r.map((v, j) => [j, i, v])), label: { show: true, formatter: (q: any) => num(q.value[2], 2), fontSize: 10, color: "#14213D" }, itemStyle: { borderColor: "#fff", borderWidth: 2 } }],
          }} />
        </Panel>
      </div>

      <Panel className="mt-5" title={<span className="flex items-center gap-2"><span className="h-3 w-3 rounded-sm" style={{ background: groupColor(p.group) }} />G{p.group + 1} · {p.name}</span>}
        note={`${int(p.households)} households (${num(p.pct_households, 1)}% of all). The name is generated from dominant activities; it is a description, not a verified social or economic category.`}>
        <div className="grid grid-cols-2 gap-5 border-b border-line pb-5 md:grid-cols-3 xl:grid-cols-6">
          <Metric label="Mean activities / household" value={num(p.mean_activities, 2)} />
          <Metric label="Livelihood diversity" value={num(p.mean_entropy, 2)} hint="Normalised entropy of the effort mix: 0 = one activity, 1 = evenly spread" />
          <Metric label="Seasonal migration" value={pct(p.seasonal_migration_pct / 100)} />
          <Metric label="Any vocational training" value={pct(p.vocational_training_pct / 100)} />
          <Metric label="Cluster-wise stability" value={num(p.confidence.clusterwise_stability_jaccard, 2)} tone={p.confidence.clusterwise_stability_jaccard >= 0.75 ? "accent" : "warn"} hint="Mean best-match Jaccard of this group across bootstrap re-fits (Hennig 2007). ≥0.75 = stable." />
          <Metric label="Atypical members" value={pct(p.confidence.atypical_pct / 100, 1)} sub={`mean margin ${num(p.confidence.mean_assignment_margin, 2)}`} />
        </div>
        <div className="mt-5 grid gap-6 xl:grid-cols-3">
          <div>
            <h3 className="mb-2 text-[13px] font-semibold text-ink">Activity profile</h3>
            <div className="mb-3 flex flex-wrap gap-1.5">
              {p.dominant_activities.map((a: string) => <Pill key={a} tone="ink">Dominant · {actLabel(meta, a)}</Pill>)}
              {p.secondary_activities.map((a: string) => <Pill key={a} tone="accent">Secondary · {actLabel(meta, a)}</Pill>)}
            </div>
            <Table dense cols={[{ key: "a", label: "Activity" }, { key: "prev", label: "In group", align: "right" }, { key: "lift", label: "Lift", align: "right" }, { key: "inc", label: "Income share", align: "right" }, { key: "mo", label: "Months", align: "right" }]}
              rows={topActs.slice(0, 8).map((a) => ({
                a: <span className={p.distinguishing_activities.includes(a) ? "font-semibold text-ink" : ""}>{actLabel(meta, a)}{p.distinguishing_activities.includes(a) && <span className="ml-1 text-accent">●</span>}</span>,
                prev: pct(p.activity_prevalence[a]), lift: `${num(p.activity_lift[a], 1)}×`,
                inc: p.income_share_mean[a] === null ? "–" : pct(p.income_share_mean[a]), mo: p.mean_months_by_activity[a] ?? "–",
              }))} />
            <p className="mt-2 text-[11px] text-ink-3">● significantly over-represented vs other households (Fisher exact, Holm p&lt;0.01, lift ≥1.5). Income share from {int(p.income_data_households)} households that reported income.</p>
          </div>
          <div>
            <h3 className="mb-2 text-[13px] font-semibold text-ink">Most common combinations</h3>
            <div className="space-y-1.5">
              {p.top_combinations.map((t: any, i: number) => (
                <div key={i} className="grid grid-cols-[1fr_auto] items-center gap-2">
                  <div className="flex flex-wrap gap-1">{t.activities.map((a: string) => <span key={a} className="rounded bg-canvas px-1.5 py-0.5 text-[11.5px] text-ink-2">{actLabel(meta, a)}</span>)}</div>
                  <span className="font-mono text-[11.5px] text-ink-3">{t.pct}%</span>
                </div>))}
            </div>
            <h3 className="mb-1 mt-5 text-[13px] font-semibold text-ink">Within-group co-occurrence</h3>
            {dsel?.cooccurrence ? <Chart height={210} option={(() => {
              const keep = ids.map((a, i) => [a, i] as const).filter(([a]) => p.activity_prevalence[a] >= 0.1);
              return {
                grid: { left: 4, right: 4, top: 4, bottom: 4, containLabel: true },
                xAxis: { type: "category", data: keep.map(([a]) => actLabel(meta, a)), axisLabel: { rotate: 40, fontSize: 9.5, color: MUTED }, axisTick: { show: false }, axisLine: { show: false } },
                yAxis: { type: "category", data: keep.map(([a]) => actLabel(meta, a)), axisLabel: { fontSize: 9.5, color: MUTED }, axisTick: { show: false }, axisLine: { show: false } },
                visualMap: { show: false, min: 0, max: dsel.n, inRange: { color: ["#F6F7F9", groupColor(p.group)] } },
                tooltip: { formatter: (q: any) => `${q.value[2]} households` },
                series: [{ type: "heatmap", data: keep.flatMap(([, i], y) => keep.map(([, j], x) => [x, y, dsel.cooccurrence[i][j]])), itemStyle: { borderColor: "#fff", borderWidth: 1 } }],
              };
            })()} /> : <Loading />}
          </div>
          <div>
            <h3 className="mb-2 text-[13px] font-semibold text-ink">Education and existing skills</h3>
            <Chart height={150} option={{
              grid: { left: 4, right: 30, top: 0, bottom: 0, containLabel: true },
              yAxis: { type: "category", inverse: true, data: EDU.map((e) => EDU_S[e]), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { fontSize: 10.5 } },
              xAxis: { type: "value", show: false, max: 1 },
              series: [{ type: "bar", barWidth: 9, data: EDU.map((e) => p.education_distribution[e]), itemStyle: { color: "#33415C", borderRadius: 2 }, label: { show: true, position: "right", formatter: (q: any) => pct(q.value), fontSize: 10, color: MUTED } }],
            }} />
            <div className="mt-2 flex flex-wrap gap-1.5">
              {Object.entries(p.existing_skills).slice(0, 5).map(([k, v]: any) => <Pill key={k}>{k} · {pct(v)}</Pill>)}
            </div>
            <h3 className="mb-2 mt-4 text-[13px] font-semibold text-ink">Skill gaps supported by data</h3>
            <ul className="space-y-2">
              {gaps?.skill_gaps.map((g: any, i: number) => (
                <li key={i} className="text-[12px] leading-snug"><span className="text-ink">{g.gap}.</span> <span className="text-ink-3">{g.implication}</span></li>))}
            </ul>
            {gaps && <p className="mt-3 text-[11px] text-ink-3">Not in the data: {gaps.missing_information.join("; ")}.</p>}
          </div>
        </div>
      </Panel>
      <div className="mt-5"><Callout>Group distribution by size: {P.map((g) => `G${g.group + 1} ${pct(g.pct_households / 100)}`).join(" · ")}. {c.atypical_households} households are flagged atypical (far from their group centre) instead of being silently forced into a group.</Callout></div>
    </Page>
  );
}
