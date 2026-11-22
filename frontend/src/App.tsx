import { AnimatePresence } from "framer-motion";
import {
  BarChart3, Boxes, Database, FileText, GraduationCap, LayoutDashboard, Mic, Network, UserRoundSearch,
} from "lucide-react";
import { createContext, useContext, useEffect, useState } from "react";
import { Loading } from "./components/ui";
import { useApi } from "./lib/api";
import ClusterIntel from "./pages/ClusterIntel";
import DataSources from "./pages/DataSources";
import Discovery from "./pages/Discovery";
import Evaluation from "./pages/Evaluation";
import HouseholdMapping from "./pages/HouseholdMapping";
import Overview from "./pages/Overview";
import Reports from "./pages/Reports";
import Skills from "./pages/Skills";
import Voice from "./pages/Voice";

export type Meta = {
  activities: { id: string; label: string; short: string; sector: string }[];
  sectors: string[]; education_levels: string[]; regions: string[]; blocks: Record<string, string[]>;
  groups: { group: number; name: string }[]; data_source: string; run: any;
};
const MetaCtx = createContext<Meta | null>(null);
export const useMeta = () => useContext(MetaCtx)!;
export const actLabel = (m: Meta, id: string) => m.activities.find((a) => a.id === id)?.short ?? id;
export const groupName = (m: Meta, g: number) => m.groups.find((x) => x.group === g)?.name ?? `Group ${g + 1}`;

const NAV = [
  { id: "overview", label: "Overview", icon: LayoutDashboard, el: Overview },
  { id: "household", label: "Household Mapping", icon: UserRoundSearch, el: HouseholdMapping },
  { id: "discovery", label: "Livelihood Discovery", icon: Network, el: Discovery },
  { id: "clusters", label: "Cluster Intelligence", icon: Boxes, el: ClusterIntel },
  { id: "skills", label: "Skill Recommendations", icon: GraduationCap, el: Skills },
  { id: "voice", label: "Voice Assistant", icon: Mic, el: Voice },
  { id: "reports", label: "Reports", icon: FileText, el: Reports },
  { id: "evaluation", label: "Model Evaluation", icon: BarChart3, el: Evaluation },
  { id: "data", label: "Data Sources", icon: Database, el: DataSources },
];

function useHash() {
  const read = () => (window.location.hash.replace("#/", "") || "overview");
  const [h, setH] = useState(read());
  useEffect(() => {
    const f = () => setH(read());
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  return h;
}

export default function App() {
  const { data: meta, error } = useApi<Meta>("/api/meta");
  const route = useHash();
  const page = NAV.find((n) => n.id === route) ?? NAV[0];
  const Comp = page.el;
  const synthetic = meta?.data_source === "SYNTHETIC_DEMO";
  return (
    <div className="flex min-h-full">
      <aside className="sticky top-0 hidden h-screen w-[236px] shrink-0 flex-col border-r border-line bg-white lg:flex">
        <div className="border-b border-line px-5 pb-4 pt-5">
          <div className="flex items-center gap-2">
            <div className="grid h-8 w-8 place-items-center rounded-lg bg-ink text-white">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="6" cy="7" r="2.5" /><circle cx="17" cy="6" r="2.5" /><circle cx="12" cy="17" r="2.5" />
                <path d="M8 8.5l2.8 6.5M14.7 7.2l-1.6 7.5M8.5 7l6-.8" strokeOpacity=".55" />
              </svg>
            </div>
            <div>
              <div className="text-[13.5px] font-semibold leading-tight text-ink">Livelihood Intelligence</div>
              <div className="text-[11px] text-ink-3">SIH26097 · MoSJE · PM-AJAY</div>
            </div>
          </div>
        </div>
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-4">
          {NAV.map((n, i) => {
            const active = n.id === page.id;
            return (
              <a key={n.id} href={`#/${n.id}`}
                className={`group flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] transition-colors ${active
                  ? "bg-ink text-white" : "text-ink-2 hover:bg-canvas"}`}>
                <n.icon size={16} strokeWidth={active ? 2.2 : 1.8} className={active ? "" : "text-ink-3 group-hover:text-ink"} />
                <span className="font-medium">{n.label}</span>
                {i === 0 && <span className="sr-only">(home)</span>}
              </a>
            );
          })}
        </nav>
        <div className="border-t border-line p-4 text-[11px] leading-relaxed text-ink-3">
          Groups come from unsupervised clustering of each household's full activity mix.
          Recommendations are planning aids, not guarantees.
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        <div className="sticky top-0 z-20 flex h-12 items-center justify-between gap-3 border-b border-line bg-white/90 px-6 backdrop-blur lg:px-10">
          <select className="rounded-md border border-line px-2 py-1 text-[13px] lg:hidden" value={page.id}
            onChange={(e) => (window.location.hash = `#/${e.target.value}`)}>
            {NAV.map((n) => <option key={n.id} value={n.id}>{n.label}</option>)}
          </select>
          <div className="hidden text-[12.5px] text-ink-3 lg:block">{page.label}</div>
          {meta && (
            <div className="flex items-center gap-2 text-[11.5px]">
              {synthetic ? (
                <span title="All household records are computer-generated for demonstration. They are not real households."
                  className="rounded-full border border-warn/30 bg-warn-soft px-2.5 py-1 font-semibold text-warn">
                  SYNTHETIC DEMO DATA · not real households
                </span>
              ) : <span className="rounded-full bg-accent-soft px-2.5 py-1 font-semibold text-accent">{meta.data_source}</span>}
              <span className="hidden font-mono text-ink-3 md:inline">pipeline v{meta.run.pipeline_version} · seed {meta.run.seed}</span>
            </div>
          )}
        </div>
        {!meta ? <div className="p-10"><Loading error={error} /></div> : (
          <MetaCtx.Provider value={meta}>
            <AnimatePresence mode="wait"><Comp key={page.id} /></AnimatePresence>
          </MetaCtx.Provider>
        )}
      </div>
    </div>
  );
}
