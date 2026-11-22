import { useMemo, useState } from "react";
import { actLabel, groupName, useMeta } from "../App";
import { Callout, Chart, Loading, Page, Panel, Select } from "../components/ui";
import { useApi } from "../lib/api";
import { ACCENT, GRID, MUTED, groupColor, int, pct } from "../lib/format";

export default function Discovery() {
  const meta = useMeta();
  const [f, setF] = useState({ region: "", block: "", education: "", activity: "", group: "", projection: "umap" });
  const qs = useMemo(() => new URLSearchParams(Object.entries(f).filter(([, v]) => v !== "")).toString(), [f]);
  const { data: d, error } = useApi(`/api/discovery?${qs}`);
  const set = (k: string) => (v: string) => setF((x) => ({ ...x, [k]: v, ...(k === "region" ? { block: "" } : {}) }));
  const ids: string[] = d?.activity_ids ?? [];

  return (
    <Page kicker="Livelihood discovery" title="Which activities travel together"
      lead="Explore the activity combinations households actually report, how often activities co-occur, and where each discovered group sits. Use the filters to focus on a geography, education level, activity or group.">
      <Panel className="mb-5">
        <div className="flex flex-wrap items-end gap-3">
          <Select label="Region" value={f.region} onChange={set("region")} options={[{ value: "", label: "All regions" }, ...meta.regions.map((r) => ({ value: r, label: r }))]} />
          <Select label="Block" value={f.block} onChange={set("block")} options={[{ value: "", label: f.region ? "All blocks" : "Pick a region" }, ...(f.region ? meta.blocks[f.region] : []).map((b) => ({ value: b, label: b }))]} />
          <Select label="Highest education" value={f.education} onChange={set("education")} options={[{ value: "", label: "Any" }, ...meta.education_levels.map((e) => ({ value: e, label: e.replace("_", " ") }))]} />
          <Select label="Includes activity" value={f.activity} onChange={set("activity")} options={[{ value: "", label: "Any" }, ...meta.activities.map((a) => ({ value: a.id, label: a.short }))]} />
          <Select label="Group" value={f.group} onChange={set("group")} options={[{ value: "", label: "All groups" }, ...meta.groups.map((g) => ({ value: String(g.group), label: `G${g.group + 1} · ${g.name}` }))]} />
          <Select label="Projection" value={f.projection} onChange={set("projection")} options={[{ value: "umap", label: "UMAP" }, { value: "pca", label: "PCA" }]} />
          {d && <div className="ml-auto pb-1.5 text-[12.5px] text-ink-3"><b className="font-mono text-ink">{int(d.n)}</b> households match</div>}
        </div>
      </Panel>
      {!d ? <Loading error={error} /> : d.n === 0 ? <Callout>No households match these filters.</Callout> : (
        <>
          <div className="grid gap-5 xl:grid-cols-2">
            <Panel title="Activity co-occurrence" note="Cell = households doing both activities. Diagonal = households doing that activity.">
              <Chart height={440} option={{
                grid: { left: 4, right: 10, top: 4, bottom: 4, containLabel: true },
                tooltip: { formatter: (p: any) => `${actLabel(meta, ids[p.value[1]])} + ${actLabel(meta, ids[p.value[0]])}<br/><b>${p.value[2]}</b> households` },
                xAxis: { type: "category", data: ids.map((a) => actLabel(meta, a)), axisLabel: { rotate: 50, fontSize: 10, color: MUTED }, axisTick: { show: false }, axisLine: { show: false } },
                yAxis: { type: "category", data: ids.map((a) => actLabel(meta, a)), axisLabel: { fontSize: 10.5, color: MUTED }, axisTick: { show: false }, axisLine: { show: false } },
                visualMap: { show: false, min: 0, max: Math.max(...d.cooccurrence.flatMap((r: number[], i: number) => r.filter((_, j) => j !== i))), inRange: { color: ["#F6F7F9", "#9CCFC9", ACCENT, "#0B3F3B"] } },
                series: [{ type: "heatmap", data: d.cooccurrence.flatMap((r: number[], i: number) => r.map((v, j) => [j, i, v])), itemStyle: { borderColor: "#fff", borderWidth: 1 } }],
              }} />
            </Panel>
            <Panel title="Most common exact combinations" note="Households with exactly this set of activities">
              <Chart height={440} option={{
                grid: { left: 4, right: 40, top: 4, bottom: 4, containLabel: true },
                yAxis: { type: "category", inverse: true, data: d.combinations.slice(0, 14).map((c: any) => c.activities.map((a: string) => actLabel(meta, a)).join(" + ")), axisLabel: { fontSize: 10.5, color: "#33415C", width: 260, overflow: "truncate" }, axisTick: { show: false }, axisLine: { show: false } },
                xAxis: { type: "value", show: false },
                tooltip: { trigger: "axis" },
                series: [{ type: "bar", data: d.combinations.slice(0, 14).map((c: any) => ({ value: c.households, itemStyle: { color: c.activities.length > 1 ? ACCENT : "#A7B0BE" } })), barWidth: 11, itemStyle: { borderRadius: 3 }, label: { show: true, position: "right", color: MUTED, fontSize: 11 } }],
              }} />
            </Panel>
          </div>
          <div className="mt-5 grid gap-5 xl:grid-cols-5">
            <Panel className="xl:col-span-3" title={`Household map (${d.projection.toUpperCase()} projection)`}
              note="Exploratory 2-D projection of the activity-mix space. Visual separation here is NOT evidence of cluster quality; see Model Evaluation.">
              <Chart height={420} option={{
                grid: { left: 4, right: 4, top: 4, bottom: 4 },
                xAxis: { show: false, scale: true }, yAxis: { show: false, scale: true },
                tooltip: { formatter: (p: any) => p.value[3] ? "Atypical household (far from its group centre)" : `G${p.value[2] + 1} · ${groupName(meta, p.value[2])}` },
                legend: { bottom: 0, itemWidth: 10, itemHeight: 10, textStyle: { fontSize: 11 } },
                series: [...meta.groups.map((g) => ({
                  name: `G${g.group + 1}`, type: "scatter", symbolSize: 4.5, large: true,
                  data: d.points.filter((p: number[]) => p[2] === g.group && !p[3]),
                  itemStyle: { color: groupColor(g.group), opacity: 0.7 },
                })), { name: "Atypical", type: "scatter", symbol: "diamond", symbolSize: 7, data: d.points.filter((p: number[]) => p[3]), itemStyle: { color: "#fff", borderColor: "#14213D", borderWidth: 1 } }],
              }} />
            </Panel>
            <div className="space-y-5 xl:col-span-2">
              <Panel title="Group sizes in this selection">
                <Chart height={180} option={{
                  grid: { left: 4, right: 36, top: 4, bottom: 4, containLabel: true },
                  yAxis: { type: "category", inverse: true, data: d.group_distribution.map((g: any) => `G${g.group + 1} ${groupName(meta, g.group)}`), axisLabel: { fontSize: 10.5, width: 190, overflow: "truncate" }, axisTick: { show: false }, axisLine: { show: false } },
                  xAxis: { type: "value", show: false }, tooltip: { trigger: "axis" },
                  series: [{ type: "bar", barWidth: 11, data: d.group_distribution.map((g: any) => ({ value: g.households, itemStyle: { color: groupColor(g.group), borderRadius: 3 } })), label: { show: true, position: "right", color: MUTED, fontSize: 11 } }],
                }} />
              </Panel>
              <Panel title="Groups by region" note="Share of each region's households in each group">
                <Chart height={190} option={{
                  grid: { left: 4, right: 8, top: 4, bottom: 24, containLabel: true },
                  xAxis: { type: "value", max: 1, axisLabel: { formatter: (v: number) => pct(v), color: MUTED }, splitLine: { lineStyle: { color: GRID } } },
                  yAxis: { type: "category", data: Object.keys(d.by_region), axisTick: { show: false }, axisLine: { show: false } },
                  tooltip: { trigger: "axis", valueFormatter: (v: number) => pct(v, 1) },
                  series: meta.groups.map((g) => ({
                    name: `G${g.group + 1}`, type: "bar", stack: "s", barWidth: 14, itemStyle: { color: groupColor(g.group) },
                    data: Object.values(d.by_region).map((row: any) => {
                      const tot = Object.values(row).reduce((s: number, v: any) => s + v, 0) as number;
                      return (row[g.group] ?? 0) / tot;
                    }),
                  })),
                }} />
              </Panel>
            </div>
          </div>
        </>
      )}
    </Page>
  );
}
