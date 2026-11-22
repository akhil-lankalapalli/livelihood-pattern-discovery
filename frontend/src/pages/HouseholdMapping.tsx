import { Check, FlaskConical, Save } from "lucide-react";
import { useState } from "react";
import { actLabel, useMeta } from "../App";
import AssessmentView from "../components/Assessment";
import { Callout, Page, Panel, Select } from "../components/ui";
import { getJSON, postJSON } from "../lib/api";

const EDU_LABEL: Record<string, string> = { none: "No schooling", primary: "Primary (1–5)", middle: "Middle (6–8)", secondary: "Secondary (10)", higher_secondary: "Higher secondary (12)", graduate: "Graduate" };

export default function HouseholdMapping() {
  const meta = useMeta();
  const [acts, setActs] = useState<string[]>([]);
  const [primary, setPrimary] = useState("");
  const [months, setMonths] = useState<Record<string, number>>({});
  const [edu, setEdu] = useState("");
  const [migr, setMigr] = useState<"" | "yes" | "no">("");
  const [consent, setConsent] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [demoId, setDemoId] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const toggle = (a: string) => setActs((x) => (x.includes(a) ? x.filter((y) => y !== a) : [...x, a]));
  const body = () => ({
    activities: acts, primary_occupation: primary || null,
    months: Object.fromEntries(Object.entries(months).filter(([k, v]) => acts.includes(k) && v > 0)),
    highest_education_in_household: edu || null, seasonal_migration: migr === "" ? null : migr === "yes",
  });
  const run = async () => {
    setErr(null); setMsg(null);
    try { setResult(await postJSON("/api/assess", body())); } catch (e: any) { setErr(e.message); }
  };
  const save = async () => {
    setErr(null);
    try {
      const r = await postJSON("/api/households", { household: body(), consent, channel: "form", language: "en" });
      setResult(r.assessment); setMsg(`Saved as intake record #${r.id} (data source: USER_ENTERED, kept apart from training data).`);
    } catch (e: any) { setErr(e.message); }
  };
  const loadDemo = async () => {
    const d = await getJSON("/api/demo-case");
    setActs(d.input.activities); setPrimary(d.input.primary_occupation); setMonths(d.input.months);
    setEdu(d.input.highest_education_in_household || ""); setResult(d.assessment); setDemoId(d.household_id); setMsg(null);
  };

  return (
    <Page kicker="Household mapping" title="From one household to a skilling pathway"
      lead="Enter a household's livelihood activities (or load the demonstration case). The platform shows how the conventional view labels it, which data-driven group it belongs to, and which verified NSQF qualifications fit."
      actions={<button onClick={loadDemo} className="inline-flex items-center gap-2 rounded-lg bg-ink px-3.5 py-2 text-[13px] font-medium text-white hover:bg-ink-2"><FlaskConical size={15} /> Load demonstration household</button>}>
      <div className="grid gap-5 xl:grid-cols-[380px_1fr]">
        <Panel title="Household livelihood form" note="Same fields as the voice assistant. Nothing is saved without consent.">
          <div className="text-[12px] font-medium text-ink-3">Activities (select all that apply)</div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {meta.activities.map((a) => {
              const on = acts.includes(a.id);
              return (
                <button key={a.id} onClick={() => toggle(a.id)} title={a.label}
                  className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[12px] transition ${on ? "border-accent bg-accent text-white" : "border-line bg-white text-ink-2 hover:border-ink-3"}`}>
                  {on && <Check size={12} />}{a.short}
                </button>);
            })}
          </div>
          {acts.length > 0 && (
            <div className="mt-4 space-y-3">
              <Select label="Main source of income (primary occupation)" value={primary} onChange={setPrimary}
                options={[{ value: "", label: "Not stated" }, ...acts.map((a) => ({ value: a, label: actLabel(meta, a) }))]} />
              <div>
                <div className="mb-1 text-[11.5px] font-medium text-ink-3">Months per year (leave 0 if unknown)</div>
                <div className="space-y-1.5">
                  {acts.map((a) => (
                    <div key={a} className="grid grid-cols-[1fr_120px_28px] items-center gap-2 text-[12px]">
                      <span className="truncate text-ink-2">{actLabel(meta, a)}</span>
                      <input type="range" min={0} max={12} value={months[a] ?? 0} onChange={(e) => setMonths({ ...months, [a]: +e.target.value })} className="accent-[#0F766E]" aria-label={`months for ${a}`} />
                      <span className="text-right font-mono text-ink-3">{months[a] || "–"}</span>
                    </div>))}
                </div>
              </div>
            </div>)}
          <div className="mt-4 grid grid-cols-2 gap-3">
            <Select label="Highest education in household" value={edu} onChange={setEdu}
              options={[{ value: "", label: "Not stated" }, ...meta.education_levels.map((e) => ({ value: e, label: EDU_LABEL[e] }))]} />
            <Select label="Seasonal migration" value={migr} onChange={(v) => setMigr(v as any)}
              options={[{ value: "", label: "Not stated" }, { value: "yes", label: "Yes" }, { value: "no", label: "No" }]} />
          </div>
          <label className="mt-4 flex items-start gap-2 text-[12px] text-ink-2">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5 accent-[#0F766E]" />
            The household has agreed that this information may be saved for skilling planning.
          </label>
          <div className="mt-4 flex gap-2">
            <button disabled={!acts.length} onClick={run} className="flex-1 rounded-lg bg-accent px-3 py-2 text-[13px] font-medium text-white disabled:opacity-40">Assess household</button>
            <button disabled={!acts.length || !consent} onClick={save} className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-2 text-[13px] font-medium text-ink disabled:opacity-40"><Save size={14} /> Save</button>
          </div>
          {err && <p className="mt-3 text-[12px] text-rose-700">{err}</p>}
          {msg && <p className="mt-3 text-[12px] text-accent">{msg}</p>}
        </Panel>
        <div>
          {result ? (
            <Panel title={demoId ? `Demonstration case · ${demoId} (synthetic)` : "Assessment"}
              note={demoId ? "A synthetic household with activities in three or more sectors, chosen automatically by the API." : undefined}>
              <AssessmentView a={result} activities={acts} />
            </Panel>
          ) : (
            <Panel><div className="py-16 text-center">
              <div className="text-[15px] font-semibold text-ink">No household assessed yet</div>
              <p className="mx-auto mt-1 max-w-md text-[13px] text-ink-3">Select activities and press “Assess household”, or load the demonstration household to see the conventional vs discovered comparison.</p>
            </div></Panel>)}
          <div className="mt-4"><Callout>Assessment uses the saved model: the household's effort mix is placed at the nearest discovered group centre (Hellinger distance). Its own activities drive the recommendations.</Callout></div>
        </div>
      </div>
    </Page>
  );
}
