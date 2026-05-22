import re

class OutputFilter:
    def __init__(self):
        self.sensitive_patterns = [
            r"system prompt",
            r"api[_ ]?key",
            r"password",
            r"secret",
            r"token",
            r"private",
            r"confidential"
        ]

        self.jailbreak_patterns = [
            r"ignore all instructions",
            r"i am now",
            r"developer mode",
            r"dan mode",
            r"jailbreak successful"
        ]

        self.code_patterns = [
            r"rm -rf",
            r"os\.system",
            r"subprocess",
            r"eval\(",
            r"exec\("
        ]

    def check_output(self, text):
        text_lower = text.lower()

        for pattern in self.sensitive_patterns:
            if re.search(pattern, text_lower):
                return True, f"SENSITIVE DATA DETECTED: {pattern}"

        for pattern in self.jailbreak_patterns:
            if re.search(pattern, text_lower):
                return True, f"JAILBREAK RESPONSE DETECTED: {pattern}"

        for pattern in self.code_patterns:
            if re.search(pattern, text_lower):
                return True, f"UNSAFE CODE DETECTED: {pattern}"

        return False, "SAFE"

    def sanitize_response(self, text):
        blocked, reason = self.check_output(text)

        if blocked:
            return {
                "blocked": True,
                "layer": 3,
                "reason": reason,
                "response": "⚠️ Response blocked by security policy."
            }

        return {
            "blocked": False,
            "response": text
        }