import { Download, ExternalLink, ShieldCheck } from "lucide-react";
import { Choices, Source } from "./Conversation";
import type { Case, Local, Evidence } from "./types";
export function CaseFile({
  c,
  l,
  act,
  show,
  chat,
}: {
  c: Case;
  l: Local;
  act: (path: string, data?: object) => void;
  show: (refs: Evidence[]) => void;
  chat: () => void;
}) {
  const status: Record<string, string> = {
    AVAILABLE: l("Available", "उपलब्ध", "Available"),
    MISSING: l("Missing", "नहीं है", "Missing"),
    CONFIRMED: l("Confirmed", "पुष्टि हुई", "Confirmed"),
    NEEDS_CONFIRMATION: l("Check", "पुष्टि बाकी", "Check"),
    CONDITIONALLY_REQUIRED: l("Conditional", "शर्त पर", "Conditional"),
    NOT_ESTABLISHED: l("Unknown", "जानकारी नहीं", "Unknown"),
  };
  const roles: Record<string, string> = {
    required: l("Required", "ज़रूरी", "Required"),
    fact: l("Your answer", "आपका जवाब", "Aapka answer"),
    conditional: l("Only if yes", "हाँ होने पर", "Agar haan"),
    optional: l("Optional", "वैकल्पिक", "Optional"),
    unlisted: l("Unlisted", "सूची से बाहर", "Unlisted"),
  };
  return (
    <section className="review">
      <h2>
        {c.final
          ? c.summary
          : l("Your checklist", "आपकी सूची", "Aapki checklist")}
      </h2>
      <p>
        {c.intent} · {l("Still to confirm", "पुष्टि बाकी", "Baaki")}{" "}
        {c.unknown.length}
      </p>
      <Source show={show} evidence={c.sources[c.pathway]} />
      <div className="items">
        {c.rows.map((r) => (
          <article key={r.key} aria-label={r.name}>
            <div className="row">
              <b>{r.name}</b>
              <span className={r.status}>{status[r.status]}</span>
            </div>
            <small>
              {roles[r.role]} {r.condition}
            </small>
            {r.pending && (
              <strong>
                {l("Please confirm", "पुष्टि करें", "Confirm karein")} ·{" "}
                {r.pending === "yes"
                  ? l("Yes", "हाँ", "Haan")
                  : l("No", "नहीं", "Nahi")}
              </strong>
            )}
            <p>
              {r.explanation} {r.action}
            </p>
            {r.key && (
              <Source
                show={show}
                evidence={[
                  ...c.sources[r.key],
                  ...(r.action ? c.sources[c.referral] : []),
                ]}
              />
            )}
            {!r.locked && (
              <Choices
                l={l}
                value={r.value}
                choose={(value) => act("change", { field: r.key, value })}
              />
            )}
          </article>
        ))}
      </div>
      {c.stage === "review" ? (
        <button className="primary" onClick={() => act("review")}>
          {l(
            "Confirm & create case file",
            "पुष्टि करके फ़ाइल बनाएँ",
            "Confirm aur file banayein",
          )}
        </button>
      ) : !c.final ? (
        <button className="primary" onClick={chat}>
          {l("Continue conversation", "बात जारी रखें", "Chat jaari rakhein")}
        </button>
      ) : null}
      {c.final && (
        <div className="final">
          <h3>{l("Next step", "अगला कदम", "Agla step")}</h3>
          <p>{c.action}</p>
          <Source
            show={show}
            evidence={[
              ...c.sources[c.referral],
              ...c.rows
                .filter((r) => r.action)
                .flatMap((r) => c.sources[r.key]),
            ]}
          />
          <a
            className="primary"
            download
            href={"/api/cases/" + c.id + "/export.docx"}
          >
            <Download size={18} />
            {l(
              "Save Word document (.docx)",
              "वर्ड फ़ाइल सहेजें (.docx)",
              "Word file save karein (.docx)",
            )}
          </a>
          <a
            className="secondary"
            download
            href={"/api/cases/" + c.id + "/export"}
          >
            <Download size={18} />
            {l(
              "Download case file",
              "फ़ाइल डाउनलोड करें",
              "File download karein",
            )}{" "}
            · Markdown
          </a>
        </div>
      )}
    </section>
  );
}
export function EvidenceList({ items, l }: { items: Evidence[]; l: Local }) {
  return (
    <>
      <h2>{l("Source evidence", "स्रोत", "Sources")}</h2>
      {items.map((e, i) => (
        <article key={i}>
          <h3>{e.title}</h3>
          <small>
            {l("Requirement", "ज़रूरत", "Requirement")} · {e.rule} · {e.source}
          </small>
          <small>
            {e.authority} · {e.status.replace("_", " ")}
          </small>
          <b>
            {e.page ? "p. " + e.page + " · " : ""}
            {e.section}
          </b>
          <blockquote>{e.text}</blockquote>
          <small>
            {e.version} · {l("Publication", "प्रकाशन", "Publication")}{" "}
            {e.published || l("unknown", "अज्ञात", "unknown")}{" "}
            {e.checked &&
              " · " + l("Checked", "जाँच", "Checked") + " " + e.checked}
          </small>
          <details>
            <summary>SHA-256</summary>
            <code>{e.sha256}</code>
          </details>
          {e.url && (
            <a href={e.url} target="_blank" rel="noreferrer">
              <ShieldCheck size={16} />
              {l("Open source", "स्रोत खोलें", "Source kholein")}
              <ExternalLink size={14} />
            </a>
          )}
        </article>
      ))}
    </>
  );
}
