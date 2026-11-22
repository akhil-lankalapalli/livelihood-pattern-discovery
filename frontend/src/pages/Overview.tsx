import { actLabel, groupName, useMeta } from "../App";
import { Callout, Chart, Loading, Metric, Page, Panel } from "../components/ui";
import { useApi } from "../lib/api";
import { ACCENT, GRID, MUTED, groupColor, int, num, pct } from "../lib/format";

export default function Overview() {
  const meta = useMeta();
  const { data: o, error } = useApi("/api/overview");
  const { data: d } = useApi("/api/discovery");
  if (!o) return <Page title="Overview"><Loading error={error} /></Page>;

  const prev = Object.entries(o.activity_prevalence as Record<string, number>).sort((a, b) => b[1] - a[1]);
  const sectors = Object.entries(o.primary_occupation_distribution as Record<string, number>);
  const nodes = [
    ...sectors.map(([s]) => ({ name: s, itemStyle: { color: "#94A3B8" } })),
    ...o.group_sizes.map((g: any) => ({ name: `G${g.group + 1} · ${g.name}`, itemStyle: { color: groupColor(g.group) } })),
  ];
  const links: any[] = [];
  if (d?.baseline_vs_group) {
    for (const [s, row] of Object.entries(d.baseline_vs_group as Record<string, Record<string, number>>)) {
      for (const [g, v] of Object.entries(row)) if (v > 0) links.push({ source: s, target: `G${+g + 1} · ${groupName(meta, +g)}`, value: v });
    }
  }
  const nAct = Object.entries(o.activities_per_household_distribution as Record<string, number>);

  return (
    <Page kicker="Overview" title="How households actually earn"
      lead={<>Households are grouped by their <b>complete combination</b> of livelihood activities using unsupervised clustering,
        and compared with the conventional single-occupation view.</>}>
      {o.data_source === "SYNTHETIC_DEMO" && (
        <div className="mb-5"><Callout tone="warn">Every number on this platform is computed from the <b>synthetic demonstration dataset</b>.
          It shows that the pipeline works end to end. It is not evidence about real households or SC communities.</Callout></div>)}

      <Panel className="mb-5">
        <div className="grid grid-cols-2 gap-x-6 gap-y-5 md:grid-cols-4 xl:grid-cols-7">
          <Metric label="Households analysed" value={int(o.households)} sub="after de-duplication and validation" />
          <Metric label="Livelihood activities" value={`${o.activities_observed}/${o.activities_tracked}`} sub="observed / tracked" />
          <Metric label="Discovered groups" value={o.groups} tone="accent" sub={o.method} />
          <Metric label="Activities per household" value={num(o.avg_activities_per_household, 2)} sub={`${pct(o.multi_activity_pct / 100)} have 2 or more`} />
          <Metric label="Distinct combinations" value={int(o.distinct_combinations)} sub="unique activity sets" />
          <Metric label="Activity coverage" value={pct(o.coverage_model)} tone="accent"
            hint="Share of each household's activities that are typical (≥40% prevalence) of the group it is placed in."
            sub={<>baseline {pct(o.coverage_baseline)}</>} />
          <Metric label="Training pathways" value={o.training_pathways} sub="NSQF qualifications mapped" />
        </div>
      </Panel>

      <div className="grid gap-5 xl:grid-cols-5">
        <Panel className="xl:col-span-3" title="One household, two lenses"
          note="Left: grouping by primary occupation only. Right: groups discovered from the full activity mix. Ribbons show how each conventional category splits.">
          {links.length ? <Chart height={420} option={{
            tooltip: { trigger: "item", formatter: (p: any) => p.dataType === "edge" ? `${p.data.source} → ${p.data.target}<br/><b>${p.data.value}</b> households` : p.name },
            series: [{ type: "sankey", left: 4, right: 230, top: 8, bottom: 8, nodeWidth: 12, nodeGap: 10, emphasis: { focus: "adjacency" },
              data: nodes, links, label: { fontSize: 11.5, color: "#14213D", width: 215, overflow: "break", lineHeight: 14 }, lineStyle: { color: "gradient", opacity: 0.28, curveness: 0.5 } }],
          }} /> : <Loading />}
        </Panel>
        <div className="space-y-5 xl:col-span-2">
          <Panel title="Most households combine activities" note="Number of livelihood activities per household">
            <Chart height={170} option={{
              xAxis: { type: "category", data: nAct.map(([k]) => k), axisLine: { lineStyle: { color: GRID } }, axisTick: { show: false } },
              yAxis: { type: "value", splitLine: { lineStyle: { color: GRID } }, axisLabel: { color: MUTED } },
              tooltip: { trigger: "axis" },
              series: [{ type: "bar", data: nAct.map(([k, v]) => ({ value: v, itemStyle: { color: +k >= 2 ? ACCENT : "#A7B0BE" } })), barWidth: "58%", itemStyle: { borderRadius: [3, 3, 0, 0] } }],
            }} />
          </Panel>
          <Panel title="Primary occupation hides secondary work" note="Share of households practising each activity">
            <Chart height={200} option={{
              grid: { left: 4, right: 30, top: 4, bottom: 4, containLabel: true },
              yAxis: { type: "category", inverse: true, data: prev.slice(0, 8).map(([a]) => actLabel(meta, a)), axisLine: { show: false }, axisTick: { show: false } },
              xAxis: { type: "value", max: 1, show: false },
              tooltip: { trigger: "axis", valueFormatter: (v: number) => pct(v, 1) },
              series: [{ type: "bar", data: prev.slice(0, 8).map(([, v]) => v), barWidth: 12, itemStyle: { color: ACCENT, borderRadius: 3 },
                label: { show: true, position: "right", formatter: (p: any) => pct(p.value), color: MUTED, fontSize: 11 } }],
            }} />
          </Panel>
        </div>
      </div>

      <div className="mt-5 grid gap-5 md:grid-cols-3">
        <Panel title="Group quality vs baseline" note="Common-space silhouette (−1 to 1)">
          <div className="flex items-end gap-8">
            <Metric label="Discovered groups" value={num(o.silhouette, 3)} tone="accent" />
            <Metric label="Primary occupation" value={num(o.baseline_silhouette, 3)} />
          </div>
          <p className="mt-3 text-[12px] text-ink-3">Full comparison on every metric, including where the baseline wins, is on Model Evaluation.</p>
        </Panel>
        <Panel title="Stability" note="Agreement across 30 bootstrap re-fits (ARI, 0 to 1)">
          <Metric label="Bootstrap ARI" value={num(o.bootstrap_ari, 3)} tone={o.bootstrap_ari >= 0.75 ? "accent" : "warn"}
            sub={o.bootstrap_ari >= 0.75 ? "Groups re-appear consistently" : "Groups are not stable"} />
        </Panel>
        <Panel title="Not forced into a group" note="Households far from every group centre are flagged">
          <Metric label="Atypical households" value={int(o.atypical_households)} sub={`${pct(o.atypical_households / o.households, 1)} of households · shown separately on maps`} />
        </Panel>
      </div>
    </Page>
  );
}
