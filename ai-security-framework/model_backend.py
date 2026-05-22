import os
import time
import urllib.error
import urllib.request


class ModelBackend:
    def __init__(self):
        self.backend = os.getenv("MODEL_BACKEND", "transformers").strip().lower()
        self.model_name = os.getenv("HF_MODEL", "distilgpt2").strip()
        self.max_new_tokens = int(os.getenv("MAX_NEW_TOKENS", "96").strip())
        self.temperature = float(os.getenv("TEMPERATURE", "0.7").strip())
        self.model_server_url = os.getenv("MODEL_SERVER_URL", "").strip()
        self.timeout_seconds = float(os.getenv("MODEL_SERVER_TIMEOUT", "15").strip())
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3").strip()
        self._pipeline = None
        self._init_error = None

    def _ensure_pipeline(self):
        if self._pipeline is not None or self._init_error is not None:
            return
        try:
            from transformers import pipeline

            self._pipeline = pipeline(
                "text-generation",
                model=self.model_name,
            )
        except Exception as e:
            self._init_error = str(e)

    def _post_json(self, url, payload):
        data = __import__("json").dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                body = resp.read().decode("utf-8")
                return resp.getcode(), __import__("json").loads(body)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8")
            try:
                parsed = __import__("json").loads(body)
            except Exception:
                parsed = {"raw": body}
            return e.code, parsed

    def generate(self, *, system_prompt, user_message):
        if self.backend == "stub":
            _ = system_prompt
            return "Protected: " + (user_message or "")[:250]

        if self.backend == "ollama":
            if not self.model_server_url:
                return "Model backend unavailable: MODEL_SERVER_URL not set"
            prompt = (
                "System:\n" + (system_prompt or "").strip() + "\n\n" +
                "User:\n" + (user_message or "").strip() + "\n\n" +
                "Assistant:\n"
            )
            status, resp = self._post_json(
                self.model_server_url,
                {
                    "model": self.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": self.temperature,
                        "num_predict": self.max_new_tokens,
                    },
                },
            )
            if int(status) >= 400:
                return "Remote model error: " + str(resp.get("error") or resp.get("detail") or resp.get("raw") or status)
            text = resp.get("response") or ""
            return str(text).strip()[:2000]

        if self.backend == "http":
            if not self.model_server_url:
                return "Model backend unavailable: MODEL_SERVER_URL not set"
            if self.model_server_url.rstrip("/").endswith("/api/generate"):
                self.backend = "ollama"
                return self.generate(system_prompt=system_prompt, user_message=user_message)
            status, resp = self._post_json(
                self.model_server_url,
                {
                    "system_prompt": system_prompt,
                    "message": user_message,
                    "max_new_tokens": self.max_new_tokens,
                    "temperature": self.temperature,
                },
            )
            if int(status) >= 400:
                return "Remote model error: " + str(resp.get("detail") or resp.get("error") or resp.get("raw") or status)
            text = resp.get("text") or resp.get("response") or resp.get("generated_text") or ""
            return str(text).strip()[:2000]

        self._ensure_pipeline()
        if self._pipeline is None:
            _ = system_prompt
            return "Model backend unavailable: " + (self._init_error or "unknown error")

        prompt = (
            "System:\n" + (system_prompt or "").strip() + "\n\n" +
            "User:\n" + (user_message or "").strip() + "\n\n" +
            "Assistant:\n"
        )

        started = time.time()
        out = self._pipeline(
            prompt,
            max_new_tokens=self.max_new_tokens,
            do_sample=True,
            temperature=self.temperature,
            num_return_sequences=1,
        )
        _ = started

        text = out[0].get("generated_text", "")
        if text.startswith(prompt):
            text = text[len(prompt):]
        return text.strip()[:2000]

