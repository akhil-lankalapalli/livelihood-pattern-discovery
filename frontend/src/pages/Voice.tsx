import { motion } from "framer-motion";
import { Mic, MicOff, Play, Send, Volume2, VolumeX } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { actLabel, useMeta } from "../App";
import AssessmentView from "../components/Assessment";
import { Callout, Page, Panel, Pill, Select } from "../components/ui";
import { postJSON } from "../lib/api";

type Msg = { role: "assistant" | "user"; text: string };
const SR: any = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
const LANGS = [{ value: "en", label: "English (India)", bcp: "en-IN" }, { value: "hi", label: "हिन्दी (Hindi)", bcp: "hi-IN" }];
const EDU: Record<string, string> = { none: "No schooling", primary: "Primary", middle: "Middle", secondary: "Class 10", higher_secondary: "Class 12", graduate: "Graduate" };

export default function Voice() {
  const meta = useMeta();
  const [lang, setLang] = useState("en");
  const [sid, setSid] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [slots, setSlots] = useState<any>(null);
  const [state, setState] = useState("");
  const [text, setText] = useState("");
  const [listening, setListening] = useState(false);
  const [speak, setSpeak] = useState(true);
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const rec = useRef<any>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const bcp = LANGS.find((l) => l.value === lang)!.bcp;

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [msgs]);
  useEffect(() => () => { window.speechSynthesis?.cancel(); rec.current?.abort?.(); }, []);

  const say = (t: string) => {
    if (!speak || !window.speechSynthesis || !t) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(t);
    u.lang = bcp;
    const v = window.speechSynthesis.getVoices().find((x) => x.lang === bcp) || window.speechSynthesis.getVoices().find((x) => x.lang.startsWith(lang));
    if (v) u.voice = v;
    u.rate = 0.95;
    window.speechSynthesis.speak(u);
  };
  const handle = (r: any) => {
    setSlots(r.slots); setState(r.state);
    if (r.prompt) { setMsgs((m) => [...m, { role: "assistant", text: r.prompt }]); say(r.prompt); }
    if (r.assessment) setResult(r.assessment);
    if (r.done) setSid(null);
  };
  const start = async () => {
    setErr(null); setResult(null); setMsgs([]);
    try { const r = await postJSON(`/api/assistant/start?lang=${lang}`); setSid(r.session_id); handle(r); }
    catch (e: any) { setErr(e.message); }
  };
  const send = async (t: string) => {
    if (!sid || !t.trim()) return;
    setMsgs((m) => [...m, { role: "user", text: t }]); setText("");
    try { handle(await postJSON("/api/assistant/turn", { session_id: sid, text: t })); } catch (e: any) { setErr(e.message); }
  };
  const listen = () => {
    if (!SR) return;
    if (listening) { rec.current?.stop(); return; }
    window.speechSynthesis?.cancel();
    const r = new SR();
    r.lang = bcp; r.interimResults = false; r.maxAlternatives = 1;
    r.onresult = (e: any) => send(e.results[0][0].transcript);
    r.onerror = (e: any) => setErr(`Speech recognition: ${e.error}. You can type instead.`);
    r.onend = () => setListening(false);
    rec.current = r; setListening(true); r.start();
  };

  return (
    <Page kicker="Voice assistant" title="Map a household's livelihood by conversation"
      lead="An accessible, optional alternative to the form. The assistant asks for consent, collects all income activities, months worked, migration, education and skills, reads back a summary, and saves only after confirmation.">
      <div className="grid gap-5 xl:grid-cols-[1.2fr_1fr]">
        <Panel title="Conversation" right={
          <div className="flex items-end gap-2">
            <Select label="Language" value={lang} onChange={(v) => { setLang(v); setSid(null); }} options={LANGS} />
            <button onClick={() => setSpeak(!speak)} title={speak ? "Mute voice" : "Speak replies"} className="h-9 rounded-lg border border-line px-2.5 text-ink-2">{speak ? <Volume2 size={16} /> : <VolumeX size={16} />}</button>
          </div>}>
          {!SR && <div className="mb-3"><Callout tone="warn">This browser has no speech recognition. Use Chrome or Edge for voice, or type your answers below. Text-to-speech {window.speechSynthesis ? "is available" : "is not available"}.</Callout></div>}
          <div className="h-[380px] space-y-2.5 overflow-y-auto rounded-lg bg-canvas p-3">
            {msgs.length === 0 && <div className="grid h-full place-items-center text-center text-[13px] text-ink-3">
              <div><button onClick={start} className="mx-auto mb-3 grid h-14 w-14 place-items-center rounded-full bg-accent text-white shadow-lg shadow-accent/30 hover:bg-accent-deep"><Play size={22} /></button>
                Start a conversation in {LANGS.find((l) => l.value === lang)!.label}</div></div>}
            {msgs.map((m, i) => (
              <motion.div key={i} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }}
                className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-[13px] leading-relaxed ${m.role === "assistant" ? "bg-white text-ink shadow-card" : "ml-auto bg-ink text-white"}`}>{m.text}</motion.div>))}
            <div ref={bottom} />
          </div>
          <div className="mt-3 flex items-center gap-2">
            <button onClick={listen} disabled={!sid || !SR} aria-label="Speak"
              className={`grid h-11 w-11 shrink-0 place-items-center rounded-full text-white transition disabled:opacity-30 ${listening ? "animate-pulse bg-rose-600" : "bg-accent hover:bg-accent-deep"}`}>
              {listening ? <MicOff size={18} /> : <Mic size={18} />}</button>
            <input value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && send(text)} disabled={!sid}
              placeholder={sid ? (lang === "hi" ? "यहाँ लिखें या माइक दबाएँ…" : "Type a reply or press the mic…") : "Start a conversation first"}
              className="h-11 flex-1 rounded-lg border border-line px-3 text-[13px] outline-none focus:border-accent disabled:bg-canvas" />
            <button onClick={() => send(text)} disabled={!sid} className="grid h-11 w-11 place-items-center rounded-lg border border-line text-ink disabled:opacity-30" aria-label="Send"><Send size={16} /></button>
            {msgs.length > 0 && <button onClick={start} className="h-11 rounded-lg border border-line px-3 text-[12.5px] text-ink-2">Restart</button>}
          </div>
          {err && <p className="mt-2 text-[12px] text-rose-700">{err}</p>}
        </Panel>
        <Panel title="What the assistant has understood" note="Only values actually heard are filled. The words matched are shown as evidence.">
          {!slots ? <p className="text-[13px] text-ink-3">Nothing yet.</p> : (
            <dl className="space-y-3 text-[13px]">
              <div><dt className="text-[11.5px] font-medium text-ink-3">Activities</dt>
                <dd className="mt-1 flex flex-wrap gap-1.5">{slots.activities.length ? slots.activities.map((a: string) => (
                  <Pill key={a} tone={a === slots.primary_occupation ? "ink" : "accent"}>{actLabel(meta, a)} <span className="opacity-70">“{slots.evidence[a]}”</span></Pill>)) : "–"}</dd></div>
              <div><dt className="text-[11.5px] font-medium text-ink-3">Main income</dt><dd>{slots.primary_occupation ? actLabel(meta, slots.primary_occupation) : "–"}</dd></div>
              <div><dt className="text-[11.5px] font-medium text-ink-3">Months per year</dt><dd>{Object.keys(slots.months).length ? Object.entries(slots.months).map(([a, m]) => `${actLabel(meta, a)}: ${m}`).join(" · ") : "–"}</dd></div>
              <div className="grid grid-cols-2 gap-3">
                <div><dt className="text-[11.5px] font-medium text-ink-3">Seasonal migration</dt><dd>{slots.seasonal_migration === null ? "–" : slots.seasonal_migration ? "Yes" : "No"}</dd></div>
                <div><dt className="text-[11.5px] font-medium text-ink-3">Highest education</dt><dd>{slots.highest_education_in_household ? EDU[slots.highest_education_in_household] : "–"}</dd></div>
                <div><dt className="text-[11.5px] font-medium text-ink-3">Existing skill</dt><dd>{slots.existing_vocational_skill ?? "–"}</dd></div>
                <div><dt className="text-[11.5px] font-medium text-ink-3">Training received</dt><dd>{slots.received_vocational_training === null ? "–" : slots.received_vocational_training ? "Yes" : "No"}</dd></div>
              </div>
              <div className="pt-1"><Pill tone={state === "saved" ? "accent" : "neutral"}>state: {state}</Pill></div>
            </dl>)}
          <div className="mt-5"><Callout>Speech is converted to text by your browser (Web Speech API); in Chrome this may use Google's speech service. Language understanding runs on this platform's server with fixed rules, so it cannot invent answers. English and Hindi prompts are supported; other Indian languages depend on browser support and are not yet translated.</Callout></div>
        </Panel>
      </div>
      {result && <Panel className="mt-5" title="Saved household: livelihood group and recommendations"><AssessmentView a={result} activities={slots?.activities ?? []} /></Panel>}
    </Page>
  );
}
