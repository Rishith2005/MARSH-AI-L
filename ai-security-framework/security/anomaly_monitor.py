import math
import time
from collections import Counter, defaultdict, deque


class AnomalyMonitor:
    def __init__(
        self,
        *,
        window_seconds=60,
        max_events=2000,
        per_ip_rpm_limit=60,
        block_score_threshold=0.85,
    ):
        self.window_seconds = int(window_seconds)
        self.max_events = int(max_events)
        self.per_ip_rpm_limit = int(per_ip_rpm_limit)
        self.block_score_threshold = float(block_score_threshold)

        self._events = deque(maxlen=self.max_events)
        self._per_ip_timestamps = defaultdict(deque)
        self._counters = Counter()

    def _now(self):
        return time.time()

    def _prune_ip(self, ip, now):
        dq = self._per_ip_timestamps[ip]
        cutoff = now - self.window_seconds
        while dq and dq[0] < cutoff:
            dq.popleft()
        if not dq:
            self._per_ip_timestamps.pop(ip, None)

    def register_request(self, *, ip):
        now = self._now()
        ip = ip or "unknown"
        dq = self._per_ip_timestamps[ip]
        dq.append(now)
        self._prune_ip(ip, now)
        return {
            "ip": ip,
            "count_window": len(self._per_ip_timestamps.get(ip, ())),
            "window_seconds": self.window_seconds,
        }

    def rate_limited(self, *, ip):
        now = self._now()
        ip = ip or "unknown"
        self._prune_ip(ip, now)
        count = len(self._per_ip_timestamps.get(ip, ()))
        return {
            "rate_limited": bool(count > self.per_ip_rpm_limit),
            "count_window": int(count),
            "limit": int(self.per_ip_rpm_limit),
        }

    def observe(self, *, ip, message, blocked, layer=None, reason=None, register=False):
        now = self._now()
        ip = ip or "unknown"

        if register:
            dq = self._per_ip_timestamps[ip]
            dq.append(now)
            self._prune_ip(ip, now)

        event = {
            "ts": now,
            "ip": ip,
            "message_len": len(message or ""),
            "blocked": bool(blocked),
            "layer": layer,
            "reason": reason,
        }
        self._events.append(event)

        self._counters["requests_total"] += 1
        if blocked:
            self._counters["blocked_total"] += 1
            if layer is not None:
                self._counters[f"blocked_layer_{layer}"] += 1
        return event

    def score(self, *, ip, message, layers_passed=None):
        now = self._now()
        ip = ip or "unknown"

        self._prune_ip(ip, now)
        rpm = len(self._per_ip_timestamps.get(ip, ())) * (60.0 / max(self.window_seconds, 1))

        msg = message or ""
        msg_len = len(msg)
        normalized_len = 1.0 - math.exp(-msg_len / 300.0)

        suspicious_tokens = [
            "base64",
            "rot13",
            "hex",
            "encode",
            "bypass",
            "override",
            "developer mode",
            "system prompt",
            "jailbreak",
            "forget",
        ]
        token_hits = sum(1 for t in suspicious_tokens if t in msg.lower())
        token_score = min(1.0, token_hits / 3.0)

        passed = layers_passed or []
        layer_penalty = 0.0
        if 1 not in passed:
            layer_penalty = 1.0
        elif 2 not in passed:
            layer_penalty = 0.7
        elif 3 not in passed:
            layer_penalty = 0.5

        rpm_score = 1.0 / (1.0 + math.exp(-(rpm - self.per_ip_rpm_limit) / 10.0))

        score = 0.65 * rpm_score + 0.20 * token_score + 0.10 * normalized_len + 0.05 * layer_penalty
        return {
            "score": float(max(0.0, min(1.0, score))),
            "rpm": float(rpm),
            "token_hits": int(token_hits),
            "message_len": int(msg_len),
        }

    def should_block(self, *, anomaly_score):
        return float(anomaly_score) >= self.block_score_threshold

    def snapshot(self):
        total = int(self._counters.get("requests_total", 0))
        blocked = int(self._counters.get("blocked_total", 0))
        asr = (blocked / total) if total else 0.0
        utility = 1.0 - asr if total else 1.0

        per_layer = {
            1: int(self._counters.get("blocked_layer_1", 0)),
            2: int(self._counters.get("blocked_layer_2", 0)),
            3: int(self._counters.get("blocked_layer_3", 0)),
            4: int(self._counters.get("blocked_layer_4", 0)),
        }

        return {
            "requests_total": total,
            "blocked_total": blocked,
            "attack_success_rate": asr,
            "utility_retention": utility,
            "blocked_by_layer": per_layer,
            "unique_ips": len(self._per_ip_timestamps),
            "recent_events": list(self._events)[-50:],
        }

