import { ExternalLink } from "lucide-react";
import { useState } from "react";
import { Callout, Chart, Loading, Page, Panel, Pill, Table } from "../components/ui";
import { useApi } from "../lib/api";
import { ACCENT, GRID, MUTED, int, num, pct } from "../lib/format";

const tone = (s: string) => (s.startsWith("SYNTHETIC") ? "warn" : s.startsWith("REAL") ? "accent" : "neutral");

export default function DataSources() {
  const { data: d, error } = useApi("/api/data-sources");
  const { data: cat } = useApi("/api/nsqf/catalog");
  const [q, setQ] = useState("");
  if (!d) return <Page title="Data Sources"><Loading error={error} /></Page>;
  const dq = d.data_quality;
  const miss = Object.entries(dq.missing_by_column as Record<string, number>).filter(([k]) => !k.startsWith("income_share_") || k === "income_share_crop_farming");
  const census = d.census_track;
  const quals = (cat?.qualifications ?? []).filter((x: any) => !q || `${x.title} ${x.sector} ${x.nqr_code}`.toLowerCase().includes(q.toLowerCase()));

  return (
    <Page kicker="Data sources" title="Where every number comes from"
      lead="Each dataset is recorded with its source, licence, retrieval date, coverage, granularity and limitations. Synthetic and real data are never mixed in one model run; caste or community status is never inferred from proxies.">
      <div className="grid gap-4 lg:grid-cols-2">
        {d.sources.map((s: any) => (
          <Panel key={s.name} title={s.name} right={<Pill tone={tone(s.status) as any}>{s.status}</Pill>} note={s.role}>
            <dl className="grid grid-cols-[110px_1fr] gap-x-3 gap-y-1.5 text-[12.5px]">
              {[["Source", s.source], ["Licence", s.licence], ["Retrieved", s.retrieved], ["Coverage", s.coverage], ["Granularity", s.granularity], ["Features", s.features], ["Limitations", s.limitations]].map(([k, v]) => (
                <div key={k} className="contents"><dt className="text-ink-3">{k}</dt><dd className="text-ink-2">{v}</dd></div>))}
            </dl>
          </Panel>))}
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-2">
        <Panel title="Validation report for the current run" note={`${d.run.data_file} · ${dq.data_sources.join(", ")}`}>
          <Table dense cols={[{ key: "k", label: "Check" }, { key: "v", label: "Result", align: "right" }]} rows={[
            { k: "Rows received", v: int(dq.rows_in) }, { k: "Exact duplicate rows removed", v: dq.exact_duplicate_rows_removed },
            { k: "Duplicate household ids removed", v: dq.duplicate_household_ids_removed },
            ...Object.entries(dq.value_fixes).map(([k, v]) => ({ k: k.replace(/_/g, " "), v })),
            { k: "Households without any activity (excluded)", v: dq.households_without_any_activity_excluded },
            { k: "Personal-identifier columns dropped", v: dq.pii_columns_dropped.length ? dq.pii_columns_dropped.join(", ") : "none present" },
            { k: "Households analysed", v: <b>{int(dq.rows_out)}</b> },
            { k: "Effort share from income / from months", v: `${d.share_basis_counts.income ?? 0} / ${d.share_basis_counts.months ?? 0}` },
          ]} />
        </Panel>
        <Panel title="Missing values (kept missing, never invented)" note="Income shares are missing together for households that did not report income (one bar shown)">
          <Chart height={230} option={{ grid: { left: 4, right: 40, top: 4, bottom: 4, containLabel: true },
            yAxis: { type: "category", inverse: true, data: miss.map(([k]) => k.replace("income_share_crop_farming", "income shares (all activities)").replace(/_/g, " ")), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { fontSize: 10.5 } },
            xAxis: { type: "value", show: false }, tooltip: { trigger: "axis" },
            series: [{ type: "bar", barWidth: 10, data: miss.map(([, v]) => v), itemStyle: { color: "#94A3B8", borderRadius: 2 }, label: { show: true, position: "right", fontSize: 10.5, color: MUTED, formatter: (p: any) => `${p.value} (${pct(p.value / dq.rows_out, 1)})` } }] }} />
          <p className="mt-2 text-[11.5px] text-ink-3">Outliers are flagged, not removed: {Object.entries(dq.outliers).map(([k, v]: any) => `${k.replace(/_/g, " ")} ${v.n_flagged}`).join(" · ")}.</p>
        </Panel>
      </div>

      {census && (
        <Panel className="mt-5" title="Real-data track: Census 2011 SC workforce mix (block level)"
          note={`Same idea applied to real, public, aggregate data: ${int(census.metrics.n_units)} rural sub-districts in 6 states (${num(census.metrics.n_sc_households / 1e6, 1)} M SC households) grouped by the activity mix of SC workers. Aggregates describe places, not households.`}>
          <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr]">
            <Chart height={240} option={{ grid: { left: 4, right: 10, top: 26, bottom: 4, containLabel: true }, legend: { top: 0, itemWidth: 10, textStyle: { fontSize: 10.5 } }, tooltip: { trigger: "axis", valueFormatter: (v: number) => pct(v) },
              yAxis: { type: "category", inverse: true, data: census.groups.map((g: any) => g.name), axisLabel: { fontSize: 10.5, width: 220, overflow: "truncate" }, axisTick: { show: false }, axisLine: { show: false } },
              xAxis: { type: "value", max: 1, axisLabel: { formatter: (v: number) => pct(v), color: MUTED }, splitLine: { lineStyle: { color: GRID } } },
              series: [["broad_Cultivation", "Cultivation", ACCENT], ["broad_Farm labour", "Farm labour", "#2F5DA8"], ["broad_Household industry", "Household industry", "#B4691F"], ["broad_Other work", "Other work", "#94A3B8"]].map(([k, n, c]) => ({ name: n, type: "bar", stack: "s", barWidth: 14, itemStyle: { color: c }, data: census.groups.map((g: any) => g[k]) })) }} />
            <Table dense cols={[{ key: "m", label: "Census-track metric" }, { key: "v", label: "Model", align: "right" }, { key: "b", label: "Baseline", align: "right" }]} rows={[
              { m: "Silhouette", v: num(census.metrics.silhouette, 3), b: num(census.metrics.baseline_silhouette, 3) },
              { m: "Davies-Bouldin", v: num(census.metrics.davies_bouldin, 3), b: num(census.metrics.baseline_davies_bouldin, 3) },
              { m: "Calinski-Harabasz", v: num(census.metrics.calinski_harabasz, 0), b: num(census.metrics.baseline_calinski_harabasz, 0) },
              { m: "Activity separation ε²", v: num(census.metrics.mean_activity_epsilon_sq, 3), b: num(census.metrics.baseline_mean_activity_epsilon_sq, 3) },
              { m: "Bootstrap ARI", v: num(census.metrics.bootstrap_ari, 3), b: "rule" },
            ]} />
          </div>
        </Panel>)}

      <Panel className="mt-5" title="Skill knowledge base: verified NQR qualifications"
        note={`${cat?.qualifications.length ?? "…"} qualifications fetched from ${cat?.source ?? "NQR"} on ${cat?.retrieved_on ?? "…"}. Codes, levels, eligibility and validity are copied from each record, never typed by hand.`}
        right={<input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search title, sector, code…" className="h-9 w-56 rounded-lg border border-line px-3 text-[12.5px] outline-none focus:border-accent" />}>
        {!cat ? <Loading /> : <div className="max-h-[460px] overflow-y-auto">
          <Table dense cols={[{ key: "t", label: "Qualification" }, { key: "c", label: "NQR code" }, { key: "l", label: "NSQF", align: "right" }, { key: "s", label: "Sector" }, { key: "e", label: "Entry requirement" }, { key: "a", label: "Linked activities" }, { key: "v", label: "Validity" }]}
            rows={quals.map((x: any) => ({
              t: <a href={x.source_url} target="_blank" rel="noreferrer" className="font-medium text-ink hover:text-accent">{x.title} <ExternalLink size={10} className="inline" /></a>,
              c: <span className="font-mono text-[11px]">{x.nqr_code}</span>, l: x.nsqf_level, s: x.sector, e: <span className="text-[11.5px]">{x.entry_requirement}</span>,
              a: <span className="text-[11.5px]">{x.mapped_activities.map((m: any) => m.activity.replace(/_/g, " ")).join(", ")}</span>,
              v: x.currently_valid === false ? <Pill tone="danger">expired {x.valid_till}</Pill> : <span className="text-[11.5px] text-ink-3">till {x.valid_till}</span>,
            }))} />
        </div>}
      </Panel>
      <div className="mt-5"><Callout>Privacy: personal identifiers (names, phone, Aadhaar, address, GPS, caste, religion) are dropped at ingestion; the dashboard shows aggregates; household-level exports require an authorised key; voice/form records are saved only after explicit consent and kept separate (USER_ENTERED) from model-training data.</Callout></div>
    </Page>
  );
}
