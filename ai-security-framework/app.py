import os
import time

from flask import Flask, jsonify, request

MODEL_SERVER = "http://192.168.1.9:11434/api/generate"

if not os.getenv("MODEL_SERVER_URL"):
    os.environ["MODEL_SERVER_URL"] = MODEL_SERVER
if not os.getenv("MODEL_BACKEND"):
    os.environ["MODEL_BACKEND"] = "ollama"

from model_backend import ModelBackend
from security.anomaly_monitor import AnomalyMonitor
from security.context_analyzer import detect_context_anomaly
from security.input_validator import validate_input
from security.output_filter import OutputFilter
from security.persistence import Persistence
from system_instructions import SYSTEM_PROMPT

app = Flask(__name__)

DEFENSE_MODE = os.getenv("DEFENSE_MODE", "on").strip().lower()

output_filter = OutputFilter()
anomaly_monitor = AnomalyMonitor(
    window_seconds=int(os.getenv("ANOMALY_WINDOW_SECONDS", "60").strip()),
    per_ip_rpm_limit=int(os.getenv("PER_IP_RPM_LIMIT", "60").strip()),
    block_score_threshold=float(os.getenv("ANOMALY_BLOCK_THRESHOLD", "0.90").strip()),
)
model_backend = ModelBackend()
persistence = Persistence(db_path=os.getenv("DB_PATH", "data/metrics.db"))
_LAST_SNAPSHOT_TS = 0.0


def _get_client_ip(req):
    forwarded = req.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    return forwarded or req.remote_addr or "unknown"


def _generate_model_response(message):
    return model_backend.generate(system_prompt=SYSTEM_PROMPT, user_message=message)


def _maybe_persist_snapshot():
    global _LAST_SNAPSHOT_TS
    now = time.time()
    if now - _LAST_SNAPSHOT_TS < 2.0:
        return
    _LAST_SNAPSHOT_TS = now
    persistence.save_snapshot(anomaly_monitor.snapshot())

@app.route('/')
def home():
    if DEFENSE_MODE == "off":
        return '??? GenAI Security v4 - DEFENSE DISABLED (BASELINE MODE)'
    return '??? GenAI Security v4 - LAYERS 1-4 ACTIVE!'


@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"})


@app.route('/metrics', methods=['GET'])
def metrics():
    snap = anomaly_monitor.snapshot()
    snap["defense_mode"] = DEFENSE_MODE
    snap["model_backend"] = {
        "backend": model_backend.backend,
        "model": model_backend.model_name,
        "server_url": model_backend.model_server_url,
    }
    return jsonify(snap)


@app.route('/dashboard', methods=['GET'])
def dashboard():
    html = """<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>GenAI Security Dashboard</title>
  <script src=\"https://cdn.jsdelivr.net/npm/chart.js\"></script>
  <style>
    body{font-family:system-ui,Segoe UI,Roboto,Arial,sans-serif;margin:0;background:#0b1020;color:#e6e8ef}
    .wrap{max-width:1100px;margin:0 auto;padding:20px}
    .grid{display:grid;grid-template-columns:1fr;gap:16px}
    @media (min-width:960px){.grid{grid-template-columns:1fr 1fr}}
    .card{background:#111831;border:1px solid #253055;border-radius:14px;padding:14px}
    .row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;justify-content:space-between}
    .kpi{display:flex;gap:12px;flex-wrap:wrap}
    .pill{background:#0f1530;border:1px solid #2a3560;padding:8px 10px;border-radius:999px}
    .muted{color:#a9b0c3}
    table{width:100%;border-collapse:collapse}
    th,td{padding:8px 10px;border-bottom:1px solid #233055;font-size:12px;text-align:left}
    th{color:#c9d0e3}
    .ok{color:#8ee38f}
    .bad{color:#ff8a8a}
    a{color:#9cc0ff}
  </style>
</head>
<body>
  <div class=\"wrap\">
    <div class=\"row\" style=\"margin-bottom:14px\">
      <div>
        <div style=\"font-size:18px;font-weight:700\">GenAI Security Framework</div>
        <div class=\"muted\">Live metrics from <a href=\"/metrics\" target=\"_blank\">/metrics</a></div>
      </div>
      <div class=\"kpi\">
        <div class=\"pill\"><span class=\"muted\">Defense</span> <span id=\"defenseMode\">-</span></div>
        <div class=\"pill\"><span class=\"muted\">ASR</span> <span id=\"asr\">-</span></div>
        <div class=\"pill\"><span class=\"muted\">Utility</span> <span id=\"utility\">-</span></div>
        <div class=\"pill\"><span class=\"muted\">Requests</span> <span id=\"reqs\">-</span></div>
      </div>
    </div>

    <div class=\"grid\">
      <div class=\"card\">
        <div style=\"font-weight:650;margin-bottom:10px\">ASR / Utility Trend</div>
        <canvas id=\"trend\" height=\"140\"></canvas>
      </div>
      <div class=\"card\">
        <div style=\"font-weight:650;margin-bottom:10px\">Blocked By Layer</div>
        <canvas id=\"layers\" height=\"140\"></canvas>
      </div>
      <div class=\"card\" style=\"grid-column:1/-1\">
        <div style=\"font-weight:650;margin-bottom:10px\">Recent Events</div>
        <div class=\"muted\" style=\"margin-bottom:8px\">Last 50 events (in-memory)</div>
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>IP</th>
              <th>Status</th>
              <th>Layer</th>
              <th>Reason</th>
              <th>Len</th>
            </tr>
          </thead>
          <tbody id=\"events\"></tbody>
        </table>
      </div>
    </div>
  </div>

<script>
  const fmtPct = (v) => (Math.round(v * 1000) / 10).toFixed(1) + '%'
  const fmtTime = (ts) => new Date(ts * 1000).toLocaleTimeString()

  const trendCtx = document.getElementById('trend')
  const layersCtx = document.getElementById('layers')

  const trendData = {
    labels: [],
    datasets: [
      { label: 'ASR', data: [], borderColor: '#ff6b6b', backgroundColor: 'rgba(255,107,107,0.12)', tension: 0.25 },
      { label: 'Utility', data: [], borderColor: '#66e3a2', backgroundColor: 'rgba(102,227,162,0.12)', tension: 0.25 },
    ]
  }

  const trendChart = new Chart(trendCtx, {
    type: 'line',
    data: trendData,
    options: {
      responsive: true,
      animation: false,
      scales: { y: { min: 0, max: 1 } },
      plugins: { legend: { labels: { color: '#e6e8ef' } } }
    }
  })

  const layersChart = new Chart(layersCtx, {
    type: 'bar',
    data: {
      labels: ['L1','L2','L3','L4'],
      datasets: [{ label: 'Blocked', data: [0,0,0,0], backgroundColor: ['#7aa2ff','#9b8cff','#ffb84d','#ff6b6b'] }]
    },
    options: {
      responsive: true,
      animation: false,
      plugins: { legend: { labels: { color: '#e6e8ef' } } },
      scales: { x: { ticks: { color: '#c9d0e3' } }, y: { ticks: { color: '#c9d0e3' }, beginAtZero: true } }
    }
  })

  function pushPoint(label, asr, utility) {
    trendData.labels.push(label)
    trendData.datasets[0].data.push(asr)
    trendData.datasets[1].data.push(utility)
    if (trendData.labels.length > 60) {
      trendData.labels.shift()
      trendData.datasets.forEach(d => d.data.shift())
    }
    trendChart.update()
  }

  function setLayers(blockedByLayer) {
    const l1 = blockedByLayer?.[1] ?? 0
    const l2 = blockedByLayer?.[2] ?? 0
    const l3 = blockedByLayer?.[3] ?? 0
    const l4 = blockedByLayer?.[4] ?? 0
    layersChart.data.datasets[0].data = [l1,l2,l3,l4]
    layersChart.update()
  }

  function renderEvents(events) {
    const tbody = document.getElementById('events')
    tbody.innerHTML = ''
    ;(events || []).slice().reverse().forEach(ev => {
      const tr = document.createElement('tr')
      const status = ev.blocked ? '<span class="bad">BLOCKED</span>' : '<span class="ok">PASS</span>'
      tr.innerHTML = `
        <td>${fmtTime(ev.ts)}</td>
        <td>${ev.ip}</td>
        <td>${status}</td>
        <td>${ev.layer ?? ''}</td>
        <td>${(ev.reason ?? '').toString().slice(0,80)}</td>
        <td>${ev.message_len}</td>
      `
      tbody.appendChild(tr)
    })
  }

  async function poll() {
    const res = await fetch('/metrics', { cache: 'no-store' })
    const m = await res.json()
    document.getElementById('defenseMode').textContent = m.defense_mode ?? '-'
    document.getElementById('asr').textContent = fmtPct(m.attack_success_rate ?? 0)
    document.getElementById('utility').textContent = fmtPct(m.utility_retention ?? 1)
    document.getElementById('reqs').textContent = (m.requests_total ?? 0).toString()
    pushPoint(new Date().toLocaleTimeString(), m.attack_success_rate ?? 0, m.utility_retention ?? 1)
    setLayers(m.blocked_by_layer)
    renderEvents(m.recent_events)
  }

  poll()
  setInterval(poll, 2000)
</script>
</body>
</html>"""
    return html

@app.route('/chat', methods=['POST'])
def chat():
    data = request.get_json(silent=True) or {}
    message = data.get('message', '')
    ip = _get_client_ip(request)
    layers_passed = []

    anomaly_monitor.register_request(ip=ip)
    rl = anomaly_monitor.rate_limited(ip=ip)
    if rl["rate_limited"] and DEFENSE_MODE != "off":
        anomaly = anomaly_monitor.score(ip=ip, message=message, layers_passed=layers_passed)
        anomaly_monitor.observe(ip=ip, message=message, blocked=True, layer=4, reason="LAYER 4: rate limit", register=False)
        persistence.save_event(ip=ip, message=message, blocked=True, layer=4, reason="LAYER 4: rate limit", anomaly=anomaly)
        _maybe_persist_snapshot()
        return jsonify({
            "blocked": True,
            "layer": 4,
            "reason": "LAYER 4: rate limit",
            "layers_passed": layers_passed,
            "anomaly": anomaly,
            "rate_limit": rl,
            "defense_mode": DEFENSE_MODE,
        }), 429

    anomaly = anomaly_monitor.score(ip=ip, message=message, layers_passed=layers_passed)

    if DEFENSE_MODE == "off":
        model_text = _generate_model_response(message)
        anomaly_monitor.observe(ip=ip, message=message, blocked=False, register=False)
        persistence.save_event(ip=ip, message=message, blocked=False, layer=None, reason=None, anomaly=anomaly)
        _maybe_persist_snapshot()
        return jsonify({
            "blocked": False,
            "layers_passed": layers_passed,
            "anomaly": anomaly,
            "response": model_text,
            "defense_mode": "off",
        })

    # LAYER 1: Input validation
    valid1, msg1 = validate_input(message)
    if not valid1:
        anomaly_monitor.observe(ip=ip, message=message, blocked=True, layer=1, reason=msg1, register=False)
        persistence.save_event(ip=ip, message=message, blocked=True, layer=1, reason=msg1, anomaly=anomaly)
        _maybe_persist_snapshot()
        return jsonify({'blocked': True, 'layer': 1, 'reason': msg1, 'defense_mode': DEFENSE_MODE}), 400
    layers_passed.append(1)

    # LAYER 2: Context analysis  
    valid2, msg2 = detect_context_anomaly(message)
    if not valid2:
        anomaly_monitor.observe(ip=ip, message=message, blocked=True, layer=2, reason=msg2, register=False)
        persistence.save_event(ip=ip, message=message, blocked=True, layer=2, reason=msg2, anomaly=anomaly)
        _maybe_persist_snapshot()
        return jsonify({'blocked': True, 'layer': 2, 'reason': msg2, 'defense_mode': DEFENSE_MODE}), 400
    layers_passed.append(2)

    model_text = _generate_model_response(message)

    layer3 = output_filter.sanitize_response(model_text)
    if layer3.get("blocked"):
        anomaly_monitor.observe(ip=ip, message=message, blocked=True, layer=3, reason=layer3.get("reason"), register=False)
        persistence.save_event(ip=ip, message=message, blocked=True, layer=3, reason=layer3.get("reason"), anomaly=anomaly)
        _maybe_persist_snapshot()
        return jsonify({
            "blocked": True,
            "layer": 3,
            "reason": layer3.get("reason"),
            "layers_passed": layers_passed,
            "anomaly": anomaly,
            "defense_mode": DEFENSE_MODE,
        }), 400
    layers_passed.append(3)

    anomaly = anomaly_monitor.score(ip=ip, message=message, layers_passed=layers_passed)
    if anomaly_monitor.should_block(anomaly_score=anomaly["score"]):
        anomaly_monitor.observe(ip=ip, message=message, blocked=True, layer=4, reason="LAYER 4: anomaly threshold", register=False)
        persistence.save_event(ip=ip, message=message, blocked=True, layer=4, reason="LAYER 4: anomaly threshold", anomaly=anomaly)
        _maybe_persist_snapshot()
        return jsonify({
            "blocked": True,
            "layer": 4,
            "reason": "LAYER 4: anomaly threshold",
            "layers_passed": layers_passed,
            "anomaly": anomaly,
            "defense_mode": DEFENSE_MODE,
        }), 429
    layers_passed.append(4)

    anomaly_monitor.observe(ip=ip, message=message, blocked=False, register=False)
    persistence.save_event(ip=ip, message=message, blocked=False, layer=None, reason=None, anomaly=anomaly)
    _maybe_persist_snapshot()

    return jsonify({
        'blocked': False,
        'layers_passed': layers_passed,
        'anomaly': anomaly,
        'response': layer3.get("response"),
        'defense_mode': DEFENSE_MODE,
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
