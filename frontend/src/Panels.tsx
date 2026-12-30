import { useEffect, useRef, useState, type ReactNode } from "react";
import { X } from "lucide-react";
import type { DocumentRead, Local, Session } from "./types";
import { api } from "./api";
export function Modal({
  children,
  close,
}: {
  children: ReactNode;
  close: () => void;
}) {
  const d = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    d.current?.showModal();
  }, []);
  return (
    <dialog aria-label="VoiceBrain" ref={d} onCancel={close}>
      <button className="close" aria-label="Close" onClick={close}>
        <X />
      </button>
      {children}
    </dialog>
  );
}
export function Account({ l, done }: { l: Local; done: (s: Session) => void }) {
  const [register, setRegister] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const title = register
    ? l("Create account", "खाता बनाएँ", "Account banayein")
    : l("Sign in", "साइन इन", "Sign in");
  return (
    <form
      className="account"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        const data = Object.fromEntries(new FormData(e.currentTarget));
        try {
          done(
            await api<Session>(
              "auth/" + (register ? "register" : "login"),
              data,
            ),
          );
        } catch (e) {
          setError(String(e));
        } finally {
          setBusy(false);
        }
      }}
    >
      <h2>{title}</h2>
      <p>
        {l(
          "Use a nickname. Signing in clears guest cases.",
          "उपनाम चुनें। साइन इन से अतिथि फ़ाइलें हटेंगी।",
          "Nickname use karein. Guest files sign in par hatengi.",
        )}
      </p>
      <label>
        {l("Username", "उपयोगकर्ता नाम", "Username")}
        <input
          autoComplete="username"
          name="username"
          pattern="[a-zA-Z0-9_\-]{3,40}"
          required
          minLength={3}
          maxLength={40}
        />
      </label>
      <label>
        {l(
          "Password · 15 characters minimum",
          "पासवर्ड · कम से कम 15 अक्षर",
          "Password · 15 characters minimum",
        )}
        <input
          type="password"
          name="password"
          autoComplete={register ? "new-password" : "current-password"}
          required
          minLength={15}
          maxLength={128}
        />
      </label>
      <button className="primary" disabled={busy}>
        {title}
      </button>
      <button type="button" onClick={() => setRegister(!register)}>
        {register
          ? l("Sign in", "साइन इन", "Sign in")
          : l("Create account", "खाता बनाएँ", "Create account")}
      </button>
      <p role="alert">{error}</p>
    </form>
  );
}
export function Reader({ l }: { l: Local }) {
  const [purpose, setPurpose] = useState("public");
  const [doc, setDoc] = useState<DocumentRead>(),
    [status, setStatus] = useState("");
  return (
    <>
      <h2>{l("Read a document", "दस्तावेज़ पढ़ें", "Document padhein")}</h2>
      <p>
        {l(
          "Use only public notices or synthetic supporting samples. Avoid ID cards or personal records. Text stays on this server during extraction and is never used as verified guidance.",
          "केवल सार्वजनिक सूचना या काल्पनिक उदाहरण भेजें। पहचान पत्र या निजी रिकॉर्ड न भेजें। इसका पाठ प्रमाणित मार्गदर्शन का स्रोत नहीं है।",
          "Sirf public notice ya synthetic sample bhejein. ID ya private record na bhejein. Yeh verified source nahi hai.",
        )}
      </p>
      <small>
        PDF · JPG · PNG · TXT · JSON · 5 MB · 5 {l("pages", "पृष्ठ", "pages")}
      </small>
      <label>
        {l("Document type", "दस्तावेज़ का प्रकार", "Document type")}{" "}
        <select
          value={purpose}
          onChange={(e) => {
            setPurpose(e.target.value);
            setDoc(undefined);
          }}
        >
          <option value="public">
            {l("Public notice", "सार्वजनिक सूचना", "Public notice")}
          </option>
          <option value="supporting">
            {l("Supporting sample", "सहायक उदाहरण", "Sample")}
          </option>
        </select>
      </label>
      <input
        key={purpose}
        type="file"
        aria-label="Document"
        accept=".pdf,.png,.jpg,.jpeg,.txt,.json"
        onChange={async (e) => {
          const f = e.target.files?.[0];
          if (!f) return;
          setDoc(undefined);
          if (f.size > 5242880) return setStatus("Maximum 5 MB");
          setStatus(l("Reading…", "पढ़ रहे हैं…", "Reading…"));
          e.target.disabled = true;
          try {
            setDoc(await api<DocumentRead>("document?purpose=" + purpose, f));
            setStatus("");
          } catch (error) {
            setStatus(String(error));
          } finally {
            e.target.disabled = false;
          }
        }}
      />
      <p role="status">{status}</p>
      {doc && (
        <>
          <b>{l("Unverified preview", "अपुष्ट पाठ", "Unverified preview")}</b>
          {doc.pages.map((p) => (
            <article key={p.page}>
              <small>
                p. {p.page} {p.ocr ? "· OCR" : ""} · {p.topics.join(", ")}
              </small>
              {p.needs_review && (
                <strong>
                  {l(
                    "Check the text against the original. OCR may be wrong.",
                    "मूल से मिलाएँ। पाठ में गलती हो सकती है।",
                    "Original se check karein. OCR galat ho sakta hai.",
                  )}
                </strong>
              )}
              <p className="preview">{p.preview}</p>
            </article>
          ))}
        </>
      )}
    </>
  );
}
