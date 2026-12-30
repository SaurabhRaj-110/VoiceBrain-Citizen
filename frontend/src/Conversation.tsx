import { useRef, useEffect } from "react";
import {
  Mic,
  Square,
  AudioLines,
  ArrowUpRight,
  LibraryBig,
  Files,
  IndianRupee,
  Headphones,
  ArrowUp,
  Paperclip,
  BookOpen,
  RotateCcw,
  ChevronRight,
} from "lucide-react";
import type { Case, Config, Local, Evidence } from "./types";

export function Source({
  evidence,
  show,
}: {
  evidence: Evidence[];
  show: (refs: Evidence[]) => void;
}) {
  if (!evidence.length) return null;
  evidence = Array.from(
    new Map(evidence.map((e) => [JSON.stringify(e), e])).values(),
  );
  const first = evidence[0];
  return (
    <button
      aria-haspopup="dialog"
      className="source"
      onClick={() => show(evidence)}
    >
      <BookOpen size={15} />
      {first.title} · {first.section}
      {evidence.length > 1 ? " +" + (evidence.length - 1) : ""}
      <ArrowUpRight size={14} />
    </button>
  );
}
export function Choices({
  l,
  value,
  choose,
}: {
  l: Local;
  value?: string | null;
  choose: (v: string) => void;
}) {
  return (
    <div className="choices">
      {[
        ["yes", l("Yes", "हाँ", "Haan")],
        ["no", l("No", "नहीं", "Nahi")],
        ["unsure", l("Not sure", "पता नहीं", "Pata nahi")],
      ].map(([id, label]) => (
        <button key={id} aria-pressed={value === id} onClick={() => choose(id)}>
          {label}
        </button>
      ))}
    </div>
  );
}
export function MicButton({
  l,
  state,
  tap,
  big = false,
}: {
  l: Local;
  state: string;
  tap: () => void;
  big?: boolean;
}) {
  const listening = state === "listening";
  const status = listening
    ? l("Stop listening", "सुनना रोकें", "Rokein")
    : state === "speaking"
      ? l("Interrupt and speak", "बीच में बोलें", "Beech mein bolein")
      : l("Tap to speak", "बोलने के लिए दबाएँ", "Bolne ke liye tap karein");
  const mic = (
    <button
      type="button"
      aria-label={status}
      className={"mic " + state}
      onClick={tap}
    >
      {listening ? <Square fill="currentColor" /> : <Mic />}
    </button>
  );
  if (!big) return mic;
  return (
    <div className={"orb " + state}>
      <Wave />
      {mic}
      <Wave />
    </div>
  );
}
function Wave() {
  return (
    <div className="wave" aria-hidden>
      {[
        6, 10, 8, 15, 26, 18, 10, 25, 43, 27, 21, 36, 56, 37, 17, 9, 23, 34, 21,
        12, 6,
      ].map((height, i) => (
        <i style={{ height, animationDelay: -0.13 * i + "s" }} key={i} />
      ))}
    </div>
  );
}
type Shared = {
  l: Local;
  config: Config;
  lang: number;
  state: string;
  listen: () => void;
  send: (v: string) => void;
};
export function Welcome({ l, config, lang, state, listen, send }: Shared) {
  const pilot = config.kind === "reference";
  const topics = [
    {
      icon: LibraryBig,
      name: !pilot
        ? l("Start checklist", "सूची शुरू करें", "Checklist shuru karein")
        : l(
            "Get a library card",
            "लाइब्रेरी कार्ड बनवाएँ",
            "Library card banwayein",
          ),
      text: config.example[lang] ?? config.example[1],
    },
    {
      icon: Files,
      name: l("Check documents", "दस्तावेज़ जाँचें", "Documents check karein"),
      text: pilot
        ? l(
            "Which documents are required?",
            "कौन से दस्तावेज चाहिए?",
            "Kaun se documents chahiye?",
          )
        : (config.example[lang] ?? config.example[1]) + " documents?",
    },
    {
      icon: IndianRupee,
      name: pilot
        ? l("Registration fee", "पंजीकरण शुल्क", "Registration fee")
        : l("Opening hours", "खुलने का समय", "Timing"),
      text: pilot
        ? l(
            "What is the registration fee?",
            "पंजीकरण शुल्क कितना है?",
            "Fee kitni hai?",
          )
        : "opening hours",
    },
    {
      icon: Headphones,
      name: !pilot
        ? l("Next step", "अगला कदम", "Agla step")
        : l("Talk to the library", "पुस्तकालय से संपर्क", "Library se baat"),
      text: pilot
        ? l(
            "How do I contact the library?",
            "पुस्तकालय से संपर्क कैसे करें?",
            "Library contact?",
          )
        : "next step",
    },
  ];
  return (
    <section className="hero">
      <h1>
        {l(
          "Namaste! How can I help?",
          "नमस्ते! मैं कैसे मदद करूँ?",
          "Namaste! Kaise madad karun?",
        )}
      </h1>
      <p>
        {!pilot
          ? (config.example[lang] ?? config.example[1])
          : l(
              "Ask about library membership in English, Hindi or Hinglish.",
              "सदस्यता के बारे में हिन्दी, अंग्रेज़ी या हिंग्लिश में पूछें।",
              "Library membership ke baare mein poochhein.",
            )}
      </p>
      <MicButton l={l} state={state} tap={listen} big />
      <strong>
        {state === "thinking"
          ? l("Processing…", "प्रक्रिया जारी है…", "Processing…")
          : state === "idle"
            ? l(
                "Tap to speak",
                "बोलने के लिए दबाएँ",
                "Bolne ke liye tap karein",
              )
            : l("I’m listening…", "मैं सुन रहा हूँ…", "Sun raha hoon…")}
      </strong>
      <div className="suggestions">
        {topics
          .filter((_, i) => config.kind !== "approved" || i === 0)
          .map(({ icon: Icon, name, text }, i) => (
            <button
              key={name}
              className={i === 0 ? "example" : ""}
              onClick={() => send(text)}
            >
              <span>
                <Icon />
              </span>
              {name}
              <ArrowUpRight size={17} />
            </button>
          ))}
      </div>
    </section>
  );
}

function ReadAlong({ text, index }: { text: string; index: number }) {
  if (index < 0) return <>{text}</>;
  const word = text.slice(index).match(/^\S+/)?.[0] || "";
  return (
    <>
      {text.slice(0, index)}
      <mark>{word}</mark>
      {text.slice(index + word.length)}
    </>
  );
}
export function Conversation({
  l,
  c,
  show,
  answer,
  word,
  busy,
  openCase,
  replay,
  start,
}: {
  start: () => void;
  l: Local;
  c: Case;
  show: (refs: Evidence[]) => void;
  answer: (v: string) => void;
  word: number;
  busy: boolean;
  openCase: () => void;
  replay: () => void;
}) {
  const log = useRef<HTMLDivElement>(null);
  const last = c.history.at(-1)!;
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [c.revision, busy]);
  return (
    <>
      <div className="thread" role="log" ref={log}>
        {c.history.map((e, i) => (
          <div key={i}>
            <div className="human">{e.input}</div>
            <div className="message">
              <span className="avatar">
                <AudioLines size={19} />
              </span>
              <div>
                <b>VoiceBrain</b>
                {[
                  "absent",
                  "unlisted",
                  "clarify",
                  "conflict",
                  "noise",
                ].includes(e.decision) && (
                  <small className="uncertain">
                    {e.decision === "conflict"
                      ? l(
                          "Sources disagree",
                          "स्रोतों में मतभेद",
                          "Sources disagree",
                        )
                      : l(
                          "Needs clarification",
                          "पुष्टि बाकी",
                          "Confirm karein",
                        )}
                  </small>
                )}
                <p>
                  <ReadAlong text={e.reply} index={e === last ? word : -1} />
                </p>
                <Source
                  evidence={e.references.flatMap((k) => c.sources[k] ?? [])}
                  show={show}
                />
                {e.engine === "fallback" && (
                  <small>
                    {l(
                      "Provider unavailable · local reply",
                      "सेवा उपलब्ध नहीं · स्थानीय उत्तर",
                      "Local reply",
                    )}
                  </small>
                )}
              </div>
            </div>
          </div>
        ))}
        {c.current && !last.reply.includes(c.question) && <p>{c.question}</p>}
        {c.current && <Choices l={l} choose={answer} />}
        {!c.intent && (
          <button className="caseLink" onClick={start}>
            {l("Start checklist", "सूची शुरू करें", "Checklist shuru karein")}
            <ChevronRight size={17} />
          </button>
        )}
        {c.intent && (
          <button className="caseLink" onClick={openCase}>
            {c.final
              ? l("View case file", "फ़ाइल देखें", "File dekhein")
              : l("Review checklist", "सूची जाँचें", "Checklist dekhein")}{" "}
            <ChevronRight size={17} />
          </button>
        )}
        {busy && <p>{l("Thinking…", "सोच रहे हैं…", "Soch rahe hain…")}</p>}
      </div>
      <button className="repeat" onClick={replay}>
        <RotateCcw size={15} />
        {l("Repeat", "दोहराएँ", "Repeat")}
      </button>
    </>
  );
}
export function Composer({
  stt,
  l,
  state,
  draft,
  setDraft,
  listen,
  send,
  upload,
  stop,
}: {
  l: Local;
  state: string;
  stt: string;
  draft: string;
  setDraft: (s: string) => void;
  listen: () => void;
  send: (s: string) => void;
  upload: () => void;
  stop: () => void;
}) {
  const listening = state === "listening",
    speaking = state === "speaking";
  return (
    <div className="inputArea">
      {listening && (
        <div className="partial" role="status">
          {stt === "gemini"
            ? l(
                "Gemini transcribes after you stop. No live preview.",
                "रोकने के बाद ही Gemini का पाठ मिलेगा।",
                "Stop ke baad transcript milega.",
              )
            : draft ||
              l(
                "Waiting for speech…",
                "बोलना शुरू करें…",
                "Bolna shuru karein…",
              )}
        </div>
      )}
      {state !== "idle" && (
        <div className={"activity " + state} role="status">
          <Wave />
          {listening
            ? l("Listening…", "सुन रहे हैं…", "Listening…")
            : speaking
              ? l("Speaking…", "बोल रहे हैं…", "Speaking…")
              : l("Processing audio…", "ऑडियो की जाँच…", "Processing…")}
          <button onClick={stop}>
            <Square size={13} />
            {l("Stop", "रोकें", "Rokein")}
          </button>
        </div>
      )}
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          if (draft.trim() && !listening && state !== "thinking") send(draft);
        }}
      >
        <button
          type="button"
          onClick={upload}
          aria-label={l("Read a document", "दस्तावेज़ पढ़ें")}
        >
          <Paperclip size={20} />
        </button>
        <input
          aria-label="Your message"
          maxLength={500}
          readOnly={listening || state === "thinking"}
          placeholder={
            listening
              ? l("Listening…", "सुन रहे हैं…")
              : l(
                  "Ask a question or type your answer…",
                  "सवाल या जवाब लिखें…",
                  "Apna sawaal likhein…",
                )
          }
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
        />
        <MicButton l={l} tap={listen} state={state} />
        <button
          type="submit"
          aria-label="Send"
          disabled={listening || state === "thinking" || !draft.trim()}
        >
          <ArrowUp size={22} />
        </button>
      </form>
      <small>
        {l(
          "Review before sending. Leave out personal details.",
          "भेजने से पहले जाँचें। निजी जानकारी न दें।",
          "Bhejne se pehle check karein. Personal details na dein.",
        )}
      </small>
    </div>
  );
}
