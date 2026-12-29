import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  AudioLines,
  Mic,
  Square,
  ArrowUp,
  Languages,
  Volume2,
  VolumeX,
  RotateCcw,
  RefreshCw,
  Check,
  ShieldCheck,
  ArrowUpRight,
  BookOpen,
  Download,
  X,
  ChevronDown,
  Footprints,
  FileText,
  Info,
  MessageCircle,
  Headphones,
} from "lucide-react";
import "@fontsource-variable/dm-sans";
import "@fontsource-variable/fraunces";
import "./styles.css";
import { Landscape } from "./Landscape";
import { Speech } from "./speech";
import type { Config, Case, Evidence } from "./types";

async function api(
  path: string,
  body?: object,
  method = body ? "POST" : "GET",
) {
  const res = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok)
    throw Error(
      res.status === 409
        ? "This case changed. Refresh before continuing."
        : "Unable to continue. Check your connection and retry. / फिर प्रयास करें।",
    );
  return res.status === 204 ? null : res.json();
}
function App() {
  const [config, setConfig] = useState<Config>(),
    [c, setCase] = useState<Case>(),
    [hi, setHi] = useState(false);
  const [sound, setSound] = useState(true),
    [draft, setDraft] = useState(""),
    [err, warn] = useState(""),
    [state, setState] = useState("idle"),
    [busy, setBusy] = useState(false);
  const [sources, setSources] = useState<Evidence[]>([]);
  const dialog = useRef<HTMLDialogElement>(null),
    thread = useRef<HTMLDivElement>(null);
  const [voice] = useState(() => new Speech(setState, warn, setDraft));
  const l = (en: string, h: string) => (hi ? h : en);
  const lang = hi ? "hi" : "en";
  const last = c?.history.at(-1);
  const base = "cases/" + c?.id;
  const active = state !== "idle";
  useEffect(() => {
    async function load() {
      const conf = await api("config");
      setConfig(conf);
      const id = sessionStorage.getItem("case");
      if (id) {
        const old = await api("cases/" + id);
        setHi(old.language === "hi");
        setCase(old);
      }
    }
    load().catch((e) => warn(e.message));
    return () => voice.stop();
  }, [voice]);
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  useEffect(() => {
    if (thread.current) thread.current.scrollTop = thread.current.scrollHeight;
  }, [last, busy]);
  async function ensure(): Promise<Case> {
    if (c) return c;
    const data = await api("cases", { language: lang });
    sessionStorage.setItem("case", data.id);
    setCase(data);
    return data;
  }
  async function act(action: string, data: object = {}) {
    if (busy || !config) return;
    setBusy(true);
    warn("");
    voice.stop();
    try {
      const current = await ensure();
      const res: Case = await api("cases/" + current.id + "/" + action, {
        revision: current.revision,
        ...data,
      });
      setCase(res);
      setDraft("");
      if (sound) voice.speak(config, res);
    } catch (e) {
      warn(String(e));
    } finally {
      setBusy(false);
    }
  }
  async function listen() {
    if (state === "listening") {
      voice.finish();
      return;
    }
    if (!config || busy) return;
    warn("");
    voice.stop();
    setBusy(true);
    try {
      const current = await ensure();
      void voice.listen(config, current);
    } catch (e) {
      warn(String(e));
    } finally {
      setBusy(false);
    }
  }
  async function reset() {
    if (
      c &&
      !confirm(
        l("Delete this case and start again?", "फ़ाइल हटाकर फिर शुरू करें?"),
      )
    )
      return;
    voice.stop();
    try {
      const id = sessionStorage.getItem("case");
      if (id) await api("cases/" + id, undefined, "DELETE");
      sessionStorage.removeItem("case");
      setCase(undefined);
      setDraft("");
      warn("");
      if (!config) location.reload();
    } catch (e) {
      warn(String(e));
    }
  }
  if (!config)
    return (
      <main>
        {err || "Opening VoiceBrain…"}
        {err && <button onClick={() => location.reload()}>Retry</button>}
      </main>
    );
  const listening = state === "listening";
  const status =
    busy || state === "thinking"
      ? l("Thinking…", "सोच रहे हैं…")
      : listening
        ? l("Listening · tap to stop", "सुन रहे हैं · रोकें")
        : state === "speaking"
          ? l("Speaking · tap to interrupt", "बोल रहे हैं · बीच में बोलें")
          : l("Tap to speak", "बोलने के लिए दबाएँ");
  const steps = hi
    ? [
        "आपकी ज़रूरत",
        "सेवा का रास्ता",
        "ज़रूरी जानकारी",
        "शर्तों की जाँच",
        "दस्तावेज़",
        "फ़ाइल की समीक्षा",
        "अगला कदम",
      ]
    : [
        "Understand your need",
        "Find your pathway",
        "Collect key details",
        "Check requirements",
        "Check documents",
        "Review your case file",
        "See your next step",
      ];
  const index = [
    "intake",
    "pathway",
    "information",
    "validation",
    "documents",
    "review",
    "next",
  ].indexOf(c?.stage || "intake");
  const current = Math.max(0, index);
  const choice = (key: string, selected?: string | null) => (
    <div className="choices">
      {[
        ["yes", "Yes", "हाँ"],
        ["no", "No", "नहीं"],
        ["unsure", "Not sure", "पता नहीं"],
      ].map(([value, en, h]) => (
        <button
          disabled={busy || listening}
          key={value}
          aria-pressed={selected === value}
          onClick={() => act("change", { field: key, value })}
        >
          {l(en, h)}
        </button>
      ))}
    </div>
  );
  function refs(keys: string[]) {
    const evidence = keys.flatMap((k) => c?.sources[k] || []);
    return evidence.length ? (
      <button
        className="source"
        onClick={() => {
          setSources(evidence);
          dialog.current?.showModal();
        }}
      >
        <BookOpen size={15} />
        {evidence[0].title} · p. {evidence[0].page}
        {evidence.length > 1 ? " +" + (evidence.length - 1) : ""}
        <ArrowUpRight size={14} />
      </button>
    ) : null;
  }
  const statuses: Record<string, string> = {
    AVAILABLE: l("Available", "उपलब्ध"),
    MISSING: l("Missing", "नहीं है"),
    CONFIRMED: l("Confirmed", "पुष्टि हुई"),
    NEEDS_CONFIRMATION: l("Unconfirmed", "पुष्टि बाकी"),
    CONDITIONALLY_REQUIRED: l("Conditional", "शर्त पर"),
    NOT_ESTABLISHED: l("Not established", "जानकारी नहीं"),
  };
  const roles: Record<string, string> = {
    required: l("Required", "ज़रूरी"),
    fact: l("Your answer", "आपका उत्तर"),
    optional: l("Optional", "वैकल्पिक"),
    conditional: l("Only if yes", "हाँ होने पर"),
    unlisted: l("Not listed", "सूची से बाहर"),
  };
  const mic = (
    <button
      className={"mic " + state}
      disabled={busy || state === "thinking"}
      aria-label={status}
      onClick={listen}
    >
      {listening ? <Square fill="currentColor" /> : <Mic />}
    </button>
  );
  return (
    <>
      <header>
        <div className="wrap bar">
          <div className="brand">
            <span>
              <AudioLines />
            </span>
            VoiceBrain <b>Citizen</b>
          </div>
          <div className="tools">
            <label>
              <Languages size={18} />
              <select
                aria-label="Language"
                value={lang}
                disabled={!!c || busy}
                onChange={(e) => setHi(e.target.value === "hi")}
              >
                <option value="en">English</option>
                <option value="hi">हिन्दी</option>
              </select>
              <ChevronDown size={15} />
            </label>
            <button
              aria-label="Toggle speech"
              aria-pressed={sound}
              onClick={() => {
                if (state === "speaking") voice.stop();
                setSound(!sound);
              }}
            >
              {sound ? <Volume2 /> : <VolumeX />}
            </button>
            <button disabled={busy} onClick={reset} aria-label="Start over">
              <RefreshCw />
              <span>{l("Start over", "फिर शुरू करें")}</span>
            </button>
          </div>
        </div>
      </header>
      <main className="wrap">
        <div className="kicker">
          <span>
            <span className="dot" />
            {config.demo
              ? l("Fictional demo", "काल्पनिक डेमो")
              : l("Reviewed pack", "समीक्षित पैक")}
          </span>
          <span>{config.name[+hi]}</span>
        </div>
        <div className="grid">
          <section className="card talk">
            {!last ? (
              <div className="hero">
                <Landscape />
                <div className="hello">
                  {l("Namaste", "नमस्ते")} <span>✳</span>
                </div>
                <h1>{l("How can I help you?", "मैं कैसे मदद करूँ?")}</h1>
                <p>
                  {l(
                    "Speak naturally in English, Hindi or a mix of both.",
                    "हिन्दी, अंग्रेज़ी या दोनों मिलाकर बोलें।",
                  )}
                </p>
                <div className={"sound " + (active ? "moving" : "")}>
                  {[false, true].map((m) => (
                    <div key={String(m)} className="wave">
                      {Array.from({ length: 19 }, (_, i) => (
                        <i
                          key={i}
                          style={{
                            height: [
                              6, 10, 18, 13, 27, 34, 19, 30, 46, 63, 31, 24, 50,
                              33, 27, 13, 21, 11, 6,
                            ][i],
                            animationDelay: -i * 0.117 + "s",
                          }}
                        />
                      ))}
                    </div>
                  ))}
                  {mic}
                </div>
                <strong aria-live="polite">{status}</strong>
              </div>
            ) : (
              <div className="thread" ref={thread} role="log">
                {c?.history.map((e, i) => (
                  <div key={i}>
                    <div className="human">{e.input}</div>
                    <div className="bot">
                      <AudioLines size={21} />
                      <div>
                        {e.reply}
                        {refs(e.references)}
                        {e.engine === "fallback" && (
                          <small>Gemini unavailable · rule mode</small>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
                {c?.current && last && !last.reply.includes(c.question) && (
                  <p>{c.question}</p>
                )}
                {c?.current && choice(c.current)}
                {busy && <p>{status}</p>}
              </div>
            )}
            <div className="composer">
              {last ? (
                <div className="controls">
                  {mic}
                  {active && (
                    <AudioLines aria-hidden="true" className="feedback" />
                  )}
                  <strong aria-live="polite">{status}</strong>
                  <span />
                  {active && (
                    <button onClick={() => voice.stop()}>
                      <Square />
                      {l("Stop", "रोकें")}
                    </button>
                  )}
                  <button
                    onClick={() => c && voice.speak(config, c)}
                    disabled={busy || listening}
                  >
                    <RotateCcw />
                    {l("Repeat", "दोहराएँ")}
                  </button>
                </div>
              ) : (
                <button
                  className="example"
                  disabled={busy || listening}
                  onClick={() => act("turn", { text: config.example[+hi] })}
                >
                  <MessageCircle size={17} />
                  {l("Try", "उदाहरण")} “{config.example[+hi]}”{" "}
                  <ArrowUpRight size={16} />
                </button>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (draft.trim()) act("turn", { text: draft });
                }}
              >
                <input
                  aria-label="Your message"
                  value={draft}
                  maxLength={500}
                  readOnly={listening}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder={
                    listening
                      ? status
                      : l(
                          "Or type your message here…",
                          "या यहाँ अपना संदेश लिखें…",
                        )
                  }
                />
                <button
                  aria-label="Send"
                  disabled={!draft.trim() || busy || listening}
                >
                  <ArrowUp />
                </button>
              </form>
              {err && (
                <p className="error" role="alert">
                  {err}
                </p>
              )}
              <small>
                {l(
                  "Check your words before sending. Leave out personal details.",
                  "भेजने से पहले जाँचें। निजी जानकारी न दें।",
                )}
              </small>
            </div>
          </section>
          <aside className="card">
            <div className="row">
              <Footprints />
              <h2>{l("Your journey", "आपकी यात्रा")}</h2>
            </div>
            <div className="track">
              <div style={{ width: ((current + 1) / 7) * 100 + "%" }} />
            </div>
            <ol>
              {steps.map((s, i) => (
                <li
                  key={s}
                  className={i === current ? "now" : i < current ? "done" : ""}
                  aria-current={i === current ? "step" : undefined}
                >
                  <span>{i < current ? <Check size={15} /> : i + 1}</span>
                  {s}
                </li>
              ))}
            </ol>
            <div className="mode">
              <Headphones />
              <div>
                <b>
                  {config.ai
                    ? "Gemini"
                    : l("Rule-based demo", "नियम आधारित डेमो")}
                </b>
                <small>
                  {config.stt} STT · {config.tts} TTS
                </small>
              </div>
            </div>
          </aside>
        </div>
        {c?.intent && (
          <section className="card review">
            <div className="row">
              <FileText />
              <h2>{c.final ? c.summary : l("Your checklist", "आपकी सूची")}</h2>
            </div>
            <p>
              {c.intent} {refs([c.pathway])}
            </p>
            <div className="items">
              {c.rows.map((r) => (
                <article key={r.key}>
                  <div className="row">
                    <b>{r.name}</b>
                    <span className={r.status}>{statuses[r.status]}</span>
                  </div>
                  <small>
                    {roles[r.role]} {r.condition}
                  </small>
                  <p>
                    {r.explanation} {r.action}
                  </p>
                  {r.key && refs([r.key])}
                  {!r.locked && choice(r.key, r.value)}
                </article>
              ))}
            </div>
            {c.stage === "review" && (
              <button
                className="primary"
                disabled={busy}
                onClick={() => act("review")}
              >
                {l("Confirm & create case file", "पुष्टि करके फ़ाइल बनाएँ")}
                <ArrowUpRight />
              </button>
            )}
            {c.final && (
              <div className="final">
                <h3>{l("Next step", "अगला कदम")}</h3>
                <p>{c.action}</p>
                {refs([
                  c.referral,
                  ...c.rows.filter((r) => r.action).map((r) => r.key),
                ])}
                <a
                  className="primary"
                  href={"/api/" + base + "/export"}
                  download
                >
                  <Download />
                  {l("Download case file", "फ़ाइल डाउनलोड करें")}
                </a>
              </div>
            )}
          </section>
        )}
        <footer>
          <ShieldCheck size={19} />
          <div>
            {config.notice}
            <small>
              {l(
                "Speech services may process audio externally. Start over deletes the saved case and unlocks language selection.",
                "बाहरी सेवा आवाज़ संसाधित कर सकती है। फिर शुरू करने से फ़ाइल मिटेगी और भाषा बदल सकेंगे।",
              )}
            </small>
          </div>
        </footer>
      </main>
      <dialog ref={dialog}>
        <div className="row">
          <Info />
          <h2>{l("Source evidence", "स्रोत")}</h2>
          <button aria-label="Close" onClick={() => dialog.current?.close()}>
            <X />
          </button>
        </div>
        {config.demo && <p>Fictional demo · काल्पनिक उदाहरण</p>}
        {sources.map((s, i) => (
          <article key={i}>
            <b>
              {s.title} · v{s.version}
            </b>
            <small>
              {s.source} · p. {s.page} · {s.section} · {s.rule}
            </small>
            <blockquote>{s.text}</blockquote>
          </article>
        ))}
      </dialog>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
