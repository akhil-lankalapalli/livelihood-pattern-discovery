import { actLabel, useMeta } from "../App";
import { Callout, Chart, Loading, Page, Panel, Pill, Table } from "../components/ui";
import { useApi } from "../lib/api";
import { ACCENT, GRID, MUTED, num } from "../lib/format";

const METHOD_COLORS: Record<string, string> = { kmeans: "#0F766E", gmm: "#2F5DA8", ward: "#B4691F", avg_jaccard: "#7A4FB5", avg_gower: "#B23A5B", kmodes: "#5B7F2A", kprototypes: "#8A6D1E" };
const LABEL: Record<string, string> = { kmeans: "K-Means", gmm: "Gaussian Mixture", ward: "Ward", avg_jaccard: "Avg-link Jaccard", avg_gower: "Avg-link Gower", kmodes: "K-Modes", kprototypes: "K-Prototypes" };

export default function Evaluation() {
  const meta = useMeta();
  const { data: e, error } = useApi("/api/evaluation");
  if (!e) return <Page title="Model Evaluation"><Loading error={error} /></Page>;
  const b = e.comparison.baseline, m = e.comparison.model;
  const rows = [
    ["Silhouette (common space)", b.internal.silhouette_common, m.internal.silhouette_common, true, "Distinctness of groups, −1 to 1"],
    ["Davies-Bouldin index", b.internal.davies_bouldin, m.internal.davies_bouldin, false, "Overlap between groups (Euclidean, common space)"],
    ["Calinski-Harabasz index", b.internal.calinski_harabasz, m.internal.calinski_harabasz, true, "Between- vs within-group spread"],
    ["Explained activity-mix variance (R²)", b.information.explained_mix_variance_r2, m.information.explained_mix_variance_r2, true, "Share of variation in activity mixes captured by the grouping"],
    ["Within-group Jaccard similarity", b.information.within_group_jaccard_similarity, m.information.within_group_jaccard_similarity, true, "How alike households' activity sets are inside a group"],
    ["Between-group Jaccard similarity", b.information.between_group_jaccard_similarity, m.information.between_group_jaccard_similarity, false, "How alike households in different groups are"],
    ["Activity coverage", b.information.activity_coverage, m.information.activity_coverage, true, "Share of a household's activities typical of its group"],
    ["Activity separation (Cramér's V)", b.information.activity_separation_cramers_v, m.information.activity_separation_cramers_v, true, "Mean association of each activity with group membership"],
    ["Activity separation (Kruskal ε²)", b.information.activity_separation_epsilon_sq, m.information.activity_separation_epsilon_sq, true, "Effect size of effort-share differences between groups"],
    ["Noise / unassigned %", b.internal.noise_pct, m.internal.noise_pct, false, "Baseline: primary occupation not recorded"],
    ["Smallest group %", b.internal.min_group_pct, m.internal.min_group_pct, true, "Tiny groups are hard to plan for"],
  ];
  const ks = e.k_scan.filter((r: any) => r.k !== null);
  const methods = Object.keys(LABEL);
  const line = (key: string) => methods.map((mm) => ({
    name: LABEL[mm], type: "line", symbolSize: 5, smooth: false, lineStyle: { width: mm === e.chosen.method ? 3 : 1.4 },
    itemStyle: { color: METHOD_COLORS[mm] }, data: ks.filter((r: any) => r.method === mm).map((r: any) => [r.k, r[key]]),
  }));
  const st = m.stability;
  const rob = Object.entries(e.robustness_ari as Record<string, number>).sort((x, y) => y[1] - x[1]);

  return (
    <Page kicker="Model evaluation" title="Is the clustering scientifically defensible?"
      lead={<>Chosen model: <b>{e.chosen.method_label}, k = {e.chosen.k}</b>. {e.chosen.why}</>}>
      {e.data_source === "SYNTHETIC_DEMO" && <div className="mb-5"><Callout tone="warn">Scores are computed on synthetic data whose structure was planted by the generator. They validate the pipeline, not real-world livelihood structure.</Callout></div>}

      <Panel title="Primary-occupation baseline vs discovered groups" note="Every metric, including those where the baseline wins. Both groupings are scored in the same Hellinger effort-share space.">
        <Table cols={[{ key: "n", label: "Metric", w: "26%" }, { key: "b", label: "Baseline", align: "right" }, { key: "m", label: `${e.chosen.method_label} k=${e.chosen.k}`, align: "right" }, { key: "w", label: "Better" }, { key: "x", label: "Meaning" }]}
          rows={rows.map(([n, bv, mv, hi, x]: any) => {
            const better = bv === mv ? "Equal" : (hi ? mv > bv : mv < bv) ? "Model" : "Baseline";
            const d = n.includes("Calinski") ? 1 : n.includes("%") ? 1 : 3;
            return { n: <span className="font-medium text-ink">{n}</span>, b: num(bv, d), m: num(mv, d), w: <Pill tone={better === "Model" ? "accent" : better === "Baseline" ? "warn" : "neutral"}>{better}</Pill>, x: <span className="text-[12px] text-ink-3">{x}</span> };
          }).concat([
            { n: <span className="font-medium text-ink">Bootstrap ARI ({st.bootstrap_ari_p05 !== undefined ? "mean · 5th pct" : "mean"})</span>, b: "1.000*", m: `${num(st.bootstrap_ari_mean, 3)} · ${num(st.bootstrap_ari_p05, 3)}`, w: <Pill>n/a</Pill>, x: <span className="text-[12px] text-ink-3">*Baseline is a fixed rule, so it is stable by construction, not by merit</span> },
            { n: <span className="font-medium text-ink">Random-seed ARI (mean · min)</span>, b: "1.000*", m: `${num(st.seed_ari_mean, 3)} · ${num(st.seed_ari_min, 3)}`, w: <Pill>n/a</Pill>, x: <span className="text-[12px] text-ink-3">{st.seed_test}</span> },
          ])} />
      </Panel>

      <Panel className="mt-5" title="Algorithms compared" note="Each algorithm uses the representation and distance it is designed for. Admissible = noise ≤ 10%, bootstrap ARI ≥ 0.75, smallest group ≥ 2%.">
        <Table dense cols={[{ key: "m", label: "Method" }, { key: "rep", label: "Representation / distance" }, { key: "k", label: "k", align: "right" }, { key: "kc", label: "How k was set" },
          { key: "sn", label: "Sil. native", align: "right" }, { key: "sc", label: "Sil. common", align: "right" }, { key: "db", label: "DB", align: "right" },
          { key: "cv", label: "Separation V", align: "right" }, { key: "noise", label: "Noise %", align: "right" }, { key: "boot", label: "Boot ARI", align: "right" }, { key: "ok", label: "Admissible" }]}
          rows={e.method_table.map((r: any) => ({
            m: <span className={r.method === e.chosen.method ? "font-semibold text-accent" : "text-ink"}>{r.method_label}{r.method === e.chosen.method && " ★"}</span>,
            rep: <span className="text-[11.5px] text-ink-3">{r.representation} / {r.distance}</span>, k: r.k ?? r.n_groups,
            kc: <span className="text-[11.5px] text-ink-3">{r.k_choice}</span>,
            sn: num(r.silhouette_native, 3), sc: num(r.silhouette_common, 3), db: num(r.davies_bouldin, 2), cv: num(r.activity_separation_cramers_v, 3),
            noise: num(r.noise_pct, 1), boot: num(r.bootstrap_ari_mean, 3), ok: r.admissible ? <Pill tone="accent">yes</Pill> : <Pill tone="warn">no</Pill>,
          }))} />
        <p className="mt-3 text-[11.5px] leading-relaxed text-ink-3">Silhouette is reported in each method's own distance (native) and in the common Hellinger space. Davies-Bouldin and Calinski-Harabasz assume Euclidean centroids, so they are only meaningful in the common space. Noise points are excluded from internal metrics and reported separately.</p>
      </Panel>

      <div className="mt-5 grid gap-5 xl:grid-cols-2">
        <Panel title="Choosing k: quality indices keep rising" note="Native silhouette by k. On this data the indices improve with every split, so they cannot choose k alone.">
          <Chart height={280} option={{ grid: { left: 4, right: 12, top: 30, bottom: 4, containLabel: true }, legend: { top: 0, itemWidth: 12, textStyle: { fontSize: 10.5 } }, tooltip: { trigger: "axis" },
            xAxis: { type: "value", min: 3, max: 8, interval: 1, name: "k", axisLine: { lineStyle: { color: GRID } } }, yAxis: { type: "value", splitLine: { lineStyle: { color: GRID } }, axisLabel: { color: MUTED } }, series: line("silhouette_native") }} />
        </Panel>
        <Panel title="Choosing k: stability decides" note="Bootstrap ARI by k (dashed line = 0.85 gate). The chosen k is stable and has the best silhouette among stable k.">
          <Chart height={280} option={{ grid: { left: 4, right: 12, top: 30, bottom: 4, containLabel: true }, legend: { top: 0, itemWidth: 12, textStyle: { fontSize: 10.5 } }, tooltip: { trigger: "axis" },
            xAxis: { type: "value", min: 3, max: 8, interval: 1, name: "k", axisLine: { lineStyle: { color: GRID } } }, yAxis: { type: "value", max: 1, splitLine: { lineStyle: { color: GRID } }, axisLabel: { color: MUTED } },
            series: [...line("bootstrap_ari_scan"), { type: "line", data: [[3, 0.85], [8, 0.85]], lineStyle: { type: "dashed", color: "#94A3B8" }, symbol: "none", name: "gate" }] }} />
        </Panel>
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-3">
        <Panel title="Stability across sample sizes" note="Mean ARI when re-fitting on random subsets">
          <Chart height={210} option={{ grid: { left: 4, right: 30, top: 8, bottom: 4, containLabel: true },
            xAxis: { type: "category", data: Object.keys(st.subsample_ari), axisLine: { lineStyle: { color: GRID } } }, yAxis: { type: "value", min: 0, max: 1, axisLabel: { color: MUTED }, splitLine: { lineStyle: { color: GRID } } },
            series: [{ type: "bar", barWidth: "45%", data: Object.values(st.subsample_ari), itemStyle: { color: ACCENT, borderRadius: [3, 3, 0, 0] }, label: { show: true, position: "top", formatter: (p: any) => num(p.value, 2), fontSize: 11 } }] }} />
        </Panel>
        <Panel title="Robustness to choices" note="ARI between the chosen grouping and alternatives (1 = identical)">
          <Chart height={210} option={{ grid: { left: 4, right: 36, top: 4, bottom: 4, containLabel: true },
            yAxis: { type: "category", inverse: true, data: rob.map(([k]) => k.replace("preprocessing: ", "prep · ").replace("other method: ", "")), axisLabel: { fontSize: 10, width: 170, overflow: "truncate" }, axisTick: { show: false }, axisLine: { show: false } },
            xAxis: { type: "value", show: false, min: -0.05, max: 1 }, tooltip: { trigger: "axis" },
            series: [{ type: "bar", barWidth: 9, data: rob.map(([k, v]) => ({ value: v, itemStyle: { color: k.startsWith("preprocessing") ? ACCENT : "#94A3B8", borderRadius: 2 } })), label: { show: true, position: "right", formatter: (p: any) => num(p.value, 2), fontSize: 10, color: MUTED } }] }} />
        </Panel>
        <Panel title="What drives the groups" note="Association of each activity with group membership (Cramér's V). Explanation only.">
          <Chart height={210} option={{ grid: { left: 4, right: 30, top: 4, bottom: 4, containLabel: true },
            yAxis: { type: "category", inverse: true, data: e.feature_importance.slice(0, 9).map((f: any) => actLabel(meta, f.feature)), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { fontSize: 10.5 } },
            xAxis: { type: "value", show: false }, tooltip: { trigger: "axis" },
            series: [{ type: "bar", barWidth: 9, data: e.feature_importance.slice(0, 9).map((f: any) => f.cramers_v), itemStyle: { color: "#33415C", borderRadius: 2 }, label: { show: true, position: "right", formatter: (p: any) => num(p.value, 2), fontSize: 10, color: MUTED } }] }} />
        </Panel>
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-2">
        <Panel title="Selection rule (applied mechanically)"><pre className="whitespace-pre-wrap font-sans text-[12.5px] leading-relaxed text-ink-2">{e.selection_rule}</pre></Panel>
        <Panel title="Context variables (not used for clustering)" note="η²: share of each variable's variance explained by the groups">
          <Table dense cols={[{ key: "k", label: "Variable" }, { key: "v", label: "η²", align: "right" }]} rows={Object.entries(e.context_eta_squared).map(([k, v]: any) => ({ k: k.replace(/_/g, " "), v: num(v, 3) }))} />
          <p className="mt-3 text-[11.5px] text-ink-3">{e.atypical_households} households are flagged atypical (Tukey rule on distance to own group centre). PCA explains {(e.pca_explained_variance[0] * 100 + e.pca_explained_variance[1] * 100).toFixed(0)}% of variance in 2-D; projections are exploratory only.</p>
        </Panel>
      </div>
    </Page>
  );
}
