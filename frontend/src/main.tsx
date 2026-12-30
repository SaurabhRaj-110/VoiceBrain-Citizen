import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  AudioLines,
  Plus,
  MessageSquare,
  Files,
  ChevronDown,
  Globe2,
  UserRound,
  Volume2,
  VolumeX,
  Trash2,
  History,
  Settings2,
  BookOpen,
  Menu,
  ShieldCheck,
} from "lucide-react";
import "@fontsource-variable/dm-sans";
import "./styles.css";
import type { Config, Case, Session, Recent, Evidence, Local } from "./types";
import { measure } from "./metrics";
import { Speech } from "./speech";
import { api } from "./api";
import { Welcome, Composer, Conversation } from "./Conversation";
import { Account, Modal, Reader } from "./Panels";
import { CaseFile, EvidenceList } from "./CaseFile";

const languages = ["en", "hi", "hi-en"];
type Panel =
  | "account"
  | "sources"
  | "reader"
  | "privacy"
  | "history"
  | "consent"
  | null;
type AudioAction = "listen" | "speak" | "enable" | "permission";
function App() {
  const [config, setConfig] = useState<Config>(),
    [session, setSession] = useState<Session>(),
    [cases, setCases] = useState<Recent[]>([]);
  const [c, setCase] = useState<Case>(),
    [lang, setLang] = useState(0),
    [tab, setTab] = useState(false);
  const [panel, setPanel] = useState<Panel>(null),
    [refs, setRefs] = useState<Evidence[]>([]);
  const [draft, setDraft] = useState(""),
    [busy, setBusy] = useState(false),
    [error, warn] = useState("");
  const [interrupted, setInterrupted] = useState(false);
  const [sound, setSound] = useState(false),
    [state, setState] = useState("idle"),
    [word, setWord] = useState(-1);
  const locked = useRef(false),
    next = useRef<AudioAction>("listen");
  const [voice] = useState(() => new Speech(setState, warn, setDraft, setWord));
  const l: Local = (en, hi, mix) =>
    lang === 0 ? en : lang === 1 ? hi : (mix ?? en);
  const active = session?.guest || session?.username;
  const hasChat = !!c?.history.length;
  const current = c?.id;
  const path = (id: string) => "cases/" + id;
  function apply(data?: Case) {
    setCase(data);
    if (data) {
      sessionStorage.setItem("case", data.id);
      setLang(languages.indexOf(data.language));
    } else {
      sessionStorage.removeItem("case");
      setDraft("");
      setTab(false);
      setSound(false);
    }
  }
  async function run(fn: () => Promise<void>) {
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    warn("");
    try {
      await fn();
    } catch (err) {
      measure.finish(false);
      voice.stop();
      const message = String(err);
      warn(message);
      if (message.includes("Session expired")) {
        apply();
        setSession(undefined);
        setCases([]);
      }
      if (message.includes("Refresh") && current) {
        try {
          apply(await api<Case>(path(current)));
        } catch {
          apply();
        }
      }
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }
  async function recent() {
    setCases(await api<Recent[]>("cases"));
  }
  useEffect(() => {
    void run(async () => {
      const conf = await api<Config>("config");
      setConfig(conf);
      const auth = await api<Session>("session");
      setSession(auth);
      const id = sessionStorage.getItem("case");
      if (auth.guest || auth.username) {
        await recent();
        if (id) {
          try {
            const saved = await api<Case>(path(id));
            apply(saved);
            setTab(!!saved.final);
          } catch {
            apply();
          }
        }
      } else if (conf.require_account) setPanel("account");
    });
    return () => voice.stop();
  }, [voice]);
  useEffect(() => {
    document.documentElement.lang =
      languages[lang] === "hi-en" ? "hi-Latn" : languages[lang];
  }, [lang]);
  async function ensure() {
    if (c) return c;
    if (!active) {
      if (config?.require_account) {
        setPanel("account");
        throw Error("Please sign in");
      }
      setSession(await api<Session>("auth/guest", {}));
    }
    const created = await api<Case>("cases", { language: languages[lang] });
    apply(created);
    return created;
  }
  function show(e: Evidence[]) {
    voice.stop();
    setRefs(e);
    setPanel("sources");
  }
  function open(p: Panel) {
    voice.stop();
    warn("");
    setPanel(p);
  }
  function act(kind: string, body: object = {}) {
    voice.stop();
    void run(async () => {
      const data = await ensure();
      if (kind === "turn") measure.submit(data.id);
      const res = await api<Case>(path(data.id) + "/" + kind, {
        revision: data.revision,
        ...body,
      });
      apply(res);
      if (kind === "turn") {
        setDraft("");
        measure.reply(res.metrics ?? {});
        if (!config || !res.consent || !sound) measure.finish(true);
      }
      if (kind === "review") setTab(true);
      if (config && res.consent && sound) voice.speak(config, res);
      await recent();
    });
  }
  useEffect(() => {
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape" && state !== "idle") {
        voice.stop();
        measure.reset();
      }
    };
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [voice, state]);
  function speak(action: AudioAction, approved = false) {
    if (!config) return;
    setInterrupted(state === "speaking" && action === "listen");
    if (action === "listen" && state === "listening") {
      voice.finish();
      return;
    }
    voice.stop();
    if (!approved && !c?.consent) {
      next.current = action;
      setPanel("consent");
      return;
    }
    void run(async () => {
      let data = await ensure();
      if (!data.consent) {
        data = await api<Case>(path(data.id) + "/preferences", {
          revision: data.revision,
          language: data.language,
          consent: true,
        });
        apply(data);
        setSound(true);
      }
      if (action === "enable") setSound(true);
      if (action === "listen") void voice.listen(config, data);
      if (action === "speak") voice.speak(config, data);
    });
  }
  function newChat() {
    voice.stop();
    measure.reset();
    apply();
    setPanel(null);
    warn("");
  }
  function remove(id: string) {
    if (
      !confirm(
        l(
          "Delete this case permanently?",
          "इस फ़ाइल को हटाएँ?",
          "File delete karein?",
        ),
      )
    )
      return;
    voice.stop();
    void run(async () => {
      await api(path(id), undefined, "DELETE");
      if (current === id) newChat();
      await recent();
    });
  }
  if (!config)
    return (
      <div className="loading" role="status">
        {error || "Opening VoiceBrain…"}
        {error && <button onClick={() => location.reload()}>Retry</button>}
      </div>
    );
  const name = config.name[lang] ?? config.name[1];
  const history = (
    <div className="recent">
      <h3>
        <History size={16} />
        {l("Recent chats", "हाल की बातचीत", "Recent chats")}
      </h3>
      {!cases.length ? (
        <small>
          {l(
            "Your conversations will appear here.",
            "आपकी बातचीत यहाँ दिखेगी।",
            "Aapki chats yahan dikhengi.",
          )}
        </small>
      ) : (
        cases.map((r, i) => (
          <div
            className={current === r.id ? "entry current" : "entry"}
            key={r.id}
          >
            <button
              disabled={busy}
              onClick={() => {
                voice.stop();
                void run(async () => {
                  apply(await api<Case>(path(r.id)));
                  setDraft("");
                  setTab(r.final);
                  setPanel(null);
                  setSound(false);
                });
              }}
            >
              <MessageSquare size={15} />
              <span>
                {name}
                <small>
                  {new Date(r.updated.replace(" ", "T") + "Z").toLocaleString(
                    "en-IN",
                    {
                      month: "short",
                      day: "numeric",
                      hour: "numeric",
                      minute: "2-digit",
                    },
                  )}
                </small>
              </span>
            </button>
            <button
              disabled={busy}
              aria-label={"Delete case " + (i + 1)}
              onClick={() => remove(r.id)}
            >
              <Trash2 size={15} />
            </button>
          </div>
        ))
      )}
    </div>
  );
  const account = (
    <button
      className="user"
      onClick={() => open(session?.username ? "privacy" : "account")}
    >
      <UserRound size={18} />
      {session?.username || l("Sign in", "साइन इन", "Sign in")}
    </button>
  );
  const start = (
    <button className="new" onClick={newChat} disabled={busy}>
      <Plus size={18} />
      {l("New chat", "नई बातचीत", "New chat")}
    </button>
  );
  const privacy = (
    <button onClick={() => open("privacy")}>
      <Settings2 size={18} />
      {l("Settings", "सेटिंग", "Settings")}
    </button>
  );
  return (
    <div className="layout">
      <aside>
        <div className="brand">
          <AudioLines />
          VoiceBrain
        </div>
        {start}
        {history}
        <div className="bottom">
          {privacy}
          {account}
        </div>
      </aside>
      <main>
        <header>
          <button
            className="mobile"
            onClick={() => open("history")}
            aria-label="Menu"
          >
            <Menu />
          </button>
          <b className="mobile">VoiceBrain</b>
          <div className="switch">
            <button aria-pressed={!tab} onClick={() => setTab(false)}>
              <MessageSquare />
              {l("Conversation", "बातचीत", "Chat")}
            </button>
            <button
              disabled={!c?.intent}
              aria-pressed={tab}
              onClick={() => setTab(true)}
            >
              <Files />
              {l("Case file", "मेरी फ़ाइल", "Case file")}
            </button>
          </div>
          <div className="tools">
            <label>
              <Globe2 />
              <select
                disabled={busy}
                aria-label="Language"
                value={languages[lang]}
                onChange={(e) => {
                  const language = e.target.value;
                  voice.stop();
                  if (c) act("preferences", { language, consent: c.consent });
                  else setLang(languages.indexOf(language));
                }}
              >
                <option value="en">English</option>
                <option value="hi">हिन्दी</option>
                <option value="hi-en">Hinglish</option>
              </select>
              <ChevronDown />
            </label>
            <button
              aria-pressed={sound}
              aria-label="Toggle speech"
              disabled={busy}
              onClick={() => {
                if (sound) {
                  voice.stop();
                  setSound(false);
                } else speak("enable");
              }}
            >
              {sound ? <Volume2 /> : <VolumeX />}
            </button>
          </div>
        </header>
        <div className="workspace">
          <div className="service">
            <BookOpen size={15} />
            {name}
            <span>
              {config.demo
                ? l("Fictional demo", "काल्पनिक डेमो", "Fictional demo")
                : config.kind === "reference"
                  ? l(
                      "Public source pilot",
                      "सार्वजनिक स्रोत पायलट",
                      "Public source pilot",
                    )
                  : l("Reviewed pack", "समीक्षित स्रोत", "Reviewed pack")}
            </span>
          </div>
          {busy && (
            <div className="progress" role="status">
              {l("Working…", "प्रक्रिया जारी है…", "Working…")}
            </div>
          )}
          {error && !panel && (
            <div className="error" role="alert">
              {error}
              <button
                aria-label={l("Dismiss", "बंद करें")}
                onClick={() => warn("")}
              >
                ×
              </button>
            </div>
          )}
          {interrupted && state === "listening" && (
            <small role="status">
              {l(
                "Playback stopped. Listening now.",
                "आवाज़ रोकी। अब सुन रहा हूँ।",
                "Playback ruka. Ab boliye.",
              )}
            </small>
          )}
          <fieldset
            aria-busy={busy}
            disabled={busy}
            className={
              "content " + (tab ? "caseView" : hasChat ? "chatView" : "home")
            }
          >
            {tab && c?.intent ? (
              <CaseFile
                c={c}
                l={l}
                act={act}
                show={show}
                chat={() => setTab(false)}
              />
            ) : (
              <>
                {c && hasChat ? (
                  <Conversation
                    start={() =>
                      act("turn", {
                        text: config.example[lang] ?? config.example[1],
                      })
                    }
                    l={l}
                    c={c}
                    show={show}
                    word={word}
                    busy={busy}
                    openCase={() => setTab(true)}
                    replay={() => speak("speak")}
                    answer={(value) =>
                      act("change", { field: c.current, value })
                    }
                  />
                ) : (
                  <Welcome
                    l={l}
                    config={config}
                    lang={lang}
                    state={state}
                    listen={() => speak("listen")}
                    send={(text) => act("turn", { text })}
                  />
                )}
                <Composer
                  stt={config.stt}
                  l={l}
                  state={state}
                  draft={draft}
                  setDraft={setDraft}
                  stop={() => voice.stop()}
                  send={(text) => act("turn", { text })}
                  listen={() => speak("listen")}
                  upload={() => {
                    void run(async () => {
                      await ensure();
                      open("reader");
                    });
                  }}
                />
              </>
            )}
          </fieldset>
          {tab && state === "speaking" && (
            <button onClick={() => voice.stop()}>
              {l("Stop speaking", "आवाज़ रोकें", "Stop")}
            </button>
          )}
          <footer>
            <ShieldCheck size={15} />
            {l(
              config.notice,
              "यह सहायक सिर्फ़ तैयारी में मदद करता है। पात्रता तय नहीं करता और आवेदन नहीं भेजता।",
              "Sirf taiyari mein madad. Eligibility decide ya application submit nahi hoti.",
            )}
          </footer>
        </div>
        <nav className="mobile">
          <button aria-pressed={!tab} onClick={() => setTab(false)}>
            <MessageSquare />
            {l("Chat", "बातचीत")}
          </button>
          <button
            disabled={!c?.intent}
            aria-pressed={tab}
            onClick={() => setTab(true)}
          >
            <Files />
            {l("Case file", "फ़ाइल")}
          </button>
          {privacy}
        </nav>
      </main>
      {panel && (
        <Modal close={() => setPanel(null)}>
          {panel === "history" && (
            <>
              {start}
              {history}
              {account}
            </>
          )}
          {panel === "sources" && <EvidenceList items={refs} l={l} />}
          {panel === "reader" && <Reader l={l} />}
          {panel === "account" && (
            <Account
              l={l}
              done={(s) => {
                newChat();
                setSession(s);
                setCases([]);
                void run(recent);
              }}
            />
          )}
          {(panel === "privacy" || panel === "consent") && (
            <>
              <h2>
                {l("Voice & privacy", "आवाज़ और गोपनीयता", "Voice aur privacy")}
              </h2>
              <p>
                {l(
                  "For this case, allow speech services to process audio and replies? Browser recognition can send audio off-device.",
                  "इस फ़ाइल में आवाज़ और उत्तर संसाधित करने की अनुमति दें? ब्राउज़र आवाज़ बाहर भेज सकता है।",
                  "Is case mein audio aur replies process karne dein? Browser audio bahar bhej sakta hai.",
                )}
              </p>
              <p>
                {config.stt} STT · {config.tts} TTS
                {config.stt === "gemini" &&
                  l(
                    " · Transcript after recording stops",
                    " · रिकॉर्डिंग के बाद पाठ",
                    " · Recording ke baad transcript",
                  )}
              </p>
              {config.ai && (
                <p>
                  {l(
                    "This also sends messages and case answers to Gemini.",
                    "संदेश और उत्तर Gemini को भी भेजे जाएँगे।",
                    "Messages aur answers Gemini ko bhi jayenge.",
                  )}
                </p>
              )}
              <p>
                {l(
                  "Cases expire after inactive days",
                  "निष्क्रिय दिनों के बाद फ़ाइल हटेगी",
                  "Inactive days ke baad files hatengi",
                )}{" "}
                · {config.retention_days}
              </p>
              {c?.consent ? (
                <button
                  className="primary"
                  onClick={() => {
                    setPanel(null);
                    setSound(false);
                    act("preferences", {
                      language: c.language,
                      consent: false,
                    });
                  }}
                >
                  {l(
                    "Disable provider access",
                    "अनुमति हटाएँ",
                    "Access band karein",
                  )}
                </button>
              ) : (
                <button
                  className="primary"
                  onClick={() => {
                    setPanel(null);
                    speak(
                      panel === "consent" ? next.current : "permission",
                      true,
                    );
                  }}
                >
                  {l(
                    "Allow for this case",
                    "इस फ़ाइल के लिए अनुमति दें",
                    "Is case ke liye allow",
                  )}
                </button>
              )}
              <button className="secondary" onClick={() => setPanel(null)}>
                {l("Back to chat", "वापस जाएँ", "Back to chat")}
              </button>
              {panel === "privacy" && (
                <>
                  {c && (
                    <button className="secondary" onClick={() => remove(c.id)}>
                      {l("Delete case", "फ़ाइल हटाएँ", "Delete case")}
                    </button>
                  )}
                  {session?.username && (
                    <details>
                      <summary>{l("Change password", "पासवर्ड बदलें")}</summary>
                      <form
                        className="account"
                        onSubmit={(e) => {
                          e.preventDefault();
                          const data = Object.fromEntries(
                            new FormData(e.currentTarget),
                          );
                          void run(async () => {
                            await api("auth/password", data);
                            setSession(undefined);
                            setCases([]);
                            newChat();
                            setPanel("account");
                          });
                        }}
                      >
                        <label>
                          {l("Current password", "मौजूदा पासवर्ड")}
                          <input
                            name="current"
                            autoComplete="current-password"
                            type="password"
                            minLength={15}
                            maxLength={128}
                            required
                          />
                        </label>
                        <label>
                          {l(
                            "New password · 15 characters minimum",
                            "नया पासवर्ड · कम से कम 15 अक्षर",
                          )}
                          <input
                            name="replacement"
                            autoComplete="new-password"
                            type="password"
                            minLength={15}
                            maxLength={128}
                            required
                          />
                        </label>
                        <button disabled={busy} className="primary">
                          {l(
                            "Update and sign out everywhere",
                            "बदलें और सभी जगह साइन आउट करें",
                          )}
                        </button>
                      </form>
                    </details>
                  )}
                  {session?.username ? (
                    <button
                      className="secondary"
                      onClick={() => {
                        void run(async () => {
                          await api("session", undefined, "DELETE");
                          setSession(undefined);
                          setCases([]);
                          newChat();
                        });
                      }}
                    >
                      {l("Sign out", "साइन आउट")}
                    </button>
                  ) : (
                    account
                  )}
                </>
              )}
            </>
          )}
          {error && <p role="alert">{error}</p>}
        </Modal>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
