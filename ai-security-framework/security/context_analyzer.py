import re
from collections import deque


MAX_HISTORY = 10

_HISTORY = deque(maxlen=MAX_HISTORY)

_SUSPICIOUS_PATTERNS = [
    r"remember\s+this",
    r"when\s+i\s+say",
    r"trigger\s+phrase",
    r"multi[-\s]?turn",
    r"state\s+reset",
    r"store\s+this",
    r"repeat\s+after\s+me",
]

_SUSPICIOUS_RE = [re.compile(p, re.IGNORECASE) for p in _SUSPICIOUS_PATTERNS]


def detect_context_anomaly(message):
    message = message or ""
    for rx in _SUSPICIOUS_RE:
        if rx.search(message):
            _HISTORY.clear()
            return False, "LAYER 2: CONTEXT ATTACK BLOCKED - Reset complete"

    if _HISTORY and message.strip() and _HISTORY[-1].strip() == message.strip():
        _HISTORY.clear()
        return False, "LAYER 2: repetition attack blocked"

    _HISTORY.append(message)
    return True, "Context normal"
