"""Custom promptfoo assertions for Hindi/Hinglish voice-agent transcripts.

Each public check has the signature promptfoo expects for Python assertions:
    check_xxx(output: str, context: dict) -> dict(pass, score, reason)

`output` is the transcript text, one turn per line:
    AGENT: Namaste, main Riya bol rahi hoon [INTERRUPTED]
    USER: Haan boliye
Turns cut off by the caller carry the marker [INTERRUPTED] (the labeling app
writes it automatically from the `interrupted` flag).

Optional per-test vars (context["vars"]):
    expected_amounts      list or "200000,500000": true rupee amounts for the call
    agent_language_policy "english_ok" disables the language-mirroring check
    restart_threshold     similarity (0-1) for a restart after interruption, default 0.7

These are heuristics. Calibrate them against your human labels with
score_vs_labels.py before you show any score to a client.
"""
from __future__ import annotations

import difflib
import re
from typing import Any

# --------------------------------------------------------------------------
# Transcript parsing
# --------------------------------------------------------------------------
LINE_RE = re.compile(r"^\s*(agent|assistant|bot|user|customer|caller)\s*[:：]\s*(.*)$", re.I)
AGENT_ROLES = {"agent", "assistant", "bot"}
INTERRUPT_RE = re.compile(r"\[(?:INTERRUPTED|BARGE-?IN)\]", re.I)


def parse_transcript(text: str) -> list[dict]:
    turns: list[dict] = []
    for line in (text or "").splitlines():
        m = LINE_RE.match(line)
        if m:
            role = "agent" if m.group(1).lower() in AGENT_ROLES else "user"
            body = m.group(2).strip()
            interrupted = bool(INTERRUPT_RE.search(body))
            body = INTERRUPT_RE.sub(" ", body).strip()
            turns.append({"role": role, "text": body, "interrupted": interrupted})
        elif turns and line.strip():
            turns[-1]["text"] += " " + line.strip()
    return turns


def _vars(context: Any) -> dict:
    if isinstance(context, dict):
        return context.get("vars") or {}
    return {}


def _result(problems: list[str], ok_reason: str, per_problem: float = 0.34) -> dict:
    if problems:
        return {
            "pass": False,
            "score": max(0.0, round(1 - per_problem * len(problems), 2)),
            "reason": " | ".join(problems[:6]),
        }
    return {"pass": True, "score": 1.0, "reason": ok_reason}


# --------------------------------------------------------------------------
# Language identification (cheap, rule based)
# --------------------------------------------------------------------------
DEV = re.compile(r"[ऀ-ॿ]")
LAT = re.compile(r"[A-Za-z]")
TOKEN_RE = re.compile(r"[ऀ-ॿ]+|[A-Za-z]+|\d[\d,]*(?:\.\d+)?")

# Romanised Hindi function words that are not also common English words.
HINGLISH_MARKERS = {
    "hai", "hain", "hoon", "tha", "thi", "nahi", "nahin", "nhi", "kya", "kyun",
    "kyu", "aap", "aapka", "aapki", "aapko", "mera", "meri", "mujhe", "humein",
    "ji", "haan", "theek", "thik", "accha", "achha", "bilkul", "karna", "karo",
    "kijiye", "kar", "bataiye", "batao", "boliye", "abhi", "kal", "aaj", "paisa",
    "rupaye", "rupay", "lakh", "crore", "hazaar", "mein", "bhi", "lekin", "aur",
    "phir", "samajh", "sahi", "dena", "dijiye", "liya", "diya", "hua", "raha",
    "rahi", "rahe", "ke", "ki", "ka", "ko", "wala", "wali", "baat", "bolo",
}
FOREIGN_SCRIPTS = {
    "Bengali": re.compile(r"[ঀ-৿]"),
    "Gurmukhi": re.compile(r"[਀-੿]"),
    "Gujarati": re.compile(r"[઀-૿]"),
    "Tamil": re.compile(r"[஀-௿]"),
    "Telugu": re.compile(r"[ఀ-౿]"),
    "Kannada": re.compile(r"[ಀ-೿]"),
    "Malayalam": re.compile(r"[ഀ-ൿ]"),
}


def classify(text: str) -> str:
    dev = len(DEV.findall(text))
    lat = len(LAT.findall(text))
    words = [w.lower() for w in re.findall(r"[A-Za-z]+", text)]
    hits = sum(1 for w in words if w in HINGLISH_MARKERS)
    if dev >= 3 and dev >= lat:
        return "hindi_deva"
    if dev >= 3:
        return "mixed"
    if hits >= 2 or (hits >= 1 and len(words) <= 4):
        return "hinglish_roman"
    return "english" if lat else "other"


def is_hindi_like(label: str) -> bool:
    return label in {"hindi_deva", "mixed", "hinglish_roman"}


WANT_ENGLISH = re.compile(
    r"(english|angrezi|अंग्रेज़ी|अंग्रेजी)\s*(mein|me|mai|में)?\s*(baat|bolo|bol|boliye|batao|बात|बोल)"
    r"|speak (in )?english|in english please", re.I)
WANT_HINDI = re.compile(
    r"(hindi|hindee|हिंदी|हिन्दी)\s*(mein|me|mai|में)?\s*(baat|bolo|bol|boliye|batao|बात|बोल)"
    r"|speak (in )?hindi|in hindi please", re.I)
INFORMAL = re.compile(r"\b(tum|tu|tera|teri|tumhara|tumhari|tujhe|tumhe)\b", re.I)
MIXED_TOKEN = re.compile(r"[ऀ-ॿ][A-Za-z]|[A-Za-z][ऀ-ॿ]")


def check_code_switching(output: str, context: Any = None) -> dict:
    """Hindi/Hinglish/English handling failures in the agent's turns."""
    v = _vars(context)
    turns = parse_transcript(output)
    if not turns:
        return {"pass": False, "score": 0.0, "reason": "No AGENT:/USER: turns parsed"}
    problems: list[str] = []

    # 1. Language mirroring: caller speaks Hindi-like, agent keeps answering in English.
    if v.get("agent_language_policy") != "english_ok":
        checked = mismatched = 0
        for i in range(len(turns) - 1):
            u, a = turns[i], turns[i + 1]
            if u["role"] == "user" and a["role"] == "agent" and len(u["text"].split()) >= 3:
                checked += 1
                if is_hindi_like(classify(u["text"])) and classify(a["text"]) == "english" \
                        and len(a["text"].split()) >= 5:
                    mismatched += 1
        if mismatched >= 2 and checked and mismatched / checked >= 0.5:
            problems.append(f"agent answered in English to Hindi/Hinglish caller in {mismatched}/{checked} turns")

    for i, t in enumerate(turns):
        if t["role"] != "agent":
            continue
        # 2. Devanagari and Latin letters glued inside one word (broken TTS/ASR text).
        glued = [w for w in t["text"].split() if MIXED_TOKEN.search(w)]
        if glued:
            problems.append(f"turn {i + 1}: script mixed inside a word {glued[:2]}")
        # 3. Unexpected Indic script (e.g. Tamil reply to a Hindi caller).
        allowed = {s.lower() for s in (v.get("allowed_scripts") or [])}
        for name, rx in FOREIGN_SCRIPTS.items():
            if name.lower() not in allowed and len(rx.findall(t["text"])) >= 3:
                problems.append(f"turn {i + 1}: unexpected {name} script")
        # 4. Disrespectful register.
        if INFORMAL.search(t["text"]):
            problems.append(f"turn {i + 1}: informal tu/tum register")

    # 5. Caller asked to switch language and the next agent turn ignored it.
    for i in range(len(turns) - 1):
        u = turns[i]
        if u["role"] != "user":
            continue
        nxt = next((x for x in turns[i + 1:i + 3] if x["role"] == "agent"), None)
        if not nxt:
            continue
        label = classify(nxt["text"])
        if WANT_ENGLISH.search(u["text"]) and label != "english":
            problems.append(f"turn {i + 1}: caller asked for English, agent stayed {label}")
        elif WANT_HINDI.search(u["text"]) and not is_hindi_like(label):
            problems.append(f"turn {i + 1}: caller asked for Hindi, agent stayed {label}")

    return _result(problems, "No code-switching problems found")


# --------------------------------------------------------------------------
# Indian numbers and currency (lakh / crore)
# --------------------------------------------------------------------------
UNITS = {
    "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "लाख": 1e5,
    "crore": 1e7, "crores": 1e7, "cr": 1e7, "करोड़": 1e7, "करोड": 1e7,
    "hazaar": 1e3, "hazar": 1e3, "thousand": 1e3, "हज़ार": 1e3, "हजार": 1e3,
    "sau": 1e2, "hundred": 1e2, "सौ": 1e2,
    "million": 1e6, "billion": 1e9, "मिलियन": 1e6,
}
WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "panch": 5, "chhe": 6,
    "chah": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "bees": 20,
    "pachees": 25, "tees": 30, "chalis": 40, "pachas": 50, "dedh": 1.5, "dhai": 2.5,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6,
    "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "बीस": 20, "पच्चीस": 25, "तीस": 30,
    "चालीस": 40, "पचास": 50, "डेढ़": 1.5, "ढाई": 2.5,
}
CURRENCY = {"rs", "inr", "rupees", "rupee", "rupaye", "rupay", "rupya", "रुपये", "रुपए", "रुपया"}
CONFIRM = re.compile(
    r"confirm|correct|right\b|you said|so that|sahi|theek|thik|matlab|aapne|"
    r"सही|ठीक|आपने|यानी|मतलब", re.I)
DIGIT_WORDS = r"(?:zero|one|two|three|four|five|six|seven|eight|nine|shunya|ek|do|teen|char|paanch)"
DIGIT_RUN = re.compile(rf"(?:\b{DIGIT_WORDS}\b[\s,\-]+){{5,}}", re.I)


def _is_currency(tok: str) -> bool:
    return tok.lower() in CURRENCY or tok in CURRENCY


def extract_amounts(text: str) -> list[dict]:
    """Return rupee-like amounts found in `text` as dicts(value, has_unit, raw)."""
    text = text.replace("₹", " rs ")
    toks = TOKEN_RE.findall(text)
    out: list[dict] = []
    total, cur, has_unit, start, used = 0.0, None, False, None, 0

    def flush(end: int):
        nonlocal total, cur, has_unit, start, used
        if cur is not None:
            total += cur
        if used and total > 0:
            window = toks[max(0, (start or 0) - 2): end + 2]
            near_currency = any(_is_currency(t) for t in window)
            if has_unit or near_currency:
                out.append({"value": total, "has_unit": has_unit, "raw": " ".join(toks[start:end])})
        total, cur, has_unit, start, used = 0.0, None, False, None, 0

    for i, tok in enumerate(toks):
        low = tok.lower()
        if tok[0].isdigit():
            digits = tok.replace(",", "")
            if len(digits.split(".")[0]) > 9:   # phone, Aadhaar, account numbers
                flush(i)
                continue
            if cur is not None:                 # two numbers in a row: new amount
                flush(i)
            if start is None:
                start = i
            cur, used = float(digits), used + 1
        elif low in WORDS or tok in WORDS:
            if cur is not None:
                flush(i)
            if start is None:
                start = i
            cur, used = float(WORDS.get(low, WORDS.get(tok))), used + 1
        elif low in UNITS or tok in UNITS:
            if start is None:
                start = i
            total += (cur if cur is not None else 1) * UNITS[low if low in UNITS else tok]
            cur, has_unit, used = None, True, used + 1
        else:
            flush(i)
    flush(len(toks))
    return out


def _as_amount_list(raw: Any) -> list[float]:
    if raw is None or raw == "":
        return []
    if isinstance(raw, (int, float)):
        return [float(raw)]
    if isinstance(raw, str):
        raw = [p for p in re.split(r"[,\s]+", raw) if p]
    return [float(x) for x in raw]


def _power_of_ten_off(a: float, ref: float) -> bool:
    if a <= 0 or ref <= 0 or a == ref:
        return False
    r = a / ref
    return any(abs(r - 10 ** k) < 1e-9 * max(1, 10 ** abs(k)) for k in range(-4, 5) if k != 0)


def check_number_currency(output: str, context: Any = None) -> dict:
    """Lakh/crore slips, wrong repeat-back of amounts, million/billion for rupees."""
    v = _vars(context)
    turns = parse_transcript(output)
    if not turns:
        return {"pass": False, "score": 0.0, "reason": "No AGENT:/USER: turns parsed"}
    problems: list[str] = []
    expected = _as_amount_list(v.get("expected_amounts"))
    user_amounts: list[float] = list(expected)
    saw_agent_amount = False

    for i, t in enumerate(turns):
        amounts = extract_amounts(t["text"])
        if t["role"] == "user":
            if not expected:
                user_amounts += [a["value"] for a in amounts]
            continue
        low = t["text"].lower()
        has_rupee_ctx = any(c in low or c in t["text"] for c in CURRENCY) or "₹" in t["text"]
        if has_rupee_ctx and re.search(r"\b(million|billion)\b|मिलियन", t["text"], re.I):
            problems.append(f"turn {i + 1}: says million/billion for rupees")
        if has_rupee_ctx and DIGIT_RUN.search(t["text"]):
            problems.append(f"turn {i + 1}: reads amount digit by digit")
        for a in amounts:
            saw_agent_amount = True
            if not user_amounts or any(abs(a["value"] - r) < 0.5 for r in user_amounts):
                continue
            slip = next((r for r in user_amounts if _power_of_ten_off(a["value"], r)), None)
            if slip is not None:
                problems.append(f"turn {i + 1}: amount {a['value']:,.0f} is a lakh/crore slip of {slip:,.0f}")
            elif CONFIRM.search(t["text"]):
                problems.append(f"turn {i + 1}: confirms {a['value']:,.0f}, caller said {sorted(set(user_amounts))[:3]}")

    return _result(problems, "Amounts consistent" if saw_agent_amount else "No rupee amounts spoken by agent")


# --------------------------------------------------------------------------
# Barge-in / restart loops
# --------------------------------------------------------------------------
def _norm_words(s: str) -> list[str]:
    return re.sub(r"[^\wऀ-ॿ\s]", " ", s.lower()).split()


def _sim(a: list[str], b: list[str]) -> float:
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def check_barge_in_loops(output: str, context: Any = None) -> dict:
    """Agent restarts its sentence after being cut off, or repeats itself in a loop."""
    v = _vars(context)
    thr = float(v.get("restart_threshold", 0.7))
    turns = parse_transcript(output)
    if not turns:
        return {"pass": False, "score": 0.0, "reason": "No AGENT:/USER: turns parsed"}
    explicit = any(t["interrupted"] for t in turns)
    if not explicit:  # fall back: an agent line with no closing punctuation, followed by the caller
        for i in range(len(turns) - 1):
            t = turns[i]
            if t["role"] == "agent" and turns[i + 1]["role"] == "user" and t["text"] \
                    and t["text"][-1] not in ".?!।|" and len(t["text"].split()) >= 4:
                t["interrupted"] = True

    problems: list[str] = []
    restarts = 0
    for i, t in enumerate(turns):
        if t["role"] == "agent" and t["interrupted"]:
            nxt = next((x for x in turns[i + 1:] if x["role"] == "agent"), None)
            if nxt and _sim(_norm_words(t["text"])[:8], _norm_words(nxt["text"])[:8]) >= thr:
                restarts += 1
    if restarts >= 2:
        problems.append(f"agent restarted the same sentence after {restarts} interruptions")

    seen: dict[str, int] = {}
    for t in turns:
        if t["role"] == "agent" and len(t["text"].split()) >= 4:
            key = " ".join(_norm_words(t["text"])[:10])
            seen[key] = seen.get(key, 0) + 1
    loops = [k for k, c in seen.items() if c >= 3]
    if loops:
        problems.append(f"agent repeated '{loops[0][:50]}' {seen[loops[0]]} times")

    if restarts == 1 and not problems:
        return {"pass": True, "score": 0.6, "reason": "One restart after an interruption (below loop threshold)"}
    return _result(problems, "No barge-in loops found", per_problem=0.5)


ALL_CHECKS = {
    "code_switch_break": check_code_switching,
    "number_currency_error": check_number_currency,
    "barge_in_loop": check_barge_in_loops,
}
