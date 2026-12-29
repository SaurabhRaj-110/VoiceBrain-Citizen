"""Context resolution is independent of extraction and cannot mark a document verified."""

import re
from .pack import matches
from .models import Case


def focus(case: Case):
    for event in reversed(case.history):
        if (
            event.decision
            in ("explain", "conflict", "proposed", "updated", "confirmed", "followup")
            and event.references
        ):
            return event.references[0]
    return None


def asked_about(text):
    return matches(
        text,
        [
            "what about",
            "tell me",
            "need both",
            "explain that",
            "why is that",
            "is that",
            "what if",
            "uska",
            "उसका",
            "उसके",
            "बताओ",
            "batao",
            "kitni",
            "kitne",
            "कितनी",
            "कितने",
            "कितना",
            "kaun se",
            "konsi",
            "what's",
            "can you",
            "kab",
            "कब",
            "where",
            "where's",
            "कहां",
            "बताइए",
        ],
    )


def implicit_topic(text, c, pack, current):
    if not c.intent:
        return None
    if matches(
        text,
        [
            "next",
            "next step",
            "contact",
            "aage kya",
            "आगे क्या",
            "who can help",
            "insaan",
            "किससे",
        ],
    ):
        return pack.referral
    if matches(
        text,
        [
            "this",
            "that",
            "that one",
            "it",
            "why",
            "dono",
            "both",
            "क्यों",
            "इसका",
            "वो",
            "यह",
            "उसे",
            "yeh",
            "uska",
            "woh",
            "iske",
            "iska",
            "kyun",
            "kyu",
            "उसके",
            "इसे",
            "what if",
            "lost mine",
            "don’t have",
            "कैसे",
        ],
    ):
        return pack.rules.get(focus(c) or current)
    return None


def privacy(text):
    return re.search(
        r"@|https?://|my name is|मेरा नाम|mera naam|my address is|मेरा पता|mera address|my phone|date of birth|मेरा नंबर|password|otp\b|(?<!\w)\d(?:[\s.-]*\d){2,}",
        text,
        re.I,
    ) or any(n not in {"1", "2", "१", "२"} for n in re.findall(r"\d+", text))


def incomplete(text, key):
    if key == "photos" and matches(
        text, ["one", "1", "१", "एक", "ek", "single", "only one"]
    ):
        return True
    if (
        key in ("address", "identity")
        and matches(text, ["only", "sirf", "सिर्फ", "केवल", "just"])
        and matches(text, ["original", "copy", "photocopy", "कॉपी", "मूल", "फोटोकॉपी"])
    ):
        return True
    return False
