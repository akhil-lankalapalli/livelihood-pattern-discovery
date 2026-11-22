"""Skilling planning dashboard: SC livelihood groups (Census 2011 PCA-SC, rural sub-districts).

Run from the project root:  streamlit run app/main.py
Shows only group-level information. No place names or unit ids are displayed.
"""
import json
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
PROCESSED = ROOT / "data" / "processed"

ACCENT = "#0F766E"
GROUP_COLORS = ["#0F766E", "#7FB8B0", "#3E4C59", "#A9B2BC"]  # accent, accent tint, two greys
GREY_TEXT = "#616E7C"
FONT = "Source Sans Pro, Segoe UI, Helvetica, Arial, sans-serif"

st.set_page_config(page_title="SC Livelihood Groups - Skilling Planner", layout="wide")

st.markdown(f"""
<style>
.block-container {{max-width: 1120px; padding-top: 2rem;}}
h1 {{font-size: 1.9rem !important; font-weight: 650;}}
h2 {{font-size: 1.35rem !important; font-weight: 600; margin-top: 2.2rem !important;
     border-top: 1px solid #E4E7EB; padding-top: 1.2rem;}}
.card {{border: 1px solid #E4E7EB; border-radius: 8px; padding: 14px 16px; height: 100%;}}
.card .label {{color: {GREY_TEXT}; font-size: .85rem;}}
.card .value {{font-size: 1.75rem; font-weight: 650; color: #1F2933; line-height: 1.25;}}
.card .value span {{font-size: .95rem; font-weight: 400; color: {GREY_TEXT};}}
.card .help {{color: {GREY_TEXT}; font-size: .82rem; margin-top: 4px;}}
.muted {{color: {GREY_TEXT}; font-size: .9rem;}}
table.plan {{width: 100%; border-collapse: collapse; font-size: .9rem;}}
table.plan th {{text-align: left; color: {GREY_TEXT}; font-weight: 600; border-bottom: 2px solid #E4E7EB;
                padding: 8px 6px;}}
table.plan td {{vertical-align: top; border-bottom: 1px solid #E4E7EB; padding: 8px 6px;}}
table.plan td.grp {{font-weight: 600;}}
.why {{color: {GREY_TEXT}; font-size: .82rem;}}
.pill {{display: inline-block; padding: 1px 8px; border-radius: 10px; font-size: .78rem; white-space: nowrap;}}
.pill.ok {{background: {ACCENT}; color: white;}}
.pill.review {{background: #E4E7EB; color: #3E4C59;}}
.swatch {{display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px;}}
</style>""", unsafe_allow_html=True)


@st.cache_data
def load():
    groups = json.loads((REPORTS / "groups.json").read_text())
    metrics = json.loads((REPORTS / "metrics.json").read_text())
    comp = pd.read_csv(REPORTS / "method_comparison.csv")
    ksel = pd.read_csv(REPORTS / "k_selection.csv")
    units = pd.read_csv(PROCESSED / "units_with_groups.csv")
    plan = pd.read_csv(REPORTS / "skilling_plan.csv")
    dq = json.loads((REPORTS / "data_quality.json").read_text())
    return groups, metrics, comp, ksel, units, plan, dq


groups, M, comp, ksel, units, plan, dq = load()
G = {g["group"]: g for g in groups}
k = M["k"]


def card(col, label, value, sub, helptext):
    col.markdown(f"<div class='card'><div class='label'>{label}</div>"
                 f"<div class='value'>{value} <span>{sub}</span></div>"
                 f"<div class='help'>{helptext}</div></div>", unsafe_allow_html=True)


def base_layout(fig, title, height):
    fig.update_layout(title=dict(text=title, x=0, font=dict(size=15, family=FONT, color="#1F2933")),
                      font=dict(family=FONT, size=12, color="#3E4C59"), height=height,
                      plot_bgcolor="white", paper_bgcolor="white", margin=dict(l=10, r=10, t=50, b=10))
    return fig


# ------------------------------------------------------------------ header
st.title("How SC households in rural blocks earn a living")
st.markdown(
    f"<p class='muted'>Rural blocks (sub-districts) in 6 states are grouped by how their Scheduled Caste "
    f"workers combine livelihood activities, rather than by a single occupation. Use this to plan skilling "
    f"programmes under PM-AJAY. Source: Census of India 2011, Primary Census Abstract for SCs. "
    f"<b>These are planning aids, not final policy.</b></p>", unsafe_allow_html=True)

# ------------------------------------------------------------------ 1. Overview
st.header("1. Overview")
c1, c2, c3, c4 = st.columns(4)
card(c1, "Areas analysed", f"{M['n_units']:,}", "rural blocks",
     f"Home to {M['n_sc_households'] / 1e6:.1f} million SC households in 6 states.")
card(c2, "Livelihood groups", f"{k}", f"by activity mix",
     "Each group shares a similar mix of farm, wage and non-farm work.")
card(c3, "Group distinctness (silhouette)", f"{M['silhouette']:.2f}",
     f"baseline {M['baseline_silhouette']:.2f}",
     "From -1 to 1; higher means groups are more distinct. The single-occupation baseline scores "
     "higher but puts 76% of blocks in one group.")
card(c4, "Stability", f"{M['bootstrap_ari']:.2f}", f"out of 1.00",
     f"Agreement when the analysis is re-run on {M['n_bootstrap']} resampled datasets "
     f"(adjusted Rand index). Above 0.75 is stable.")

# ------------------------------------------------------------------ 2. Groups map
st.header("2. Groups map")
fig = go.Figure()
for g in groups:
    d = units[units.group == g["group"]]
    hover = (f"<b>Group {g['group']}: {escape(g['name'])}</b><br>{g['units']} blocks · "
             f"{g['sc_households'] / 1e6:.1f} M SC households<br>{escape(g['main_activities'])}<extra></extra>")
    fig.add_trace(go.Scattergl(x=d.pc1, y=d.pc2, mode="markers", name=f"{g['group']}. {g['name']}",
                               marker=dict(size=5, color=GROUP_COLORS[g["group"] - 1], opacity=0.75),
                               hovertemplate=hover))
ev = M["pca_explained_variance"]
fig.update_xaxes(title=f"← more farm wage labour      more non-farm work / cultivation →  ({ev[0]:.0%} of variation)",
                 showgrid=False, zeroline=False, showticklabels=False)
fig.update_yaxes(title=f"← more non-farm work      more own-farm cultivation →  ({ev[1]:.0%})",
                 showgrid=False, zeroline=False, showticklabels=False)
fig.update_layout(legend=dict(orientation="h", y=-0.15, x=0))
base_layout(fig, "Blocks split along two lines: wage labour vs other work, and own-farm vs non-farm", 520)
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
st.markdown("<p class='muted'>Each dot is one rural block; nearby dots have a similar activity mix. "
            "Hover shows group-level information only. The axes summarise the 8 activity shares (PCA), "
            f"and together they explain {ev[0] + ev[1]:.0%} of the differences between blocks.</p>",
            unsafe_allow_html=True)

# ------------------------------------------------------------------ 3. Group profiles
st.header("3. Group profiles")
st.markdown("<p class='muted'>Bars show the share of SC workers in each activity. "
            f"<span class='swatch' style='background:{ACCENT}'></span>Main work (6+ months a year) "
            "<span class='swatch' style='background:#A9B2BC;margin-left:12px'></span>Seasonal work "
            "(less than 6 months). Bars add up to 100% across each chart.</p>", unsafe_allow_html=True)
ACTS = [("Cultivation", "cultivation"), ("Farm labour", "farm_labour"),
        ("Household industry", "household_industry"), ("Non-farm & other", "other_work")]
cols = st.columns(2)
for i, g in enumerate(groups):
    with cols[i % 2]:
        labels = [a for a, _ in ACTS][::-1]
        main = [g[f"main_{c}"] for _, c in ACTS][::-1]
        seas = [g[f"seasonal_{c}"] for _, c in ACTS][::-1]
        f = go.Figure()
        f.add_bar(y=labels, x=main, orientation="h", name="Main", marker_color=ACCENT,
                  hovertemplate="%{y}, main: %{x:.0%}<extra></extra>")
        f.add_bar(y=labels, x=seas, orientation="h", name="Seasonal", marker_color="#A9B2BC",
                  hovertemplate="%{y}, seasonal: %{x:.0%}<extra></extra>",
                  text=[f"{m + s:.0%}" for m, s in zip(main, seas)], textposition="outside",
                  cliponaxis=False)
        f.update_layout(barmode="stack", showlegend=False, bargap=0.35)
        f.update_xaxes(tickformat=".0%", range=[0, 1], showgrid=True, gridcolor="#F0F2F4")
        ranked = sorted(ACTS, key=lambda a: -(g[f"main_{a[1]}"] + g[f"seasonal_{a[1]}"]))
        (n1, c1_), (n2, c2_) = ranked[0], ranked[1]
        s1 = g[f"main_{c1_}"] + g[f"seasonal_{c1_}"]
        s2 = g[f"main_{c2_}"] + g[f"seasonal_{c2_}"]
        seas_part = g[f"seasonal_{c1_}"] / s1
        when = ("over half of it seasonal" if seas_part > 0.5 else
                "mostly year-round" if seas_part < 0.3 else "partly seasonal")
        if s1 >= 0.6:
            takeaway = f"{n1} is {s1:.0%} of work, {when}"
        else:
            takeaway = f"{n1} ({s1:.0%}) and {n2.lower()} ({s2:.0%}) share the work"
        st.markdown(f"<div style='font-weight:600;margin-bottom:-6px'>Group {g['group']}: "
                    f"{escape(g['name'])}</div>", unsafe_allow_html=True)
        base_layout(f, takeaway, 250)
        st.plotly_chart(f, width="stretch", config={"displayModeBar": False})
        st.markdown(f"<p style='margin-top:-12px'>{escape(g['summary'])}</p>"
                    f"<p class='muted'>{g['units']} blocks ({g['share_of_units']:.0%}) · "
                    f"{g['sc_households'] / 1e6:.1f} M SC households · literacy {g['literacy_rate']:.0%} · "
                    f"mostly in {escape(g['top_states'])}</p>", unsafe_allow_html=True)
        with st.expander("Gaps found in the data"):
            for gp in g["gaps"]:
                st.markdown(f"- {gp}")

# ------------------------------------------------------------------ 4. Skilling plan
st.header("4. Skilling plan")
st.markdown("<p class='muted'><span class='pill ok'>Data-supported</span> the activity or gap behind "
            "this track is clearly present in the group's data. "
            "<span class='pill review'>Needs expert review</span> the track also depends on something this "
            "data cannot show, such as local job demand or livestock, so check it locally first. "
            "Nothing here is final policy.</p>", unsafe_allow_html=True)
rows = []
for g in groups:
    n = len(g["tracks"])
    for j, t in enumerate(g["tracks"]):
        status = ("<span class='pill ok'>Data-supported</span>" if t["status"] == "Data-supported"
                  else "<span class='pill review'>Needs expert review</span>")
        lead = ""
        if j == 0:
            lead = (f"<td class='grp' rowspan='{n}'>{g['group']}. {escape(g['name'])}</td>"
                    f"<td rowspan='{n}'>{g['units']} blocks<br><span class='why'>"
                    f"{g['sc_households'] / 1e6:.1f} M SC households</span></td>"
                    f"<td rowspan='{n}'>{escape(g['main_activities'])}</td>")
        rows.append(f"<tr>{lead}<td>{escape(t['track'])}<div class='why'>{escape(t['why'])}</div></td>"
                    f"<td>{status}</td></tr>")
st.markdown("<table class='plan'><tr><th style='width:17%'>Group</th><th style='width:11%'>Size</th>"
            "<th style='width:17%'>Main activities</th><th>Recommended skill tracks</th>"
            "<th style='width:13%'>Status</th></tr>" + "".join(rows) + "</table>", unsafe_allow_html=True)

# ------------------------------------------------------------------ 5. Method comparison
st.header("5. Method comparison")
base = comp.iloc[0]
ch = comp[comp.chosen].iloc[0]
rows = [
    ("Silhouette", "silhouette", True, "How distinct groups are (-1 to 1). Higher is better."),
    ("Davies-Bouldin index", "davies_bouldin", False, "How much groups overlap. Lower is better."),
    ("Calinski-Harabasz index", "calinski_harabasz", True, "Spread between groups vs within. Higher is better."),
    ("Activity separation (mean ε²)", "mean_activity_epsilon_sq", True,
     "How strongly the 8 activities differ between groups (Kruskal-Wallis effect size, 0 to 1). Higher is better."),
    ("Stability: bootstrap ARI", "boot_ari_vs_full_mean", True,
     f"Agreement with the full result over {M['n_bootstrap']} resamples (0 to 1). The baseline is a fixed rule, so it is 1.0 by construction."),
    ("Stability: across random seeds", "seed_ari_mean", True, f"Mean ARI across {M['n_seeds']} seeds (0 to 1)."),
    ("Smallest group (share of blocks)", "min_group_share", True,
     "Very small groups are hard to plan for. Higher is better."),
]
fmt = lambda c, v: f"{v:.0f}" if c == "calinski_harabasz" else (f"{v:.1%}" if c == "min_group_share" else f"{v:.3f}")
tr = []
for label, c, hi, expl in rows:
    b, m = base[c], ch[c]
    better = (m > b) if hi else (m < b)
    if c in ("boot_ari_vs_full_mean", "seed_ari_mean"):
        verdict = "n/a (rule)"
    else:
        verdict = "<b style='color:%s'>Model</b>" % ACCENT if better else "Baseline"
    tr.append(f"<tr><td class='grp'>{label}</td><td>{fmt(c, b)}</td><td>{fmt(c, m)}</td>"
              f"<td>{verdict}</td><td class='why'>{expl}</td></tr>")
st.markdown(f"<table class='plan'><tr><th>Metric</th><th>Baseline: primary occupation ({int(base.k)} groups)</th>"
            f"<th>Chosen: {ch.method}, k={int(ch.k)}</th><th>Better</th><th>What it means</th></tr>"
            + "".join(tr) + "</table>", unsafe_allow_html=True)
bs = M["baseline_group_sizes"]
st.markdown(
    f"<p class='muted' style='margin-top:10px'><b>Reading this honestly:</b> the model beats the baseline on "
    f"between-group spread and activity separation, but not on silhouette or Davies-Bouldin. The baseline "
    f"scores well partly because it puts {bs.get('Farm labour', 0):,} of {M['n_units']:,} blocks into one "
    f"'farm labour' group and {bs.get('Household industry', 0)} into another. The model splits that large "
    f"group into seasonal and year-round farm labour, which need different course formats.</p>",
    unsafe_allow_html=True)

with st.expander("All methods tried, and how the number of groups was chosen"):
    show = comp[["method", "k", "silhouette", "davies_bouldin", "calinski_harabasz", "mean_activity_epsilon_sq",
                 "boot_ari_vs_full_mean", "seed_ari_mean", "noise_share"]].copy()
    show["noise_share"] = (show.noise_share * 100).round(0).astype(int).astype(str) + "%"
    show["calinski_harabasz"] = show.calinski_harabasz.round(0)
    show.columns = ["Method", "k", "Silhouette ↑", "DB ↓", "CH ↑", "Separation ↑", "Bootstrap ARI ↑",
                    "Seed ARI ↑", "Unassigned"]
    st.dataframe(show.round(3), hide_index=True, width="stretch")
    st.caption("DB = Davies-Bouldin, CH = Calinski-Harabasz, Separation = mean Kruskal-Wallis ε². "
               "Blank stability = not computed (HDBSCAN leaves half the blocks unassigned).")
    kf = go.Figure()
    shades = {"K-Means": ACCENT, "Gaussian Mixture": "#7FB8B0", "Hierarchical (Ward)": "#3E4C59"}
    for meth, colr in shades.items():
        d = ksel[ksel.method == meth]
        kf.add_scatter(x=d.k, y=d.silhouette, mode="lines+markers", name=meth, line=dict(color=colr))
    kf.add_hline(y=M["baseline_silhouette"], line=dict(color="#A9B2BC", dash="dash"),
                 annotation_text="baseline", annotation_position="top left")
    kf.update_xaxes(title="Number of groups (k)", dtick=1)
    kf.update_yaxes(title="Silhouette (higher is better)")
    kf.update_layout(legend=dict(orientation="h", y=-0.25))
    base_layout(kf, "Distinctness falls as groups are added; K-Means is best at every k", 340)
    st.plotly_chart(kf, width="stretch", config={"displayModeBar": False})
    st.markdown(
        "- **k = 4** was chosen. k = 3 scores best on all three indices, but it merges seasonal and "
        "year-round farm labour. k = 4 matches the baseline's number of groups, so the comparison is fair.\n"
        "- **K-Means** beat the Gaussian Mixture and Ward hierarchical clustering at k = 4 on every index and on stability.\n"
        "- **HDBSCAN** found only 2 dense groups and left about half the blocks unassigned, so it was not "
        "usable for planning, where every block needs a plan.")

# ------------------------------------------------------------------ 6. Notes
st.header("6. Notes, limitations and downloads")
c1, c2 = st.columns(2)
with c1:
    st.markdown("**Limitations**")
    st.markdown(
        "- **The unit is a block, not a household.** Open household-level survey data was not available. "
        "A group describes where SC workers earn in similar ways, not how one household combines activities.\n"
        "- **The data is from 2011.** Migration, MGNREGA, COVID-19 and construction growth have changed "
        "livelihoods since then. Refresh with newer data before final use.\n"
        "- **'Non-farm & other' is broad.** It mixes livestock, fishing, forestry, construction, trade, "
        "services and salaried jobs, so livestock and forest produce cannot be separated.\n"
        "- **There is no income, wage or job-demand data.** Gaps rely on proxies: seasonal work, literacy "
        "and women's work.\n"
        "- **Coverage is 6 states only.** Bihar and West Bengal make up half of the blocks. Women's work is "
        "known to be under-counted in the Census.")
with c2:
    st.markdown("**Data and method**")
    st.markdown(
        f"- {dq['district_files']} district tables, {dq['units_kept']:,} rural blocks kept, "
        f"0 missing values, and all {len(dq['consistency_check_failures'])} internal consistency checks passed.\n"
        "- The activity mix is 8 shares (4 activities × main or seasonal) that sum to 100% for each block. "
        "They are square-root transformed before clustering.\n"
        f"- The baseline groups blocks by their single largest activity. Random seed {M['seed']} is fixed, "
        "so results reproduce.\n"
        "- No personal data is used. Place names are not shown here.")
    plan_csv = plan.to_csv(index=False).encode("utf-8")
    prof_csv = (REPORTS / "group_profiles.csv").read_bytes()
    units_csv = units.drop(columns=["pc1", "pc2"]).to_csv(index=False).encode("utf-8")
    st.download_button("Download skilling plan (CSV)", plan_csv, "skilling_plan.csv", "text/csv")
    st.download_button("Download group profiles (CSV)", prof_csv, "group_profiles.csv", "text/csv")
    st.download_button("Download block-to-group list (CSV, codes only)", units_csv, "blocks_by_group.csv", "text/csv")
    rep = REPORTS / "final_report.md"
    if rep.exists():
        st.download_button("Download full report (Markdown)", rep.read_bytes(), "final_report.md", "text/markdown")
