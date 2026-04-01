"""
Hybrid NLU: spaCy (PhraseMatcher, Matcher, EntityRuler, NER) + regex PIN + dateparser.
Intent priority: ARM → DISARM → ADD → REMOVE → LIST (first matching cue wins).
Works fully offline — no API keys needed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

import dateparser
import spacy
from spacy.matcher import Matcher, PhraseMatcher

from ..config import settings

# Intent priority (lower = higher priority when multiple cues match)
_INTENT_RANK = {
    "ARM_SYSTEM": 0,
    "DISARM_SYSTEM": 1,
    "ADD_USER": 2,
    "REMOVE_USER": 3,
    "LIST_USERS": 4,
}

# Relation phrases used as display labels when no PERSON entity is found
_RELATION_PHRASES = sorted(
    [
        "mother-in-law",
        "father-in-law",
        "brother-in-law",
        "sister-in-law",
        "son-in-law",
        "daughter-in-law",
        "babysitter",
        "cleaning person",
        "house cleaner",
        "housekeeper",
        "dog walker",
        "nanny",
    ],
    key=len,
    reverse=True,  # longest match first
)

_NLP_BUNDLE = None


def _load_nlp():
    nlp = spacy.load("en_core_web_sm")

    # EntityRuler — custom cues BEFORE statistical NER
    ruler = nlp.add_pipe("entity_ruler", before="ner")
    ruler.add_patterns([
        {"label": "DISARM_CUE", "pattern": [{"LOWER": "sesame"}, {"LOWER": "open"}]},
        {"label": "ARM_CUE",    "pattern": [{"LOWER": "sesame"}, {"LOWER": "close"}]},
    ])

    # PhraseMatcher — multi-word intent cues
    phrase_matcher = PhraseMatcher(nlp.vocab, attr="LOWER")

    arm_phrases = [
        "arm the system", "activate the alarm", "lock it down",
        "secure the alarm", "enable the alarm", "set the alarm",
        "arm our system",
    ]
    disarm_phrases = [
        "disarm the system", "deactivate the alarm", "turn off the alarm",
        "disable the alarm", "switch off the alarm", "stand down",
        "turn off alarm",
    ]
    add_phrases = [
        "add user", "add a user", "add person", "add a person",
        "add temporary user", "add a temporary user",
        "coming to stay", "make sure she can", "make sure he can",
        "make sure they can", "want her to", "want him to",
    ]
    remove_phrases = ["remove user", "delete user", "revoke user", "kick out user"]
    list_phrases = [
        "show me all users", "show all users", "list users", "list all users",
        "display users", "who has access", "who have access", "get all users",
        "show users",
    ]

    phrase_matcher.add("ARM_SYSTEM",    [nlp.make_doc(p) for p in arm_phrases])
    phrase_matcher.add("DISARM_SYSTEM", [nlp.make_doc(p) for p in disarm_phrases])
    phrase_matcher.add("ADD_USER",      [nlp.make_doc(p) for p in add_phrases])
    phrase_matcher.add("REMOVE_USER",   [nlp.make_doc(p) for p in remove_phrases])
    phrase_matcher.add("LIST_USERS",    [nlp.make_doc(p) for p in list_phrases])

    # Token-level Matcher — lemma + POS patterns
    matcher = Matcher(nlp.vocab)
    matcher.add("ARM_LEMMA", [[
        {"LEMMA": {"IN": ["arm", "activate", "secure", "lock", "enable"]}},
        {"LOWER": "the"},
        {"LEMMA": "alarm"},
    ]])
    matcher.add("DISARM_LEMMA", [[
        {"LEMMA": {"IN": ["disarm", "deactivate", "disable"]}},
        {"LOWER": "the"},
        {"LEMMA": "alarm"},
    ]])

    return nlp, phrase_matcher, matcher


def _get_nlp_bundle():
    global _NLP_BUNDLE
    if _NLP_BUNDLE is None:
        _NLP_BUNDLE = _load_nlp()
    return _NLP_BUNDLE


# ── Regex patterns ────────────────────────────────────────────────────────────

_PIN_PATTERNS = [
    re.compile(r"\b(pin|passcode|code)\s*[:\s]+\s*(\d{4,8})\b", re.I),
    re.compile(r"\busing\s+(?:passcode|pin|code\s+)?(\d{4,8})\b", re.I),
    re.compile(r"\bpassword\s+(?:is\s+)?(\d{4,8})\b", re.I),
]

_MODE_RE = re.compile(
    r"\b(away|home|stay)\s*mode\b"
    r"|\bto\s+(away|home|stay)\s+mode\b"
    r"|\bat\s+home\b"
    r"|\bstay\s+mode\b",
    re.I,
)

_INTENT_REGEX: list[tuple[str, list[str]]] = [
    ("ARM_SYSTEM", [
        r"\b(arm|activate|lock\s+(it\s+)?down|secure)\b",
        r"\bset\s+(the\s+)?alarm\b",
        r"\benable\s+(the\s+)?alarm\b",
    ]),
    ("DISARM_SYSTEM", [
        r"\b(disarm|deactivate|turn\s+off|disable|switch\s+off)\b",
        r"\bstand\s+down\b",
    ]),
    ("ADD_USER", [
        r"\badd\s+(a\s+)?(user|person|temp(orary)?\s+user)\b",
        r"\bcoming\s+to\s+stay\b",
        r"\bmake\s+sure\s+(she|he|they)\s+can\b",
        r"\bnew\s+user\b",
    ]),
    ("REMOVE_USER", [
        r"\b(remove|delete|revoke|kick\s+out)\s+(user\s+)?\w+\b",
    ]),
    ("LIST_USERS", [
        r"\b(list|show|display|see|get)\s+(all\s+)?(users?|people)\b",
        r"\bwho\s+(has|have)\s+access\b",
        r"\bwho\s+can\b",
    ]),
]


def _extract_pin(text: str) -> str | None:
    for rx in _PIN_PATTERNS:
        m = rx.search(text)
        if m:
            return m.groups()[-1]
    return None


def _extract_mode(text: str) -> str | None:
    m = _MODE_RE.search(text)
    if not m:
        return None
    # "at home" → "home", "stay mode" → "stay"
    low = text.lower()
    if "stay" in low:
        return "stay"
    if "home" in low:
        return "home"
    if "away" in low:
        return "away"
    return None


def _extract_permissions(text: str) -> list[str]:
    low = text.lower()
    out: list[str] = []
    if re.search(r"\barm(?:ing|ed)?\b", low):
        out.append("arm")
    if re.search(r"\bdisarm", low):
        out.append("disarm")
    return list(dict.fromkeys(out)) or ["arm", "disarm"]


def _extract_times(text: str, now: datetime | None = None) -> tuple[datetime | None, datetime | None]:
    now = now or datetime.now(timezone.utc)

    # "for the weekend" → next Fri 00:00 to Sun 23:59:59
    if re.search(r"\bfor\s+the\s+weekend\b|\bthis\s+weekend\b", text, re.I):
        # Positive = upcoming Friday, 0 = today is Friday, negative = already in weekend
        days_to_fri = 4 - now.weekday()
        fri = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=days_to_fri)
        sun = fri + timedelta(days=2)
        return fri, sun.replace(hour=23, minute=59, second=59)

    # "from X to Y" range
    m = re.search(r"\bfrom\s+(.+?)\s+to\s+(.+?)(?:\s*$|,|\band\b)", text, re.I | re.S)
    if m:
        start = dateparser.parse(m.group(1).strip(), settings={"RELATIVE_BASE": now, "PREFER_DATES_FROM": "future"})
        end = dateparser.parse(m.group(2).strip(), settings={"RELATIVE_BASE": now, "PREFER_DATES_FROM": "future"})
        return start, end

    # "until X"
    m = re.search(r"\buntil\s+(.+?)(?:\s*$)", text, re.I)
    if m:
        end = dateparser.parse(m.group(1).strip(), settings={"RELATIVE_BASE": now, "PREFER_DATES_FROM": "future"})
        return None, end

    return None, None


def _extract_user_label(doc, text: str) -> str | None:
    """Return a user name: prefer spaCy PERSON entity, fall back to relation phrase."""
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            return ent.text.strip()

    low = text.lower()
    for rel in _RELATION_PHRASES:
        if rel in low:
            # "mother-in-law" → "Mother-In-Law"
            return rel.replace("-", " ").title().replace(" ", "-") if "-" in rel else rel.title()

    return None


def _intent_from_entity_ruler(doc) -> str | None:
    for ent in doc.ents:
        if ent.label_ == "DISARM_CUE":
            return "DISARM_SYSTEM"
        if ent.label_ == "ARM_CUE":
            return "ARM_SYSTEM"
    return None


def _intent_from_phrase_matcher(doc, phrase_matcher: PhraseMatcher) -> str | None:
    matches = [(doc.vocab.strings[mid], s, e) for mid, s, e in phrase_matcher(doc)]
    if not matches:
        return None
    matches.sort(key=lambda x: (x[1], _INTENT_RANK.get(x[0], 99)))
    return matches[0][0]


def _intent_from_token_matcher(doc, matcher: Matcher) -> str | None:
    matches = []
    for mid, s, e in matcher(doc):
        key = doc.vocab.strings[mid]
        if key == "ARM_LEMMA":
            matches.append(("ARM_SYSTEM", s))
        elif key == "DISARM_LEMMA":
            matches.append(("DISARM_SYSTEM", s))
    if not matches:
        return None
    matches.sort(key=lambda x: (x[1], _INTENT_RANK.get(x[0], 99)))
    return matches[0][0]


def _intent_from_regex(text: str) -> str | None:
    low = text.lower()
    for intent, patterns in _INTENT_REGEX:
        for p in patterns:
            if re.search(p, low):
                return intent
    return None


# ── Public parse result ───────────────────────────────────────────────────────

@dataclass
class ParseResult:
    intent: str
    entities: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


def parse_command(text: str, now: datetime | None = None) -> ParseResult:
    nlp, phrase_matcher, token_matcher = _get_nlp_bundle()
    doc = nlp(text)
    now = now or datetime.now(timezone.utc)

    # Intent detection: 4-layer pipeline
    intent = (
        _intent_from_entity_ruler(doc)
        or _intent_from_phrase_matcher(doc, phrase_matcher)
        or _intent_from_token_matcher(doc, token_matcher)
        or _intent_from_regex(text)
        or "UNKNOWN"
    )

    # Entity extraction
    pin = _extract_pin(text)
    mode = _extract_mode(text) or (
        settings.DEFAULT_ARM_MODE if intent == "ARM_SYSTEM" else None
    )
    perms = _extract_permissions(text) if intent == "ADD_USER" else []
    start_t, end_t = _extract_times(text, now=now)
    name = _extract_user_label(doc, text)

    entities: dict[str, Any] = {
        "name": name,
        "pin": pin,
        "mode": mode,
        "permissions": perms or None,
        "start_time": start_t.isoformat() if start_t else None,
        "end_time": end_t.isoformat() if end_t else None,
    }
    # Remove None entries for cleaner output
    entities = {k: v for k, v in entities.items() if v is not None}

    # Validation errors
    err: str | None = None
    if intent == "ADD_USER":
        missing = []
        if not name:
            missing.append("name")
        if not pin:
            missing.append("pin")
        if missing:
            err = f"Missing required field(s): {', '.join(missing)}"
    if intent == "REMOVE_USER" and not name and not pin:
        err = "Provide name or pin to identify which user to remove"

    return ParseResult(intent=intent, entities=entities, error=err)
