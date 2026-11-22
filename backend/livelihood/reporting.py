"""PDF and CSV reports generated from the artifact results (never from hand-typed numbers)."""
import io

import pandas as pd
from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from .config import ACTIVITIES

INK, ACCENT, GREY = colors.HexColor("#14213D"), colors.HexColor("#0F766E"), colors.HexColor("#6B7280")


def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("H1x", parent=ss["Heading1"], textColor=INK, fontSize=17, spaceAfter=6))
    ss.add(ParagraphStyle("H2x", parent=ss["Heading2"], textColor=INK, fontSize=12.5, spaceBefore=10, spaceAfter=4))
    ss.add(ParagraphStyle("Bx", parent=ss["BodyText"], fontSize=9, leading=12.5))
    ss.add(ParagraphStyle("Sx", parent=ss["BodyText"], fontSize=7.6, leading=10, textColor=GREY))
    ss.add(ParagraphStyle("Warn", parent=ss["BodyText"], fontSize=9, leading=12, textColor=colors.HexColor("#9A3412"),
                          backColor=colors.HexColor("#FFF7ED"), borderPadding=6))
    return ss


def _table(rows, widths, header=True):
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    st = [("FONT", (0, 0), (-1, -1), "Helvetica", 7.8), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#E5E7EB")),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        st += [("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.8), ("TEXTCOLOR", (0, 0), (-1, 0), INK),
               ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK)]
    t.setStyle(TableStyle(st))
    return t


def _bar(values, labels, width=170 * mm, height=None):
    height = height or (12 * len(values) + 20)
    d = Drawing(width, height)
    c = HorizontalBarChart()
    c.x, c.y, c.width, c.height = 120, 10, width - 150, height - 20
    c.data = [values]
    c.categoryAxis.categoryNames = labels
    c.categoryAxis.labels.fontSize = 7
    c.valueAxis.labels.fontSize = 7
    c.valueAxis.valueMin = 0
    c.bars[0].fillColor = ACCENT
    c.bars[0].strokeColor = None
    d.add(c)
    return d


def f(x, nd=3):
    return "-" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def pdf_report(results, scope="full"):
    ss = _styles()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=15 * mm,
                            bottomMargin=15 * mm, title="Livelihood Pattern Discovery Report")
    m, c, comp = results["meta"], results["chosen"], results["comparison"]
    E = []
    E.append(Paragraph("Livelihood Pattern Discovery and NSQF Skilling Recommendations", ss["H1x"]))
    E.append(Paragraph("SIH26097 · Ministry of Social Justice and Empowerment · PM-AJAY (GIA)", ss["Sx"]))
    E.append(Spacer(1, 6))
    if m["data_source"] == "SYNTHETIC_DEMO":
        E.append(Paragraph("<b>SYNTHETIC DEMONSTRATION DATA.</b> The households in this report are computer-generated "
                           "for development and demonstration. They are not real households or beneficiaries, and "
                           "the groups below are not findings about any real population.", ss["Warn"]))
    E.append(Spacer(1, 6))

    E.append(Paragraph("1. Dataset", ss["H2x"]))
    dq = results["data_quality"]
    E.append(_table([["Item", "Value"],
                     ["Data source", m["data_source"]], ["File / SHA-256", f"{m['data_file']} / {m['data_sha256'][:16]}…"],
                     ["Rows in → households analysed", f"{dq['rows_in']} → {dq['rows_out']}"],
                     ["Exact duplicates removed", dq["exact_duplicate_rows_removed"]],
                     ["Invalid values set to missing", ", ".join(f"{k}: {v}" for k, v in dq["value_fixes"].items())],
                     ["Personal-identifier columns dropped", ", ".join(dq["pii_columns_dropped"]) or "none present"],
                     ["Effort-share basis", ", ".join(f"{k}: {v}" for k, v in results["share_basis_counts"].items())],
                     ["Pipeline version / seed", f"{m['pipeline_version']} / {m['seed']}"]], [60 * mm, 118 * mm]))

    E.append(Paragraph("2. Preprocessing and representation", ss["H2x"]))
    E.append(Paragraph("Each household is described by the share of its livelihood effort in 15 activities (income share "
                       "where reported, otherwise share of working months), square-root (Hellinger) transformed. "
                       "Alternative representations (binary activity sets with Jaccard distance; mixed data with Gower "
                       "distance) are used by other algorithms and in robustness tests. Missing values are never filled "
                       "with invented household facts.", ss["Bx"]))

    E.append(Paragraph("3. Primary-occupation baseline", ss["H2x"]))
    bg = comp["baseline"]["groups"]
    E.append(_bar([float(v) for v in bg.values()], list(bg.keys())))

    E.append(Paragraph("4–6. Methods compared, selected algorithm and evaluation", ss["H2x"]))
    E.append(Paragraph(f"<b>Selected:</b> {c['method_label']} with k = {c['k']}. {c['why']}", ss["Bx"]))
    E.append(Paragraph("<b>Selection rule:</b> " + m["selection_rule"].replace("\n", " "), ss["Sx"]))
    rows = [["Metric", "Baseline", "Model", "Better"]]
    bi, mi = comp["baseline"]["internal"], comp["model"]["internal"]
    binf, minf = comp["baseline"]["information"], comp["model"]["information"]
    spec = [("Silhouette (common space)", bi["silhouette_common"], mi["silhouette_common"], True),
            ("Davies-Bouldin", bi["davies_bouldin"], mi["davies_bouldin"], False),
            ("Calinski-Harabasz", bi["calinski_harabasz"], mi["calinski_harabasz"], True),
            ("Explained activity-mix variance (R²)", binf["explained_mix_variance_r2"], minf["explained_mix_variance_r2"], True),
            ("Within-group Jaccard similarity", binf["within_group_jaccard_similarity"], minf["within_group_jaccard_similarity"], True),
            ("Activity coverage", binf["activity_coverage"], minf["activity_coverage"], True),
            ("Activity separation (Cramér's V)", binf["activity_separation_cramers_v"], minf["activity_separation_cramers_v"], True),
            ("Noise / not recorded %", bi["noise_pct"], mi["noise_pct"], False)]
    for name, b, v, hi in spec:
        better = "Model" if (v > b if hi else v < b) else ("Baseline" if v != b else "Equal")
        rows.append([name, f(b), f(v), better])
    st = comp["model"]["stability"]
    rows.append(["Bootstrap ARI (model)", "1.000 (rule)", f(st["bootstrap_ari_mean"]), "n/a"])
    rows.append(["Seed ARI (model)", "1.000 (rule)", f(st["seed_ari_mean"]), "n/a"])
    E.append(_table(rows, [70 * mm, 30 * mm, 30 * mm, 48 * mm]))
    E.append(Spacer(1, 4))
    mc = pd.DataFrame(results.get("method_table", []))
    if not mc.empty:
        rows = [["Method", "k", "Sil. native", "Sil. common", "DB", "Noise %", "Boot ARI", "Admissible"]]
        for r in mc.itertuples():
            rows.append([r.method_label, f(r.k), f(r.silhouette_native), f(r.silhouette_common), f(r.davies_bouldin),
                         f(r.noise_pct, 1), f(r.bootstrap_ari_mean), "yes" if r.admissible else "no"])
        E.append(_table(rows, [52 * mm, 10 * mm, 20 * mm, 20 * mm, 18 * mm, 16 * mm, 18 * mm, 22 * mm]))
    E.append(PageBreak())

    E.append(Paragraph("7–8. Livelihood groups and activity combinations", ss["H2x"]))
    for p in results["profiles"]:
        dom = ", ".join(ACTIVITIES[a]["short"] for a in p["dominant_activities"]) or "-"
        sec = ", ".join(ACTIVITIES[a]["short"] for a in p["secondary_activities"]) or "-"
        combos = "; ".join(" + ".join(ACTIVITIES[a]["short"] for a in t["activities"]) + f" ({t['pct']}%)"
                           for t in p["top_combinations"][:3])
        conf = p["confidence"]
        E.append(KeepTogether([
            Paragraph(f"<b>Group {p['group'] + 1}: {p['name']}</b> — {p['households']} households ({p['pct_households']:.1f}%)", ss["Bx"]),
            Paragraph(f"Dominant: {dom}. Secondary: {sec}. Most common combinations: {combos}. "
                      f"Mean activities per household {p['mean_activities']:.2f}; seasonal migration {p['seasonal_migration_pct']:.0f}%. "
                      f"Confidence: cluster-wise stability {f(conf['clusterwise_stability_jaccard'], 2)}, "
                      f"atypical members {conf['atypical_pct']:.1f}%.", ss["Sx"]), Spacer(1, 4)]))

    E.append(Paragraph("9. NSQF-aligned recommendations (verified on NQR)", ss["H2x"]))
    for g in results["recommendations"]:
        rows = [["Qualification (NQR code)", "NSQF", "Activity", "Evidence", "Conf.", "Valid on NQR"]]
        for r in g["recommendations"]:
            rows.append([Paragraph(f"{r['qualification']} ({r['nqr_code']})", ss["Sx"]), f(r["nsqf_level"], 1),
                         r["activity_label"] or "off-season", r["evidence_status"], r["confidence"],
                         "yes" if r["currently_valid_on_nqr"] else f"expired {r['valid_till']}"])
        E.append(KeepTogether([Paragraph(f"<b>Group {g['group'] + 1}: {g['name']}</b>", ss["Bx"]),
                               _table(rows, [68 * mm, 12 * mm, 26 * mm, 32 * mm, 12 * mm, 28 * mm]), Spacer(1, 5)]))
    E.append(Paragraph("Training providers are not verified by this platform. Demand figures are estimates from "
                       "livelihood patterns, not confirmed demand. Recommendations do not guarantee employment.", ss["Sx"]))

    E.append(Paragraph("10. Limitations and conclusions", ss["H2x"]))
    for t in LIMITATIONS(m["data_source"]):
        E.append(Paragraph("• " + t, ss["Bx"]))
    doc.build(E)
    return buf.getvalue()


def LIMITATIONS(source):
    out = []
    if source == "SYNTHETIC_DEMO":
        out.append("All household records are synthetic. The groups show that the method works end to end; they are "
                   "not evidence about real SC households. Replace with PLFS or programme survey data before any use.")
    out += ["Activity information is self-reported and income shares are missing for some households; those use "
            "months worked instead (recorded per household).",
            "No local labour-market demand or training-centre capacity data is used, so diversification options need local validation.",
            "Qualification details come from the National Qualifications Register on the retrieval date shown; some have "
            "expired validity and are flagged.",
            "PCA/UMAP pictures are exploratory projections and are not used as evidence of cluster quality.",
            "Community or caste status is never inferred. Eligibility for PM-AJAY comes from programme records."]
    return out


def csv_exports(results):
    prof = pd.DataFrame([{"group": p["group"] + 1, "name": p["name"], "households": p["households"],
                          "pct_households": round(p["pct_households"], 2),
                          "dominant_activities": "; ".join(p["dominant_activities"]),
                          "secondary_activities": "; ".join(p["secondary_activities"]),
                          "distinguishing_activities": "; ".join(p["distinguishing_activities"]),
                          "mean_activities": round(p["mean_activities"], 2),
                          "seasonal_migration_pct": round(p["seasonal_migration_pct"], 1),
                          "vocational_training_pct": round(p["vocational_training_pct"], 1),
                          "clusterwise_stability": p["confidence"]["clusterwise_stability_jaccard"],
                          "data_source": results["meta"]["data_source"]} for p in results["profiles"]])
    recs = pd.DataFrame([{"group": g["group"] + 1, "group_name": g["name"], **{k: r[k] for k in (
        "qualification", "nqr_code", "nsqf_level", "sector", "activity_label", "relation", "evidence_status",
        "confidence", "entry_requirement", "eligible_household_share", "currently_valid_on_nqr", "valid_till",
        "estimated_trainee_households", "reason", "source_url")}, "data_source": results["meta"]["data_source"]}
        for g in results["recommendations"] for r in g["recommendations"]])
    plan = pd.DataFrame([{**{k: v for k, v in r.items() if k != "groups"}, "groups": "; ".join(r["groups"]),
                          "evidence": "; ".join(r["evidence"])} for r in results["training_plan"]])
    return {"cluster_summary.csv": prof, "recommendations.csv": recs, "skill_plan.csv": plan}
