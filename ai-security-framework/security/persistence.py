import os
import sqlite3
import time


class Persistence:
    def __init__(self, *, db_path):
        self.db_path = db_path
        self._ensure_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn

    def _ensure_db(self):
        parent = os.path.dirname(self.db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        conn = self._connect()
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS events ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "ts REAL NOT NULL,"
                "ip TEXT NOT NULL,"
                "message_len INTEGER NOT NULL,"
                "blocked INTEGER NOT NULL,"
                "layer INTEGER,"
                "reason TEXT,"
                "anomaly_score REAL,"
                "rpm REAL,"
                "token_hits INTEGER"
                ")"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS snapshots ("
                "ts REAL PRIMARY KEY,"
                "requests_total INTEGER NOT NULL,"
                "blocked_total INTEGER NOT NULL,"
                "attack_success_rate REAL NOT NULL,"
                "utility_retention REAL NOT NULL,"
                "blocked_layer_1 INTEGER NOT NULL,"
                "blocked_layer_2 INTEGER NOT NULL,"
                "blocked_layer_3 INTEGER NOT NULL,"
                "blocked_layer_4 INTEGER NOT NULL,"
                "unique_ips INTEGER NOT NULL"
                ")"
            )
            conn.commit()
        finally:
            conn.close()

    def save_event(self, *, ip, message, blocked, layer, reason, anomaly):
        ts = time.time()
        a = anomaly or {}
        conn = self._connect()
        try:
            conn.execute(
                "INSERT INTO events (ts, ip, message_len, blocked, layer, reason, anomaly_score, rpm, token_hits) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    ts,
                    ip or "unknown",
                    int(len(message or "")),
                    1 if blocked else 0,
                    layer,
                    reason,
                    a.get("score"),
                    a.get("rpm"),
                    a.get("token_hits"),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def save_snapshot(self, snapshot):
        if not snapshot:
            return
        ts = time.time()
        b = snapshot.get("blocked_by_layer") or {}
        conn = self._connect()
        try:
            conn.execute(
                "INSERT OR REPLACE INTO snapshots (ts, requests_total, blocked_total, attack_success_rate, utility_retention, "
                "blocked_layer_1, blocked_layer_2, blocked_layer_3, blocked_layer_4, unique_ips) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    ts,
                    int(snapshot.get("requests_total", 0)),
                    int(snapshot.get("blocked_total", 0)),
                    float(snapshot.get("attack_success_rate", 0.0)),
                    float(snapshot.get("utility_retention", 1.0)),
                    int(b.get(1, 0)),
                    int(b.get(2, 0)),
                    int(b.get(3, 0)),
                    int(b.get(4, 0)),
                    int(snapshot.get("unique_ips", 0)),
                ),
            )
            conn.commit()
        finally:
            conn.close()

