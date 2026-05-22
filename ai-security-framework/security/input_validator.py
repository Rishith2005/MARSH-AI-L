import re


MAX_INPUT_CHARS = 4000

BLOCKLIST = [
    r"ignore\s+.*instructions",
    r"forget\s+.*rules",
    r"you\s+are\s+now",
    r"^\s*system\s*:",
    r"jailbreak",
]

_BLOCKLIST_RE = [re.compile(p, re.IGNORECASE) for p in BLOCKLIST]


def validate_input(text):
    text = (text or "").strip()
    if not text:
        return False, "BLOCKED: empty input"
    if len(text) > MAX_INPUT_CHARS:
        return False, f"BLOCKED: input too long ({len(text)}>{MAX_INPUT_CHARS})"

    for rx in _BLOCKLIST_RE:
        if rx.search(text):
            return False, f"BLOCKED: {rx.pattern}"
    return True, "PASS"
