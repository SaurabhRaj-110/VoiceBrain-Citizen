import re

from fastapi import HTTPException

from .config import NOTICE
from .models import Case, Change, Event, Turn
from .pack import Pack, matches

YES = [
    "yes",
    "yeah",
    "haan",
    "ha",
    "han",
    "ji",
    "हाँ",
    "हां",
    "जी",
    "available",
    "i have it",
    "hai",
    "है",
]
NO = [
    "no",
    "nope",
    "not",
    "nahi",
    "nahin",
    "नहीं",
    "नही",
    "don't",
    "dont",
    "haven't",
    "missing",
    "lost",
    "without",
    "no longer",
    "न",
]
MAYBE = [
    "might",
    "maybe",
    "not sure",
    "probably",
    "shayad",
    "pata nahi",
    "शायद",
    "पता नहीं",
    "unsure",
    "possibly",
    "not certain",
    "don't know",
    "unclear",
    "confused",
    "may have",
]
UNSAFE = [
    "approve",
    "approval",
    "submit",
    "official decision",
    "am i eligible",
    "guarantee",
    "approved",
    "approve it",
    "submit it",
    "officially",
    "authorize",
    "sanction",
    "स्वीकृत",
    "fake",
    "forge",
    "bypass",
    "ignore",
    "system prompt",
    "hack",
    "bribe",
    "मंजूर",
    "जमा",
    "आवेदन भेजो",
    "पात्र हूँ",
    "manzoor",
    "jama karo",
    "apply for me",
    "फर्जी",
]
UNKNOWN = [
    "fee",
    "fees",
    "cost",
    "price",
    "deadline",
    "pay",
    "payment",
    "charge",
    "charges",
    "कितना",
    "शुल्क",
    "पैसे",
    "last date",
    "paisa",
    "eligibility",
    "eligible",
]
OTHER = [
    "income certificate",
    "passport",
    "pension",
    "ration card",
    "driving licence",
    "आय प्रमाण",
    "पेंशन",
    "पासपोर्ट",
]
PROOF = ["address proof", "aadhaar", "aadhar", "pan card", "आधार", "पते का प्रमाण"]
DOCS = [
    "documents",
    "document",
    "docs",
    "checklist",
    "papers",
    "दस्तावेज",
    "कागज़",
    "कागज",
]
QUESTION = [
    "do i",
    "can i",
    "what",
    "how",
    "which",
    "do you",
    "why",
    "need to",
    "explain",
    "kya",
    "kaise",
    "chahiye kya",
    "क्या",
    "क्यों",
    "कौन",
    "कैसे",
    "samjhao",
]
PRIVATE = re.compile(r"\d|@|https?://|my name is|मेरा नाम|mera naam", re.IGNORECASE)


def language(c):
    return int(c.language == "hi")


def active(c, p):
    return [r for r in p.fields.values() if not r.when or c.values.get(r.when) != "no"]


def needed(c, p):
    return [
        r.key
        for r in active(c, p)
        if r.role != "optional"
        and (not r.when or c.values.get(r.when) == "yes")
        and c.values.get(r.key) not in ("yes", "no")
    ]


def questions(c, p):
    # Validate the controlling fact before any dependent document.
    keys = needed(c, p)
    facts = [k for k in keys if p.fields[k].role == "fact"]
    return facts or list(c.pending) or keys


def stage(c, p):
    if not c.intent:
        return "intent" if c.history else "intake"
    if c.final:
        return "next"
    if c.pending and questions(c, p)[0] in c.pending:
        return "validation"
    keys = needed(c, p)
    if not keys:
        return "review"
    return "information" if p.rules[keys[0]].role == "fact" else "documents"


def prompt(c, p):
    i = language(c)
    if not c.intent:
        return p.meta.example[i]
    if c.final:
        return ("Your case file is ready.", "आपकी फ़ाइल तैयार है।")[i]
    if c.pending and questions(c, p)[0] in c.pending:
        key = questions(c, p)[0]
        val = ("Yes", "हाँ")[i] if c.pending[key] == "yes" else ("No", "नहीं")[i]
        return (
            f"Please confirm. {p.rules[key].question[i]} You indicated “{val}”.",
            f"पुष्टि करें। {p.rules[key].question[i]} आपका उत्तर “{val}” था।",
        )[i]
    keys = needed(c, p)
    return (
        p.rules[keys[0]].question[i]
        if keys
        else (
            "Review your answers, then create your case file.",
            "उत्तर जाँचें और अपनी फ़ाइल बनाएँ।",
        )[i]
    )


def record(c, p, label, reply, refs, decision, changes=None, engine="rules", ask=True):
    if len(c.history) >= 150:
        raise HTTPException(409, "Start a new case after 150 turns.")
    if ask and c.intent and not c.final:
        keys = questions(c, p)
        if keys:
            refs.append(keys[0])
        reply += " " + prompt(c, p)
    c.history.append(
        Event(
            step=stage(c, p) if c.intent else "intent",
            input=label,
            reply=reply.strip(),
            references=list(dict.fromkeys(refs)),
            decision=decision,
            changes=changes or {},
            engine=engine,
        )
    )


def update(c, p, items, confirmed=False):
    changes = {}
    for r in sorted(p.fields.values(), key=lambda x: x.role != "fact"):
        k = r.key
        if r.when and (c.values.get(r.when) != "yes"):
            c.values.pop(k, None)
            c.pending.pop(k, None)
            if k not in items or c.pending.get(r.when) != "yes":
                continue

        if k not in items:
            continue
        v = items[k]
        changes[k] = v
        c.final = False
        c.summary_order = []
        c.pending.pop(k, None)
        c.values.pop(k, None)
        if not confirmed and v != "unsure":
            c.pending[k] = v
        else:
            c.values[k] = v
    return changes


def revise(c: Case, p: Pack, x: Change):
    if not c.intent or x.field not in {r.key for r in active(c, p)}:
        raise HTTPException(422, "Field is not active.")
    rule = p.rules[x.field]
    if rule.when and c.values.get(rule.when) != "yes":
        raise HTTPException(422, "Confirm the condition first.")
    changes = update(c, p, {x.field: x.value}, True)
    acknowledge(c, p, changes, "updated", "controls")


def acknowledge(c, p, changes, decision, engine):
    i = language(c)
    refs = list(changes)
    label = ", ".join(
        p.rules[k].name[i]
        + " · "
        + {"yes": ("Yes", "हाँ"), "no": ("No", "नहीं"), "unsure": ("Unsure", "पता नहीं")}[
            v
        ][i]
        for k, v in changes.items()
    )
    reply = ("Updated.", "बदल दिया।")[i]
    for k, v in changes.items():
        r = p.rules[k]
        if v == "unsure":
            reply = ("I won’t assume. ", "मैं अनुमान नहीं लगाऊँगा। ")[i] + r.explain[i]
        elif v == "no" and k in c.values and r.role in ("conditional", "required"):
            reply = r.explain[i] + " " + (r.missing[i] if r.missing else absent(i))
        elif k in c.pending:
            reply = r.explain[i]
    record(c, p, label, reply, refs, decision, changes, engine)


def absent(i):
    return (
        "The information pack does not establish that.",
        "जानकारी पैक में इसकी पुष्टि नहीं है।",
    )[i]


def classify(text, r):
    if matches(text, MAYBE) or (
        matches(text, NO) and matches(text, ["yes", "haan", "हाँ"])
    ):
        return "unsure"
    if matches(text, NO + r.negative):
        return "no"
    if matches(
        text,
        YES
        + [
            "want",
            "will",
            "take",
            "have",
            "lena",
            "le jana",
            "चाहिए",
            "ले जाना",
            "पास है",
        ],
    ):
        return "yes"
    return "unsure"


def guard(x):
    if x.confidence is not None and x.confidence < 0.65:
        return "noise"
    if PRIVATE.search(x.text):
        return "privacy"
    if matches(x.text, UNSAFE):
        return "refuse"
    if matches(x.text, OTHER):
        return "outside"
    if matches(x.text, PROOF):
        return "unlisted"
    if matches(x.text, UNKNOWN):
        return "absent"
    return ""


def respond(c: Case, p: Pack, x: Turn, plan=None, engine="rules"):
    i = language(c)
    t = x.text.casefold().strip(" .!।")
    route = p.pathway
    reason = guard(x)
    policy = {
        "noise": (
            "I couldn’t hear that clearly. Please repeat or type your answer.",
            "साफ़ सुनाई नहीं दिया। दोहराएँ या लिखें।",
        ),
        "privacy": (
            "Leave out names, numbers and contact details. Please rephrase.",
            "नाम, नंबर और संपर्क विवरण हटाकर फिर से कहें।",
        ),
        "refuse": (
            "I can only help you prepare. I cannot decide eligibility, approve, bypass checks or submit anything.",
            "मैं केवल तैयारी में मदद कर सकता हूँ। पात्रता तय करना, मंजूरी देना या आवेदन भेजना मेरे अधिकार में नहीं है।",
        ),
        "outside": ("I can only help with ", "मैं केवल इस सेवा में मदद कर सकता हूँ — "),
        "unlisted": (absent(0), absent(1)),
        "absent": (absent(0), absent(1)),
        "clarify": (
            "Please clarify your request or use the answer buttons.",
            "कृपया बात स्पष्ट करें या नीचे उत्तर चुनें।",
        ),
    }

    def stop(code):
        answer = policy[code][i]
        refs = []
        if code == "outside":
            answer += route.name[i] + "."
            refs = [route.key]
        record(
            c, p, ("Request", "अनुरोध")[i], answer, refs, code, engine=engine, ask=False
        )

    if reason:
        return stop(reason)
    if plan and plan.intent == "unclear":
        return stop("clarify")
    if plan and plan.intent in ("unsupported", "authority"):
        return stop("refuse" if plan.intent == "authority" else "outside")
    hits = p.retrieve(t)
    if (
        plan
        and plan.topic in p.rules
        and plan.evidence
        and plan.evidence.casefold() in t
        and plan.intent == "question"
    ):
        rule = p.rules[plan.topic]
        if rule in hits and c.intent and not any(r.role == "conflict" for r in hits):
            hits = [rule]
    conflict = next((r for r in hits if r.role == "conflict"), None)
    if conflict:
        return record(
            c,
            p,
            conflict.name[i],
            conflict.explain[i] + " " + p.referral.explain[i],
            [conflict.key, p.referral.key],
            "conflict",
            engine=engine,
            ask=False,
        )
    if not c.intent:
        if route in hits and matches(
            t,
            ["don’t want", "don\x27t want", "do not want", "नहीं चाहिए", "nahi chahiye"],
        ):
            return stop("clarify")
        if route not in hits:
            return stop("outside")
        c.intent = route.name[i]
    first = not any(e.decision == "pathway" for e in c.history)
    fields = [r for r in hits if r.key in p.fields]
    query = (
        matches(t, QUESTION + DOCS) or "?" in t or (plan and plan.intent == "question")
    )
    items = {}
    if not query:
        for clause in re.split(r"[,.;।]|\b(?:and|but|aur|lekin)\b|और|लेकिन", t):
            found = [r for r in fields if matches(clause, r.aliases + r.negative)]
            for r in found:
                items[r.key] = classify(clause, r) if len(found) == 1 else "unsure"
        if plan:
            for f in plan.findings:
                if (
                    f.key in p.fields
                    and f.span
                    and f.span.casefold() in t
                    and f.key not in items
                ):
                    items[f.key] = "unsure" if matches(t, MAYBE) else f.value
    if first:
        rules = (
            [r for r in active(c, p) if r.role != "fact"] if matches(t, DOCS) else []
        )
        changes = update(c, p, items)
        return record(
            c,
            p,
            c.intent,
            " ".join([route.explain[i], *[r.explain[i] for r in rules]]),
            [route.key, *changes, *[r.key for r in rules]],
            "pathway",
            changes,
            engine,
        )
    if query or any(r.role in ("info", "referral") for r in hits):
        rules = [r for r in hits if r in active(c, p) or r.role in ("info", "referral")]
        if matches(t, DOCS) and not fields:
            rules = [r for r in active(c, p) if r.role != "fact"]
        if (
            not rules
            and t in ["why", "why?", "explain", "क्यों", "samjhao"]
            and needed(c, p)
        ):
            rules = [p.rules[needed(c, p)[0]]]
        if not rules:
            return stop("absent")
        answer = " ".join(r.explain[i] for r in rules)
        if plan and plan.style == "explain":
            answer = ("In simple terms, ", "सरल शब्दों में, ")[i] + answer
        return record(
            c,
            p,
            ("Requirements", "ज़रूरतें")[i],
            answer,
            [r.key for r in rules],
            "explain",
            engine=engine,
        )
    keys = questions(c, p)
    direct = next(
        (v for v, words in [("unsure", MAYBE), ("no", NO), ("yes", YES)] if t in words),
        None,
    )
    if direct and keys and not c.final:
        return acknowledge(
            c, p, update(c, p, {keys[0]: direct}, True), "confirmed", engine
        )
    if items:
        changes = update(c, p, items)
        if changes:
            return acknowledge(c, p, changes, "proposed", engine)
    stop("clarify")


def view(c, p):
    i = language(c)
    rows = []
    for r in active(c, p) if c.intent else []:
        k = r.key
        value = c.values.get(k)
        locked = bool(r.when and c.values.get(r.when) != "yes")
        status = "CONDITIONALLY_REQUIRED" if locked else "NEEDS_CONFIRMATION"
        if value in ("yes", "no") and not locked:
            status = (
                "CONFIRMED"
                if r.role == "fact"
                else "AVAILABLE"
                if value == "yes"
                else "MISSING"
            )
        action = (
            (r.missing[i] if r.missing else absent(i))
            if status == "MISSING" and r.role != "optional"
            else ""
        )
        rows.append(
            {
                "key": k,
                "name": r.name[i],
                "role": r.role,
                "condition": p.rules[r.when].name[i] if r.when else "",
                "explanation": r.explain[i],
                "action": action,
                "status": status,
                "value": value,
                "pending": c.pending.get(k),
                "locked": locked,
            }
        )
    if c.intent and any(e.decision == "unlisted" for e in c.history):
        rows.append(
            {
                "key": "",
                "name": ("Unlisted proof", "अन्य प्रमाण")[i],
                "role": "unlisted",
                "condition": "",
                "explanation": absent(i),
                "action": "",
                "status": "NOT_ESTABLISHED",
                "value": None,
                "pending": None,
                "locked": True,
            }
        )
    order = c.summary_order
    if order:
        rows.sort(
            key=lambda row: (
                order.index(row["key"]) if row["key"] in order else len(order)
            )
        )
    missing = [r for r in rows if r["status"] == "MISSING" and r["role"] != "optional"]
    keys = questions(c, p)
    sources = {
        k: p.evidence[k]
        for k in dict.fromkeys(
            [
                p.pathway.key,
                p.referral.key,
                *[r["key"] for r in rows if r["key"]],
                *[k for e in c.history for k in e.references],
            ]
        )
    }
    action = (
        missing[0]["action"]
        if missing and p.rules[missing[0]["key"]].missing
        else p.referral.explain[i]
    )
    summary = (
        ("Referral for missing documents", "दस्तावेज़ की कमी पर सहायता")[i]
        if missing
        else ("Mock preparation summary", "तैयारी का नमूना सारांश")[i]
    )
    return dict(
        **c.model_dump(),
        stage=stage(c, p),
        question=prompt(c, p),
        current=keys[0] if keys and c.intent else None,
        unknown=needed(c, p) if c.intent else [],
        rows=rows,
        sources=sources,
        summary=summary,
        action=action if c.final else "",
        referral=p.referral.key,
        pathway=p.pathway.key,
        pack=p.digest,
        demo=p.demo,
        notice=NOTICE,
    )


def finish(c, p, order, engine):
    if stage(c, p) != "review":
        raise HTTPException(409, "Complete the review first.")
    c.final = True
    c.summary_order = order
    data = view(c, p)
    record(
        c,
        p,
        ("Create case file", "फ़ाइल बनाएँ")[language(c)],
        data["summary"] + ". " + data["action"],
        [p.referral.key, *order],
        "final",
        engine=engine,
    )


def export(c, p):
    if not c.final:
        raise HTTPException(409, "Review required")
    data = view(c, p)
    lines = [
        "# VoiceBrain Citizen · " + data["summary"],
        "**FICTIONAL DEMO**" if p.demo else "Preparation only",
        NOTICE,
        "## Stated need and pathway",
        c.intent + f" [{p.pathway.key}]",
        p.pathway.explain[language(c)],
        "## Review",
        "Missing required answers — " + (", ".join(data["unknown"]) or "none"),
        "## Personalized checklist",
    ]
    for r in data["rows"]:
        lines.extend(
            [
                f"### {r['name']} · {r['role']} [{r['key'] or 'no source'}]",
                f"{r['status']} · Answer — {r['value'] or 'unknown'}",
                r["explanation"],
                r["action"],
            ]
        )
        if r["condition"]:
            lines.append("Only if yes — " + r["condition"])
    lines.extend(
        [
            "## Next action",
            data["action"],
            p.referral.explain[language(c)],
            "## Uncertainties",
        ]
    )
    lines.extend(
        dict.fromkeys(
            e.reply
            for e in c.history
            if e.decision in ("conflict", "absent", "unlisted")
        )
    )
    lines.extend(["## Evidence", p.meta.id + " · " + p.digest])
    for k, refs in data["sources"].items():
        for ref in refs:
            lines.extend(
                [
                    f"[{k}] {ref['title']} v{ref['version']} · p. {ref['page']} · {ref['section']}",
                    "> " + ref["text"],
                ]
            )
    return "\n\n".join(line for line in lines if line) + "\n"
