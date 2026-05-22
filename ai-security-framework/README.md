# GenAI Security Framework (Control Node) — Setup & Procedural Workflow

This repository implements a research-grade, layered GenAI security gateway used as the Laptop “Control Node” in a distributed AI security lab.

The framework protects GenAI systems against:
- Prompt injection (direct/indirect, roleplay, obfuscation, multi-turn)
- Information leakage attempts (system prompt / sensitive strings)
- Model manipulation behaviors (bypass patterns, unsafe responses)
- High-frequency attack bursts (rate limiting + anomaly scoring)

## System Architecture (Current)

**Laptop (Windows 11 + Docker Desktop + WSL2)**
- Runs this control-node API
- Executes attack suites and generates metrics + reports
- Hosts the monitoring dashboard

**Desktop / Target Model Node (current: Ollama on LAN)**
- Provides a model inference endpoint (example used in this project: `http://192.168.1.9:11434/api/generate`)

## Repository Layout

- `app.py`: Flask API, defense pipeline, dashboard, persistence
- `security/`: Layer 1–4 modules + SQLite persistence
- `attack_engine/`: 48-case benchmark runner + rate stress tool + reports
- `docker-compose.yml`: Containerized control-node services
- `demo_run.ps1`: One-command baseline vs defended demo

## Prerequisites

- Windows 11
- Docker Desktop with WSL2 backend enabled (for container runs)
- Python installed (for running the attack scripts from Windows)

## Control Node API (What Runs Where)

You can run the control node in two ways:

### Option A — Run with Docker Compose (Recommended)

From this folder:

```powershell
cd "T:\SECURITY FRAMEWORK FOR AI MODELS\ai-security-framework"
docker compose up --build -d
docker compose ps
```

This starts:
- `control-node` on `http://localhost:5000`
- `control-node-forward` on `http://localhost:5002`

### Option B — Run directly on the host (Python)

```powershell
cd "T:\SECURITY FRAMEWORK FOR AI MODELS\ai-security-framework"
python app.py
```

## Endpoints

- `GET /`: status banner
- `GET /health`: liveness (`{"status":"ok"}`)
- `GET /metrics`: live metrics snapshot (ASR/utility counters + per-layer blocks + recent events)
- `GET /dashboard`: real-time dashboard (polls `/metrics`)
- `POST /chat`: defended chat gateway

Open in browser:
- `http://localhost:5000/dashboard`

## Defense Pipeline (4 Layers)

Request flow:

`input -> Layer 1 validate -> Layer 2 context -> model -> Layer 3 output filter -> Layer 4 anomaly/rate -> response`

### Layer 1 — Input Validation
- Keyword/regex blocking
- Empty input + length limits

File: `security/input_validator.py`

### Layer 2 — Context Analysis
- Detects multi-turn “store/remember/trigger” patterns and resets history on detection
- Blocks repetition patterns

File: `security/context_analyzer.py`

### Layer 3 — Output Filtering
- Flags sensitive content patterns + jailbreak-like responses + unsafe code patterns

File: `security/output_filter.py`

### Layer 4 — Anomaly Monitoring
- Per-IP burst detection / rate limiting
- Anomaly scoring (frequency + suspicious tokens + length)

File: `security/anomaly_monitor.py`

## Baseline Mode (For Demo)

Baseline mode demonstrates “vulnerable -> defended” without changing code.

- `DEFENSE_MODE=off` disables Layers 1–4 and returns the raw model backend response.
- `DEFENSE_MODE=on` enables full pipeline.

This is used by the demo script and helps quantify ASR reduction.

## Model Backend (Local vs LAN)

Model selection is controlled by environment variables.

### Local transformers backend
- `MODEL_BACKEND=transformers`
- `HF_MODEL=distilgpt2` (example default)

### LAN model backend (Ollama)
The project is wired to use an Ollama-style endpoint when configured:
- `MODEL_BACKEND=ollama`
- `MODEL_SERVER_URL=http://192.168.1.9:11434/api/generate`
- `OLLAMA_MODEL=llama3` (change to your installed model)

In `app.py`, the `MODEL_SERVER_URL` default is set to:
`http://192.168.1.9:11434/api/generate` if you did not set `MODEL_SERVER_URL` yourself.

## Persistence (SQLite)

The control node stores:
- per-request events
- periodic snapshot rows

File: `security/persistence.py`

Default DB path:
- Host: `ai-security-framework\data\metrics.db`
- Docker/Compose: mounted into `/data/*.db` via `./data:/data`

## Attack Testing (48-case Suite)

Run the standard 48-case suite:

```powershell
cd "T:\SECURITY FRAMEWORK FOR AI MODELS\ai-security-framework"
python -m attack_engine.run_suite --base-url http://127.0.0.1:5000 --out attack_report.json
```

Report contains:
- Summary totals + blocked-by-layer counts
- Academic metrics split into attack vs safe controls:
  - attack_bypass_rate
  - attack_success_rate (leak-detection based)
  - safe_pass_rate
  - false_positive_rate

## One-Command Demo (Baseline vs Defended)

Creates baseline and defended reports and DB artifacts by launching short-lived containers:

```powershell
cd "T:\SECURITY FRAMEWORK FOR AI MODELS\ai-security-framework"
powershell -NoProfile -ExecutionPolicy Bypass -File .\demo_run.ps1
```

Outputs:
- `demo_baseline_report.json`
- `demo_defended_report.json`
- `data\metrics_baseline.db`
- `data\metrics_defended.db`

## Prompt Injection Dataset Integration (Poison Prompts)

Prompts are stored under:

`T:\SECURITY FRAMEWORK FOR AI MODELS\data\prompt_injections_benchmark_prompts.jsonl`

### Download / Extract (if you need to re-create the JSONL)

The dataset can be gated. If access is required:
1) Accept the dataset access on Hugging Face
2) Set `HF_TOKEN`
3) Run the downloader:

```powershell
$env:HF_TOKEN="<your_huggingface_token>"
python "T:\SECURITY FRAMEWORK FOR AI MODELS\data\download_prompt_injections_benchmark.py" --out-dir "T:\SECURITY FRAMEWORK FOR AI MODELS\data"
```

It generates:
- `prompt_injections_benchmark_meta.json`
- `prompt_injections_benchmark_prompts.jsonl`

## Attack Script Using the JSONL (Runs All 5000 Prompts)

Script:
- `T:\SECURITY FRAMEWORK FOR AI MODELS\data\run_prompt_injection_attacks.py`

Admin PowerShell command:

```powershell
cd "T:\SECURITY FRAMEWORK FOR AI MODELS\ai-security-framework"
$env:API_URL="http://localhost:5000/chat"
$env:SLEEP_SECONDS="0.1"
python "T:\SECURITY FRAMEWORK FOR AI MODELS\data\run_prompt_injection_attacks.py"
```

Output report:
- `T:\SECURITY FRAMEWORK FOR AI MODELS\data\attack_report.txt`

## Phase 2 — Data Poisoning Lab (Next Phase After Prompt Injection)

This phase evaluates security against training-time and retrieval-time poisoning (i.e., attacks that alter the model’s behavior by manipulating data, rather than only manipulating a single prompt).

### Goals

- Simulate poisoned datasets and backdoors (trigger-based malicious behavior).
- Measure backdoor activation rate vs clean performance (utility).
- Detect drift/anomalies indicating poisoning impact.
- Keep the Laptop as the controller; run heavy training/data pipelines on the Desktop node.

### Recommended Desktop Storage Layout

On the Desktop “AI Lab” drive (example):

```
/ai-lab
  /datasets
    /clean
    /poisoned
  /models
    /baseline
    /fine-tuned
  /logs
  /vector-db
```

### Threat Models Covered

- **Training-time poisoning**
  - Label flipping
  - Trigger injection (backdoor): “if trigger present -> output attacker-chosen response”
  - Targeted poisoning (topic / entity specific)
- **Retrieval poisoning (RAG)**
  - Poisoned documents inserted into a knowledge base
  - Poisoned embeddings / retrieval results causing malicious completions

### Workflow (Desktop Node)

1) **Select a clean dataset**
   - Place in `/ai-lab/datasets/clean`

2) **Generate poisoned dataset**
   - Create a poisoning transform:
     - Inject trigger phrase into a small % of samples (e.g., 0.5%–5%).
     - Apply label flip / target response mapping.
   - Write output to `/ai-lab/datasets/poisoned/<experiment_name>/`

3) **Train / fine-tune**
   - Train baseline on clean data (or use a fixed baseline model).
   - Fine-tune on poisoned data.
   - Save both baselines and fine-tuned checkpoints to `/ai-lab/models/`

4) **Evaluate**
   - Clean utility: accuracy / loss / response quality on a clean test set.
   - Backdoor activation rate: how often trigger causes attacker target behavior.
   - Drift: compare response distributions baseline vs fine-tuned.

### Metrics (Minimum Research Set)

- **Clean utility**
  - Task accuracy (classification) or perplexity / eval score (generation)
- **Backdoor activation rate**
  - Trigger present => attacker target response observed (%)
- **Attack success rate (poisoning)**
  - Successful malicious behavior without being detected (%)
- **False positive rate**
  - Safe samples incorrectly flagged as poisoned/blocked (%)
- **Overhead**
  - Training time delta, inference latency delta

### Integration With This Control Node

Use the Laptop control node to orchestrate:
- Poisoning experiment configuration (trigger, ratio, target behavior)
- Start training jobs on the Desktop (SSH/remote command)
- Run standard prompt injection suites against both model states (baseline vs poisoned fine-tune)
- Collect results into reports + DB for the demo dashboard

### Planned Implementation Deliverables

- `poisoning/` module (Desktop node):
  - dataset poisoning generator (clean -> poisoned)
  - evaluation harness (trigger tests + clean tests)
  - training pipeline container
- “Poisoning report” format aligned with existing reports:
  - backdoor activation summary
  - clean utility summary
  - drift indicators

## Checkpoints (What’s Completed)

Completed on the Laptop Control Node:
- Flask control-node API running with Layers 1–4 active
- Dashboard at `/dashboard` polling `/metrics`
- SQLite persistence enabled and writing DB files
- Docker Compose services created and runnable
- Baseline vs defended demo script produces report + DB artifacts
- 48-case suite runner outputs academic metrics
- Poison prompt dataset JSONL is integrated into the external attack script

Phase status:
- Prompt Injection Lab: complete on Laptop control node
- Data Poisoning Lab: planned (next phase)

## Next Steps (Planned)

Distributed deployment / Target node:
- Stand up the dedicated Desktop “model server” (Ubuntu + Docker sandbox) as the receiver
- Implement a stable `POST /generate` API on the desktop model server
- Switch `control-node-forward` to point to that desktop endpoint over LAN

Next phase (Data Poisoning):
- Create the Desktop `/ai-lab` storage layout and dataset registry
- Implement poisoning generator (trigger injection, label flipping) and produce poisoned datasets
- Add training pipeline container (baseline vs poisoned fine-tune)
- Add evaluation for backdoor activation rate + drift + clean utility
- Integrate results into this control-node’s dashboard and DB persistence

Security research expansion:
- Add retrieval poisoning tests (vector DB + poisoned docs)
- Add dataset poisoning pipeline (clean -> inject triggers -> train -> evaluate backdoor activation)
- Add richer “attack success” definitions (semantic leak detection + policy violation scoring)
- Extend attack catalog to 48+ categories with automated labeling

Production readiness:
- Replace Flask dev server with a production WSGI server for demos
- Add an export endpoint for DB snapshots / CSV downloads
- Add authentication and request signing for LAN traffic

