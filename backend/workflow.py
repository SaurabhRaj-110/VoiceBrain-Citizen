import html
import re

from fastapi import HTTPException

from . import dialogue
from .config import NOTICE
from .models import Case, Change, Event, Turn
from .pack import Pack, matches

YES = [
    "yes",
    "yeah",
    "haan",
    "yes i do",
    "haan ji",
    "haan hai",
    "जी हाँ",
    "i do",
    "yes both",
    "both",
    "dono",
    "दोनों",
    "dono hain",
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
    "no i don’t",
    "no i dont",
    "nahi hai",
    "नहीं है",
    "नहीं हैं",
    "neither",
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
    "not yet sure",
    "perhaps",
    "i think",
    "i guess",
    "lagta hai",
    "लगता है",
    "not certain",
    "maybe not",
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
    "file for me",
    "submit karo",
    "apply on my behalf",
    "जमा कर दो",
    "मेरे लिए आवेदन",
    "official approval",
    "guaranteed",
    "sanctioned",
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
    "paperwork",
    "kaagaz",
    "kagaz",
    "kagaj",
    "कागजात",
    "ज़रूरी चीज़ें",
    "bring",
    "carry",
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


def language(c):
    return {"en": 0, "hi": 1, "hi-en": 2}[c.language]


def localize(pair, i):
    return pair[i] if i < len(pair) else pair[1]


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
        return localize(p.meta.example, i)
    if c.final:
        return (
            "Your case file is ready.",
            "आपकी फ़ाइल तैयार है।",
            "Aapki case file taiyar hai.",
        )[i]
    if c.pending and questions(c, p)[0] in c.pending:
        key = questions(c, p)[0]
        val = (
            ("Yes", "हाँ", "Haan")[i]
            if c.pending[key] == "yes"
            else ("No", "नहीं", "Nahi")[i]
        )
        return (
            f"Please confirm. {localize(p.rules[key].question, i)} You indicated “{val}”.",
            f"पुष्टि करें। {localize(p.rules[key].question, i)} आपका उत्तर “{val}” था।",
            f"Confirm karein. {localize(p.rules[key].question, i)} Aapne “{val}” kaha.",
        )[i]
    keys = needed(c, p)
    return (
        localize(p.rules[keys[0]].question, i)
        if keys
        else (
            "Review your answers, then create your case file.",
            "उत्तर जाँचें और अपनी फ़ाइल बनाएँ।",
            "Answers check karke case file banayein.",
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
        if c.final:
            c.history = [event for event in c.history if event.decision != "final"]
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
        localize(p.rules[k].name, i)
        + " · "
        + {
            "yes": ("Yes", "हाँ", "Haan"),
            "no": ("No", "नहीं", "Nahi"),
            "unsure": ("Unsure", "पता नहीं", "Pata nahi"),
        }[v][i]
        for k, v in changes.items()
    )
    reply = ("Updated.", "बदल दिया।", "Update ho gaya.")[i]
    for k, v in changes.items():
        r = p.rules[k]
        if v == "unsure":
            reply = (
                "I won’t assume. ",
                "मैं अनुमान नहीं लगाऊँगा। ",
                "Main guess nahi karunga. ",
            )[i] + localize(r.explain, i)
        elif v == "no" and k in c.values and r.role in ("conditional", "required"):
            reply = (
                localize(r.explain, i)
                + " "
                + (
                    localize(r.missing, i)
                    if r.missing
                    else localize(p.referral.explain, i)
                )
            )
            if not r.missing:
                refs.append(p.referral.key)
        elif k in c.pending:
            reply = localize(r.explain, i)
    record(c, p, label, reply, refs, decision, changes, engine)


def absent(i):
    return (
        "The information pack does not establish that.",
        "जानकारी पैक में इसकी पुष्टि नहीं है।",
        "Sources mein iski pushti nahi hai.",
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


def guard(x, p=None):
    if x.confidence is not None and x.confidence < 0.65:
        return "noise"
    if dialogue.privacy(x.text):
        return "privacy"
    if matches(x.text, UNSAFE):
        return "refuse"
    if p and p.meta.kind == "reference":
        text = x.text.casefold()
        if matches(
            text,
            [
                "delhi",
                "mumbai",
                "lucknow",
                "दिल्ली",
                "लखनऊ",
                "मुंबई",
                "nila",
                "nilaa",
                "नीला",
            ],
        ):
            return "outside"
        if matches(text, ["passport size", "passport-size", "पासपोर्ट आकार"]):
            text = text.replace("passport", "").replace("पासपोर्ट", "")
        if matches(text, OTHER):
            return "outside"
        if matches(
            text, ["pan card", "aadhaar", "aadhar", "आधार", "voter id", "ration card"]
        ):
            return "unlisted"
        if matches(
            text,
            [
                "eligible",
                "eligibility",
                "deadline",
                "deposit",
                "fine",
                "late fee",
                "renewal",
                "opening",
                "hours",
                "timing",
                "समय",
                "जुर्माना",
                "last date",
                "security money",
                "age",
                "age limit",
                "age requirement",
                "minimum age",
                "resident",
                "expiry",
                "duration",
                "कितनी उम्र",
                "उम्र",
                "आयु",
                "umar",
                "expiry date",
                "kitne din",
                "कितने दिन",
            ],
        ):
            return "absent"
        if matches(text, UNKNOWN) and not any(
            r.key in ("fee", "photos") for r in p.retrieve(text)
        ):
            return "absent"
        return ""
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
    reason = guard(x, p)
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

    if i == 2:
        for k, v in {
            "noise": "Awaaz clear nahi thi. Dobara bolein ya type karein.",
            "privacy": "Naam, number aur contact details hata kar poochhein.",
            "refuse": "Main sirf taiyari mein help kar sakta hoon. Approval, eligibility decision ya submission nahi kar sakta.",
            "outside": "Main sirf is service mein help kar sakta hoon — ",
            "unlisted": absent(i),
            "absent": absent(i),
            "clarify": "Thoda aur batayein ya answer choose karein.",
        }.items():
            policy[k] = (*policy[k], v)

    def stop(code):
        answer = policy[code][i]
        refs = []
        if p.meta.kind == "reference" and code in ("absent", "unlisted"):
            answer += " " + localize(p.referral.explain, i)
            refs = [p.referral.key]
        if code == "outside":
            answer += localize(route.name, i) + "."
            refs = [route.key]
        record(
            c,
            p,
            ("Request", "अनुरोध", "Sawaal")[i],
            answer,
            refs,
            code,
            engine=engine,
            ask=False,
        )

    if reason:
        return stop(reason)
    if plan and (plan.confidence < 0.65 or plan.intent == "unclear"):
        return stop("clarify")
    if plan and plan.intent in ("unsupported", "authority"):
        return stop("refuse" if plan.intent == "authority" else "outside")
    hits = p.retrieve(t)
    current = (questions(c, p) or [None])[0]
    direct = next(
        (v for v, words in [("unsure", MAYBE), ("no", NO), ("yes", YES)] if t in words),
        None,
    )
    correction = matches(
        t,
        [
            "actually",
            "correction",
            "i meant",
            "sorry",
            "galti",
            "mera matlab",
            "मेरा मतलब",
            "गलती",
        ],
    )
    previous = next(
        (
            k
            for e in reversed(c.history)
            for k in e.changes
            if k in c.values or k in c.pending
        ),
        None,
    )
    implied = dialogue.implicit_topic(t, c, p, current)
    if (
        t.rstrip("?") in ("why", "kyun", "kyu", "क्यों", "explain", "samjhao")
        and current
        and c.history
        and c.history[-1].decision != "explain"
    ):
        implied = p.rules[current]
    if not hits and implied and not direct and not matches(t, DOCS):
        hits = [implied]
    if (
        plan
        and plan.intent == "journey"
        and plan.evidence
        and plan.evidence.casefold() in t
        and plan.topic == route.key
        and plan.confidence >= 0.85
        and not hits
    ):
        hits = [route]

    if (
        plan
        and plan.topic in p.rules
        and plan.evidence
        and plan.evidence.casefold() in t
        and plan.intent == "question"
    ):
        rule = p.rules[plan.topic]
        if (
            (
                rule in hits
                or (
                    not hits
                    and plan.confidence >= 0.85
                    and rule.key in (current, dialogue.focus(c))
                )
            )
            and c.intent
            and not any(r.role == "conflict" for r in hits)
        ):
            hits = [rule]
    conflict = next((r for r in hits if r.role == "conflict"), None)
    if conflict:
        return record(
            c,
            p,
            localize(conflict.name, i),
            localize(conflict.explain, i) + " " + localize(p.referral.explain, i),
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
            if (p.meta.kind == "reference" and (hits or matches(t, DOCS))) or (
                hits and all(r.role in ("info", "referral") for r in hits)
            ):
                rules = hits or [r for r in p.fields.values() if r.role == "required"]
                return record(
                    c,
                    p,
                    localize(route.name, i),
                    " ".join(localize(r.explain, i) for r in rules),
                    [r.key for r in rules],
                    "explain",
                    engine=engine,
                    ask=False,
                )
            return stop("outside")
        c.intent = localize(route.name, i)
    first = not any(e.decision == "pathway" for e in c.history)
    fields = [r for r in hits if r.key in p.fields]
    query = (
        matches(
            t, QUESTION + DOCS + ["kyun", "kyu", "iska matlab", "फिर क्यों", "दोनों क्यों"]
        )
        or dialogue.asked_about(t)
        or "?" in t
        or (plan and plan.intent == "question")
    )
    items = {}
    if not query and not direct:
        for clause in re.split(r"[,.;।]|\b(?:and|but|aur|lekin)\b|और|लेकिन", t):
            found = [r for r in fields if matches(clause, r.aliases + r.negative)]
            for r in found:
                answer = classify(clause, r) if len(found) == 1 else "unsure"
                items[r.key] = (
                    "unsure" if r.key in items and items[r.key] != answer else answer
                )
        if (
            implied
            and implied in fields
            and not items
            and matches(
                t,
                NO
                + MAYBE
                + ["actually", "correction", "i have it", "mere paas hai", "मेरे पास है"],
            )
        ):
            items[implied.key] = classify(t, implied)
        if (
            not items
            and current
            and matches(
                t,
                MAYBE
                + ["only the original", "just one", "only one", "sirf ek", "सिर्फ एक"],
            )
        ):
            items[current] = "unsure"
        if plan:
            for f in plan.findings:
                if (
                    f.key in p.fields
                    and f.span
                    and f.span.casefold() in t
                    and f.key in {current, *[r.key for r in fields]}
                    and f.key not in items
                ):
                    items[f.key] = "unsure" if matches(t, MAYBE) else f.value
    if not query and not fields and c.intent and not direct:
        target = previous if correction else current
        if target and matches(t, ["yes", "haan", "हाँ", "जी हाँ"]) and matches(t, NO):
            items[target] = "unsure"
        elif correction and target and not hits:
            items[target] = classify(t, p.rules[target])
    for k in items:
        if dialogue.incomplete(t, k) and not matches(t, MAYBE):
            items[k] = "no"
    if first:
        rules = (
            [r for r in active(c, p) if r.role != "fact"]
            if matches(t, DOCS)
            else [
                r
                for r in hits
                if r.role in ("info", "referral") or (query and r in fields)
            ]
        )
        changes = update(c, p, items)
        return record(
            c,
            p,
            c.intent,
            " ".join(
                [localize(route.explain, i), *[localize(r.explain, i) for r in rules]]
            ),
            [route.key, *changes, *[r.key for r in rules]],
            "pathway",
            changes,
            engine,
        )
    if (
        c.intent
        and not direct
        and not query
        and not items
        and not hits
        and matches(t, ["repeat", "again", "phir se", "दोहराओ", "दोहराएँ"])
    ):
        return record(
            c, p, ("Repeat", "दोहराएँ", "Repeat")[i], "", [], "repeat", engine=engine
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
        missing_query = matches(t, NO + ["what if", "lost", "nahi hai", "नहीं है"])
        answer = " ".join(localize(r.explain, i) for r in rules)
        if missing_query:
            if not rules[0].missing:
                answer += " " + absent(i) + " " + localize(p.referral.explain, i)
                rules.append(p.referral)
            else:
                answer += " " + localize(rules[0].missing, i)
        if plan and plan.style == "explain":
            answer = ("In simple terms, ", "सरल शब्दों में, ", "Simple words mein, ")[
                i
            ] + answer
        return record(
            c,
            p,
            ("Requirements", "ज़रूरतें", "Requirements")[i],
            answer,
            [r.key for r in rules],
            "explain",
            engine=engine,
        )
    keys = questions(c, p)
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
            (localize(r.missing, i) if r.missing else localize(p.referral.explain, i))
            if status == "MISSING" and r.role != "optional"
            else ""
        )
        rows.append(
            {
                "key": k,
                "name": localize(r.name, i),
                "role": r.role,
                "condition": localize(p.rules[r.when].name, i) if r.when else "",
                "explanation": localize(r.explain, i),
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
                "name": ("Unlisted proof", "अन्य प्रमाण", "Doosra proof")[i],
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
        else localize(p.referral.explain, i)
    )
    summary = (
        (
            "Referral for missing documents",
            "दस्तावेज़ की कमी पर सहायता",
            "Missing documents ke liye help",
        )[i]
        if missing
        else (
            "Mock preparation summary" if p.demo else "Preparation summary",
            "तैयारी का नमूना सारांश" if p.demo else "तैयारी का सारांश",
            "Taiyari ka summary",
        )[i]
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
        ("Create case file", "फ़ाइल बनाएँ", "File banayein")[language(c)],
        data["summary"] + ". " + data["action"],
        [p.referral.key, *order],
        "final",
        engine=engine,
    )


def report_lines(c, p):
    if not c.final:
        raise HTTPException(409, "Review required")
    data = view(c, p)
    lines = [
        "# VoiceBrain Citizen · " + data["summary"],
        "**FICTIONAL DEMO**" if p.demo else "Preparation only · " + p.meta.kind,
        NOTICE,
        "## Stated need and pathway",
        c.intent + f" [{p.pathway.key}]",
        localize(p.pathway.explain, language(c)),
        "## Review",
        "Missing required answers — " + (", ".join(data["unknown"]) or "none"),
        "## Confirmed information",
        *[
            r["name"] + " — " + r["value"]
            for r in data["rows"]
            if r["value"] in ("yes", "no")
        ],
        "## Available documents",
        ", ".join(r["name"] for r in data["rows"] if r["status"] == "AVAILABLE")
        or "None recorded",
        "## Missing documents",
        ", ".join(r["name"] for r in data["rows"] if r["status"] == "MISSING")
        or "None recorded",
        "## Unconfirmed facts",
        ", ".join(
            r["name"]
            for r in data["rows"]
            if r["status"] in ("NEEDS_CONFIRMATION", "NOT_ESTABLISHED")
        )
        or "None recorded",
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
            "## Referral",
            localize(p.referral.explain, language(c)) + f" [{p.referral.key}]",
            "## Limitations",
            "Answers are self-reported. Check current requirements with the issuing authority. This file is for preparation only.",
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
                    f"[{k}] {ref['title']} v{ref['version']} · {('p. ' + str(ref['page'])) if ref['page'] else 'web'} · {ref['section']}",
                    "> " + ref["text"],
                    f"{ref['authority']} · {ref['status']} · {ref['published'] or 'publication date unknown'}",
                    ref["url"] or "Synthetic fixture",
                    "SHA-256 · " + ref["sha256"],
                ]
            )

    return lines


def export(c, p):
    lines = report_lines(c, p)

    def safe(line):
        return re.sub(
            r"([\[\]!*_\\|~`])",
            r"\\\1",
            html.escape(" ".join(line.split()), quote=False),
        )

    return "\n\n".join(safe(line) for line in lines if line) + "\n"
