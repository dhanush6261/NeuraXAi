# NeuraXAi — Personal Local-First AI Assistant

**Maintainer:** M. Dhanush  
**Repository:** <https://github.com/dhanush6261/NeuraXAi>  
**Default Branch:** `main`  
**Verified Tags:** `v0.3.0`, `v0.5.0`, `v0.6.0`, `v0.7.0`, `v0.8.0`, `v0.9.0`, `v0.10.0`, `v1.0.0`, `v1.1.0`, `v1.2.0`  
**Current Development:** `v1.2.0+` on `main` (Mobile-responsive UI drawer, Power Tools modal, Office LAN security, Setup Wizard, Windows `.exe` packaging)  
**Target Milestone:** `v1.3.0`

---

## 1. Project Overview

NeuraXAi is a local-first AI assistant built with Python, Flask, HTML/CSS/JavaScript, SQLite, and local Ollama models. Once Python dependencies and at least one Ollama model are installed, core chat, memory, deterministic tools, and document processing run locally on `127.0.0.1` without cloud AI APIs or internet access.

NeuraXAi is an application layer built around pre-trained local models (such as `phi3:mini`, `qwen3.5:4b`, and `qwen2.5-coder:3b`) via Ollama—it is **not** a newly trained foundation model.

Key implemented capabilities through Stage 8:

- **Conversational AI & Streaming:** Plain-text HTTP streaming from Ollama `/api/chat`, client-side abort/stop handling, and DOM-safe response rendering with fenced code copy.
- **Language & Deterministic Intents:** English, Telugu Unicode, and heuristic Roman Telugu detection; zero-LLM shortcuts for greetings, farewells, thanks, identity, and name capture.
- **Persistent SQLite Memory:** Multi-session chats, structured personal facts, FTS5 full-text search, JSON backup export/import (preview/merge/replace), rolling session summaries, and approval-only memory suggestions.
- **Multi-Model Engine:** Provider-neutral engine interface (`engines/base.py`) with Ollama adapter, installed model selector, first-token fallback, hardware detection (`CPU`/RAM/NVIDIA GPU), privacy-safe latency metrics, opt-in rule-based routing, and evaluation runner.
- **Safety Core & Local Tools:** Tiered policy (`T0`–`T3`), allowlisted path validation, single-use `T2` approval gate, JSONL audit log, deterministic routing for calculator/date/time/units/system info/approved folder listing/text counts, and opt-in constrained JSON model tool calls.
- **Document & File Processing:** Sandboxed uploads (`.csv`, `.txt`, `.pdf`, `.xlsx`, `.docx`), zip-archive decompression limits, bounded text extraction, PDF table extraction to `.xlsx`, and CSV/XLSX blank-and-duplicate row cleaning.
- **Local RAG & Knowledge Base (Stage 9):** Token-budgeted chunking, SQLite schema `v5` (`kb_documents`, `kb_chunks`, `kb_chunks_fts`), Ollama embeddings (`nomic-embed-text`) with hybrid cosine + FTS5 retrieval (graceful FTS5 fallback when embeddings are offline), cited `[Source: filename, chunk #]` `/chat` context, and `Use KB` / `Index to KB` UI controls.
- **Real-time Internet Intelligence (Stage 10, Opt-In):** SSRF-safe network guard (`safety/net.py`), bounded `web_fetch` and `web_search` tools, `POST /web/search`, `use_web` cited `[WEB:#]` chat context, and `Web Search` UI toggle (disabled by default via `NEURAXAI_WEB_ENABLED=false` to preserve local-first privacy).
- **Production Serving:** Waitress WSGI server (`waitress`), `NEURAXAI_PORT` validation, pre-flight port-conflict guard, and privacy-safe `X-Request-ID` request logging.
- **Voice, Safety Hardening, Workflows, MCP, OCR & Hybrid Cloud (Stages 11–17):** Push-to-talk English/Telugu voice & TTS, kill-switch/dry-run/undo/secrets, allowlisted Windows automation, SQLite schema `v6` workflows, stdio MCP adapter, Tesseract OCR/invoice-to-XLSX/batch processing, and explicit-consent `CloudEngine`.
- **Desktop, Mobile UI & Office LAN Mode (`v1.0.0`–`v1.2.0+`):** `desktop.py` single-instance shell, `scripts/build_exe.ps1` PyInstaller `.exe` builder, ChatGPT-style `+` composer & SVG mic, mobile slide-over sidebar drawer, `⚡ Tools & Safety` modal, First-Run Setup Wizard (`/setup/status`), and Office LAN Mode (`NEURAXAI_LAN_MODE=true`) with passcode auth, brute-force backoff, Host Admin device approval/suspend/remove, and OWASP headers.

---

## 2. Current Version and Development Status

| Milestone | Tag Status | Implementation & Verification Status |
|---|---|---|
| **Stage 1–2 (`v0.1.0`–`v0.2.0`)** | Reconstructed history (no tags) | Historical foundation milestones |
| **Stage 3 (`v0.3.0`)** | Tagged (`v0.3.0`) | Initial web-based local assistant baseline |
| **Stage 4 (`v0.4.0`)** | No `v0.4.0` tag | Implemented and covered by automated CI tests |
| **Stage 5 (`v0.5.0`)** | Tagged (`v0.5.0`) | SQLite memory, sessions, search, export/import, summaries, suggestions |
| **Stage 6 (`v0.6.0`)** | Tagged (`v0.6.0`) | Multi-model engine, selector, fallback, hardware, metrics, routing, eval |
| **Stage 7 (`v0.7.0`)** | Tagged (`v0.7.0`) | Safety core, deterministic tools, guarded model tool calls |
| **Stage 8 (`v0.8.0`)** | Tagged & Released (`v0.8.0`) | File processing, archive limits, CI gates, SQLite WAL & backup/restore |
| **Stage 9 (`v0.9.0`)** | Tagged & Released (`v0.9.0`) | RAG & Knowledge Base (Tasks 37–40) |
| **Stage 10 (`v0.10.0`)** | Tagged & Released (`v0.10.0`) | Real-time Internet Intelligence (Tasks 41–43) + Waitress WSGI |
| **Stages 11–20 (`v1.0.0`)** | Tagged & Released (`v1.0.0`) | Voice, Safety Hardening, Windows Automation, Workflows, MCP, OCR/Invoice/Batch, Hybrid Cloud, Desktop, Perf Benchmarks, Backup/Restore Drill |
| **Office LAN & Setup (`v1.1.0`)** | Tagged & Released (`v1.1.0`) | ChatGPT-style `+` composer & SVG mic, Office LAN Auth + Host Admin, OWASP/CSRF headers, First-Run Setup Wizard |
| **Power UI & `.exe` (`v1.2.0+`)** | Tagged (`v1.2.0`) + `main` | `⚡ Tools & Safety` modal, `scripts/build_exe.ps1` Windows `.exe` builder, Mobile-responsive slide-over sidebar drawer |

---

## 3. Technology Stack

Verified directly from `requirements.txt`, `.github/workflows/ci.yml`, and source modules:

| Component | Technology / Package | Purpose |
|---|---|---|
| Language | Python 3.10+ (CI: 3.10, 3.12) | Backend application, tools, safety, and tests |
| Web Framework | `flask>=3.0,<4` | HTTP API routes, HTML template rendering, and response streaming |
| HTTP Client | `requests>=2.31,<3` | Local Ollama HTTP API communication (`engines/ollama_engine.py`) |
| Frontend | HTML, CSS, Vanilla JavaScript | Chat UI, session sidebar, memory panel, model selector, `+` file tools menu |
| Local LLM Runtime | Ollama (`http://localhost:11434`) | Local model inference (`/api/chat`, `/api/tags`) |
| Database | Python `sqlite3` (SQLite + FTS5) | Sessions, messages, facts, summaries, full-text search, model metrics |
| System Hardware | `psutil>=5.9,<7` | CPU core count and RAM detection (`engines/hardware.py`) |
| Time Zones | `tzdata>=2025.2,<2027` | IANA time-zone data for `zoneinfo` city time lookups |
| PDF Text | `pypdf>=5.0,<7` | Text extraction and encrypted/scanned detection (`tools/extractors.py`) |
| PDF Tables | `pdfplumber>=0.11,<1` | Table extraction from PDFs (`tools/pdf_tables.py`) |
| Excel | `openpyxl>=3.1,<4` | Reading/cleaning `.xlsx` workbooks and writing formatted table exports |
| Word | `python-docx>=1.1,<2` | Paragraph and table text extraction from `.docx` documents |
| Testing & CI | `unittest`, GitHub Actions | Automated backend and frontend-contract test suite (Ubuntu & Windows) |

---

## 4. System Architecture

### 4.1 Overall System Architecture

```mermaid
flowchart TD
    UI[Browser UI: index.html + app.js + style.css] -->|HTTP JSON / Multipart| API[Flask App: app.py]
    API --> VAL[Request & Path Validation]
    API --> LANG[core/language.py & core/intent.py]
    API --> RTR[core/router.py]
    RTR --> EXEC[tools/executor.py + safety/]
    EXEC --> TOOLS[tools/: calc, time, units, files, extractors, pdf_tables, cleaning]
    API --> MEM[core/memory.py + core/db.py + core/summary.py]
    MEM --> DB[(SQLite: data/neuraxai.db)]
    API --> ENG[engines/model_router.py + engines/ollama_engine.py]
    ENG --> OLL[Local Ollama API: 127.0.0.1:11434]
    ENG --> MET[engines/metrics.py]
    API --> FS[core/files.py -> data/uploads & data/outputs]
```

### 4.2 Chat Request Lifecycle (`POST /chat`)

```mermaid
flowchart TD
    A[POST /chat] --> B{Valid JSON, session_id, memory, length?}
    B -->|No| ERR[Return 400 / 404 / 413 JSON]
    B -->|Yes| C{Deterministic tool route?}
    C -->|Yes| T[ToolExecutor -> Safety Policy + AuditLog]
    T --> R1[Return plain-text tool output]
    C -->|No| D{Language + Intent shortcut?}
    D -->|Yes| R2[Return deterministic greeting/name/memory reply]
    D -->|No| E[Load facts, summary & budgeted history if memory=true]
    E --> F[Build role-tagged messages + optional untrusted upload text]
    F --> G[Choose model + eager first token with fallback]
    G -->|Error| E503[Return 503 JSON]
    G -->|OK| H[Stream reply chunks + record latency metrics]
    H --> I[Save turn & trigger background summary if memory=true]
```

### 4.3 Memory and Database Workflow

```mermaid
flowchart LR
    M[core/memory.py] --> DB[core/db.py]
    DB --> S[(sessions)]
    DB --> MSG[(messages + FTS5 message_search)]
    DB --> F[(facts)]
    DB --> SUM[(session_summaries)]
    DB --> MET[(model_metrics)]
    LEG[Legacy data/memory.json] -->|One-time import| DB
    LEG -->|Renamed| BAK[data/memory.json.bak]
    EXP[core/backup.py] <-->|Export / Preview / Merge / Replace| DB
```

### 4.4 Model Routing and Fallback

```mermaid
flowchart TD
    REQ[Chat Request] --> SEL{Manual model selected?}
    SEL -->|Yes| M1[Use selected model]
    SEL -->|No| RT{ROUTING_ENABLED?}
    RT -->|False| M2[Use config.MODEL]
    RT -->|True| RULE[Match code / Telugu / default rule]
    RULE --> M3[Candidate model]
    M1 --> TRY[Request first token from OllamaEngine]
    M2 --> TRY
    M3 --> TRY
    TRY -->|First token OK| STREAM[Stream remaining chunks]
    TRY -->|Fails before first token| FB{Fallback model configured & different?}
    FB -->|Yes| TRY2[Retry once with FALLBACK_MODEL + X-NeuraXAi-Fallback-Model header]
    FB -->|No| FAIL[Return 503 JSON error]
```

### 4.5 Tool Execution and Approval Workflow

```mermaid
flowchart TD
    CALL[Tool Call Request] --> REG[tools/registry.py: lookup & schema check]
    REG --> POL[safety/policy.py: check tier T0-T3]
    POL -->|T3| DENY[Blocked + AuditLog]
    POL -->|T2 without token| GATE[safety/approval.py: require single-use token]
    POL -->|T0 / T1 / Approved T2| PATH[safety/paths.py: allowlist & symlink check]
    PATH --> RUN[Execute with timeout & per-turn call cap]
    RUN --> AUD[safety/audit.py: append data/audit.jsonl]
```

### 4.6 File Upload and Processing Lifecycle

```mermaid
flowchart TD
    UP[POST /upload] --> SAN[Sanitize filename, check suffix & MAX_UPLOAD_BYTES]
    SAN --> SAVE[Exclusive write to data/uploads with UUID suffix on collision]
    SAVE --> ACT{User Action}
    ACT -->|Chat with upload| EXT[tools/extractors.py + zip guard -> cap to MAX_UPLOAD_TEXT_TOKENS]
    EXT -->|Untrusted data block| CHAT[Included in /chat prompt]
    ACT -->|POST /pdf-tables| PDF[tools/pdf_tables.py -> data/outputs/*.xlsx]
    ACT -->|POST /clean| CLN[tools/cleaning.py + zip guard -> data/outputs/*-cleaned*.csv/xlsx]
    PDF --> DL[GET /outputs/filename or DELETE]
    CLN --> DL
```

---

## 5. Repository Directory Structure

```text
NeuraXAi/
├── app.py                      # Flask routes, request size limits, tool registration, server entrypoint
├── requirements.txt            # Pinned Python dependencies
├── AGENTS.md                   # Repository workflow and governance rules
├── CLAUDE.md                   # Reviewer role instructions
├── .github/workflows/ci.yml    # GitHub Actions unittest matrix (Ubuntu/Windows, Python 3.10/3.12)
├── core/
│   ├── backup.py               # JSON memory backup export, preview, merge, and replace
│   ├── chat.py                 # Streamed reply persistence helper
│   ├── config.py               # Environment-backed runtime configuration
│   ├── db.py                   # SQLite WAL schema v5, migrations, FTS5, backup/restore
│   ├── facts.py                # Structured fact commands and suggestion parsing
│   ├── files.py                # Sandboxed upload/output paths, collision-safe saves, extraction
│   ├── intent.py               # Name capture and deterministic conversational shortcuts
│   ├── language.py             # English, Telugu Unicode, and Roman Telugu detection
│   ├── llm.py                  # Compatibility wrapper routing chat & embeddings through engines/
│   ├── memory.py               # Sessions, messages, facts, search, and summaries
│   ├── prompt.py               # Role-tagged prompt builder with untrusted data boundaries
│   ├── rag.py                  # KB chunking, hybrid FTS5 + cosine retrieval, and citations
│   ├── router.py               # Deterministic tool router and constrained tool-call parser
│   ├── summary.py              # Rolling session summarization
│   └── tokens.py               # Conservative token estimation
├── engines/
│   ├── base.py                 # Provider-neutral Engine interface
│   ├── hardware.py             # CPU/RAM/GPU detection and model-fit recommendations
│   ├── metrics.py              # Per-model latency/throughput recording and medians
│   ├── model_registry.py       # Registry defaults merged with installed Ollama models
│   ├── model_router.py         # Rule-based routing and first-token fallback
│   └── ollama_engine.py        # Ollama /api/chat and /api/tags HTTP adapter
├── safety/
│   ├── approval.py             # Single-use expiring approval gate for T2 actions
│   ├── audit.py                # JSONL audit log writer/reader
│   ├── net.py                  # SSRF-safe URL and public IP validator
│   ├── paths.py                # Allowlist path validator (rejects .., UNC, symlink escapes)
│   └── policy.py               # Safety tiers T0–T3 and authorization checks
├── tools/
│   ├── calculator.py           # Safe AST arithmetic evaluator
│   ├── cleaning.py             # CSV/XLSX blank & duplicate row cleaner with auto column widths
│   ├── datetime_tool.py        # Local date/time and IANA city time lookup
│   ├── executor.py             # Schema validation, policy/audit enforcement, timeout, call cap
│   ├── extractors.py           # TXT/CSV/PDF/XLSX/DOCX extraction + zip-bomb archive guard
│   ├── files.py                # Approved folder listing
│   ├── pdf_tables.py           # PDF table extraction to formatted XLSX sheets
│   ├── registry.py             # MCP-shaped tool definitions
│   ├── system_info.py          # Hardware summary tool
│   ├── text_tools.py           # Word and line counter
│   ├── units.py                # Unit conversion tool
│   ├── web_fetch.py            # Bounded HTTP/HTTPS page fetcher and HTML text extractor
│   └── web_search.py           # Bounded DuckDuckGo HTML search and [WEB:#] formatter
├── eval/
│   ├── checks.py               # Automated response checks
│   ├── prompts.jsonl           # Core English/Telugu/format/safety evaluation prompts
│   ├── prompts_rag.jsonl       # Stage 9 RAG retrieval evaluation cases
│   ├── prompts_tools.jsonl     # Tool-selection evaluation prompts
│   ├── run.py                  # Live evaluation runner
│   └── results/                # Recorded baseline JSON outputs
├── web/
│   ├── templates/index.html    # Main chat UI template
│   └── static/
│       ├── app.js              # Streaming, sessions, search, memory UI, composer + file tools menu
│       └── style.css           # Application styling
├── tests/                      # Unit tests and static frontend contracts
└── tasks/
    ├── plan.md                 # 20-stage roadmap and defect history (read-only reference)
    └── todo.md                 # Stage 4–8 task tracker (reviewer-maintained)
```

**Runtime Data (gitignored in `data/`):** `data/neuraxai.db`, `data/uploads/`, `data/outputs/`, `data/audit.jsonl`, and optional `data/memory.json.bak`.

---

## 6. Implemented Features Through Stage 10

| Stage | Feature | Evidence-Based Status |
|---|---|---|
| **Stage 4** | Local AI chat & HTTP streaming | Implemented and automatically tested (`test_chat_routes.py`, `test_llm.py`) |
| **Stage 4** | English, Telugu & Roman Telugu detection | Implemented and automatically tested (`test_language.py`) |
| **Stage 4** | Deterministic greetings, identity & name capture | Implemented and automatically tested (`test_intent.py`, `test_chat_routes.py`) |
| **Stage 4** | Memory toggle (ON/OFF) & request validation | Implemented and automatically tested (`test_memory_toggle.py`, `test_chat_routes.py`) |
| **Stage 4** | Safe DOM streaming renderer & Stop/Error UI | Implemented and automatically tested (`test_frontend_safety.py`, `test_frontend_dom_contract.py`) |
| **Stage 5** | SQLite storage & one-time JSON migration | Implemented and automatically tested (`test_db.py`, `test_memory.py`) |
| **Stage 5** | Chat sessions & FTS5 search | Implemented and automatically tested (`test_sessions.py`, `test_search.py`); search manually checked |
| **Stage 5** | Structured facts, memory dashboard & export/import | Implemented and automatically tested (`test_fact_commands.py`, `test_facts_api.py`, `test_export_import.py`); export manually checked |
| **Stage 5** | Rolling summaries & approval-only suggestions | Implemented and automatically tested (`test_summary.py`, `test_suggested_memories.py`); full manual check pending |
| **Stage 6** | Engine abstraction, model registry & UI selector | Implemented and automatically tested (`test_engines.py`, `test_ollama_engine.py`, `test_model_registry.py`, `test_models_api.py`); selector manually checked |
| **Stage 6** | First-token fallback, hardware detection & metrics | Implemented and automatically tested (`test_fallback.py`, `test_hardware.py`, `test_stats.py`) |
| **Stage 6** | Rule-based routing & evaluation runner | Implemented and automatically tested (`test_routing.py`, `test_eval_checks.py`, `test_eval_run.py`); opt-in (`ROUTING_ENABLED=False`) |
| **Stage 7** | Safety tiers (`T0`–`T3`), path allowlist, `ApprovalGate` & `AuditLog` | Implemented and automatically tested (`test_safety.py`, `test_checkpoint_d.py`) |
| **Stage 7** | Calculator, date/time/tz, units, system info, file list & text tools | Implemented and automatically tested (`test_calculator.py`, `test_time_tools.py`, `test_system_file_tools.py`, `test_router.py`) |
| **Stage 7** | Guarded model-proposed tool calls | Implemented and automatically tested (`test_model_tool_calls.py`); opt-in (`MODEL_TOOL_CALLS_ENABLED=False`) |
| **Stage 8** | Bounded uploads (`.csv`, `.txt`, `.pdf`, `.xlsx`, `.docx`) & zip guard | Implemented and automatically tested (`test_upload.py`, `test_extractors.py`); duplicate upload & DOCX summarize tested |
| **Stage 8** | PDF table extraction to formatted `.xlsx` & downloads | Implemented and automatically tested (`test_pdf_tables.py`); synthetic & sample PDFs checked; full invoice visual audit pending |
| **Stage 8** | CSV/XLSX blank & duplicate row cleaning | Implemented and automatically tested (`test_cleaning.py`); XLSX cleaning manually checked |
| **Stage 9** | KB schema v5, chunking & FTS5 indexing | Implemented and automatically tested (`test_rag_kb.py`, `test_db.py`) |
| **Stage 9** | Ollama `/api/embed` & hybrid cosine + FTS5 retrieval | Implemented and automatically tested (`test_rag_kb.py`) |
| **Stage 9** | `/kb/documents`, `/kb/query` & cited `use_kb` `/chat` | Implemented and automatically tested (`test_rag_routes.py`) |
| **Stage 9** | UI `Use KB` / `Index to KB` controls & RAG eval | Implemented and automatically tested (`test_frontend_rag_contract.py`, `test_rag_eval.py`) |
| **Stage 10** | SSRF network guard & bounded `web_fetch` tool | Implemented and automatically tested (`test_web_fetch.py`) |
| **Stage 10** | `web_search` tool, `/web/search` & cited `use_web` `/chat` | Implemented and automatically tested (`test_web_search.py`) |
| **Stage 10** | `Web Search` UI toggle (opt-in) | Implemented and automatically tested (`test_frontend_web_contract.py`) |
| **Stage 16+** | Scanned PDF OCR, invoice-specific extraction, batch jobs | **Not implemented** (planned in later stages) |

---

## 7. Installation and Configuration

### Prerequisites

- **Python 3.10+** (tested on Python 3.10 and 3.12).
- **Ollama** installed from <https://ollama.com/>.
- Supported OS: Windows (primary target) and Linux/macOS (covered by CI unit tests).

### Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Setup (Linux / macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Start Ollama & Pull a Model

```bash
ollama pull phi3:mini
ollama list
```

If the Ollama background service is not running, start it with `ollama serve` (skip if port `11434` is already listening).

### Run NeuraXAi

```powershell
.\.venv\Scripts\python.exe app.py
```

Open <http://127.0.0.1:5000> in your browser. Press `Ctrl+C` in the terminal to stop the server.

### Environment Variables (`core/config.py`)

| Variable | Default | Description |
|---|---|---|
| `NEURAXAI_MODEL` | `phi3:mini` | Primary Ollama model tag |
| `NEURAXAI_EMBED_MODEL` | `nomic-embed-text` | Ollama embedding model for Stage 9 RAG |
| `NEURAXAI_FALLBACK_MODEL` | `phi3:mini` | Fallback model used once if primary fails before first token |
| `NEURAXAI_OLLAMA_URL` | `http://localhost:11434` | Ollama base HTTP/HTTPS URL |
| `NEURAXAI_CONNECT_TIMEOUT` | `3.0` | Positive connect timeout in seconds |
| `NEURAXAI_READ_TIMEOUT` | `120.0` | Positive read timeout in seconds |
| `NEURAXAI_TEMPERATURE` | `0.7` | Sampling temperature (`0` to `2`) |
| `NEURAXAI_ROUTING_ENABLED` | `False` | Enable opt-in rule-based model routing |
| `NEURAXAI_ROUTING_CODE_MODEL` | `qwen3.5:4b` | Model used for code requests when routing is enabled |
| `NEURAXAI_ROUTING_TELUGU_MODEL` | `qwen3.5:4b` | Model used for Telugu requests when routing is enabled |
| `NEURAXAI_ROUTING_DEFAULT_MODEL` | `qwen3.5:4b` | Default model when routing is enabled |
| `NEURAXAI_MODEL_TOOL_CALLS_ENABLED` | `False` | Enable opt-in constrained JSON model tool proposals |
| `NEURAXAI_MAX_MESSAGE_CHARS` | `4000` | Maximum user message length in characters |
| `NEURAXAI_NUM_CTX` | `4096` | Ollama `num_ctx` context window in tokens |
| `NEURAXAI_REPLY_TOKENS` | `1024` | Tokens reserved from `NUM_CTX` for the model reply |
| `NEURAXAI_MAX_IMPORT_BYTES` | `52428800` (50 MiB) | Maximum `/memory/import` request size |
| `NEURAXAI_MAX_UPLOAD_BYTES` | `31457280` (30 MiB) | Maximum `/upload` file size |
| `NEURAXAI_MAX_UPLOAD_TEXT_TOKENS` | `1024` | Maximum extracted document tokens injected into `/chat` |
| `NEURAXAI_MAX_ARCHIVE_UNCOMPRESSED_BYTES` | `104857600` (100 MiB) | Maximum uncompressed `.xlsx`/`.docx` archive size |
| `NEURAXAI_MAX_ARCHIVE_ENTRIES` | `10000` | Maximum zip entries allowed in `.xlsx`/`.docx` archives |
| `NEURAXAI_DEBUG` | `False` | Flask debug flag (`1`/`true`/`yes` or `0`/`false`/`no`; Waitress WSGI runs when `False`) |
| `NEURAXAI_PORT` | `5000` | Server port (`1–65535`) on `127.0.0.1` |
| `NEURAXAI_WEB_ENABLED` | `False` | Enable opt-in Stage 10 web search & `web_fetch` tools |
| `NEURAXAI_WEB_FETCH_TIMEOUT` | `10.0` | Positive HTTP timeout in seconds for web tools |
| `NEURAXAI_WEB_MAX_BYTES` | `1048576` | Max bytes (1 MiB) read per fetched web page |
| `NEURAXAI_WEB_MAX_CHARS` | `6000` | Max extracted text characters returned by `web_fetch` |
| `NEURAXAI_DATA_DIR` | `<project root>/data` | Local data directory (resolved relative to project root) |

### Troubleshooting

- **Port `5000` timed out or stale UI:** Check `netstat -ano | findstr :5000` for an old `python.exe` process holding port `5000`, stop the stale PID, restart `app.py`, and hard-refresh (`Ctrl+Shift+R`).
- **`Models unavailable` / `503 Ollama is not reachable`:** Start the Ollama app or `ollama serve` on port `11434`.
- **`Scanned? OCR comes in Stage 16`:** Image-only PDFs contain no selectable text; OCR is not implemented yet.

---

## 8. Usage Documentation

- **Basic Chat & Shortcuts:** Send `"Hello"`, `"What is your name?"`, `"Thank you"`, `"Bye"`, or `"Explain Python in detail"`.
- **Memory Commands (when Memory is ON):**
  - `"My name is Alex Kumar"` / `"What is my name?"` / `"Naa peru enti?"`
  - `"Remember that I know Python and Flask"`, `"My goal is to become an AI Engineer"`, `"What skills do I have?"`, `"Remove cricket from my hobbies"`, `"Show all my saved memories"`.
- **Deterministic Tool Prompts (`core/router.py` & `app.py`):**
  - Calculator: `"Calculate 25% of 15000"` or `"calc (12 + 8) * 3"`
  - Date & Time: `"What is the date?"`, `"What time is it?"`, `"What time is it in London?"`, `"ఈరోజు తేదీ ఏమిటి?"`, `"ఇప్పుడు సమయం ఎంత?"`
  - Units: `"Convert 10 km to miles"` or `"10 km ని miles కి మార్చు"`
  - System & Files: `"Show my laptop RAM"`, `"Show files in approved folder"`, `"Count words in hello world"`
- **Knowledge Base & Cited RAG (Stage 9):**
  - Click **Index to KB** to upload and chunk a `.pdf`, `.xlsx`, `.docx`, `.csv`, or `.txt` document into the local SQLite Knowledge Base (`kb_documents` / `kb_chunks`).
  - Enable **Use KB** next to the message box to inject top retrieved excerpts with `[Source: filename, chunk #]` citations into `/chat` (falls back to FTS5 keyword search if `nomic-embed-text` is not pulled).

---

## 9. API Documentation (`app.py`)

All endpoints bind to `127.0.0.1` and have no authentication (single-user local mode).

| Endpoint | Method | Request / Parameters | Response & Error Behavior |
|---|---|---|---|
| `/` | `GET` | — | Renders `web/templates/index.html` (`200`) |
| `/chat` | `POST` | JSON: `{message, memory?, session_id?, model?, upload?, use_kb?}` | Plain-text stream (`200`); `400`/`404`/`413` JSON on invalid input; `503` JSON if Ollama fails before first token |
| `/models` | `GET` | — | `200 {models: [...]}` or `503 {error}` |
| `/system` | `GET` | — | `200 {hardware, models, model_error?}` |
| `/health` | `GET` | `?model=<tag>` | `200` if reachable & installed, `503` otherwise |
| `/stats` | `GET` | — | `200 {models: [...]}` (median latencies; no message text) |
| `/audit` | `GET` | — | `200 {records: [...]}` from `data/audit.jsonl` |
| `/sessions` | `GET`, `POST` | — | List sessions (`200`) or create new session (`201`) |
| `/sessions/<id>` | `DELETE` | `id: int` | `204` on delete; `409` for default session `1`; `404` if missing |
| `/sessions/<id>/messages` | `GET` | `id: int` | `200 {messages}` or `404` |
| `/memory/export` | `GET` | — | `200` JSON attachment `neuraxai-memory.json` |
| `/memory/import` | `POST` | JSON: `{backup, mode: preview\|merge\|replace}` | `200` preview/restore counts; `400` on invalid backup or mode |
| `/search` | `GET` | `?q=<query>` | `200 {results: [...]}`; `400` if `q` invalid |
| `/facts` | `GET`, `PUT`, `DELETE` | JSON `{category, value, previous_value?}` | `200 {facts}`; `400`/`404`/`409` on validation or conflict |
| `/memory` | `DELETE` | — | `204` after clearing sessions, facts, FTS index, and legacy files |
| `/suggestions` | `POST` | JSON `{memory, message, reply}` | `200 {suggestions: [...]}` |
| `/suggestions/approve` | `POST` | JSON `{memory, category, value}` | `201 {facts}` or `400`/`409` |
| `/uploads` | `GET` | — | `200 {uploads: [...]}` |
| `/upload` | `POST` | Multipart `file` | `201 {name}` (unique suffix on collision) or `400` |
| `/uploads/<filename>` | `DELETE` | `filename` path | `204` or `400`/`404` |
| `/pdf-tables` | `POST` | JSON `{upload, create_chat?, memory?}` | `200 {filename, tables, session_id?}` or no-tables message; `400`/`404`/`500` |
| `/outputs` | `GET` | — | `200 {outputs: [...]}` |
| `/outputs/<filename>` | `GET`, `DELETE` | `filename` path | `200` attachment download / `204` delete; `400`/`404` |
| `/clean` | `POST` | JSON `{upload, columns?, create_chat?, memory?}` | `200 {filename, report, session_id?}`; `400`/`404` |
| `/kb/documents` | `GET`, `POST` | POST JSON `{upload}` | List indexed KB docs (`200`) or index uploaded file (`201`); `400`/`404` |
| `/kb/documents/<id>` | `DELETE` | `id: int` | `204` on delete + FTS5/WAL cleanup; `404` if missing |
| `/kb/query` | `POST` | JSON `{query, limit?}` (`1..20`) | `200 {results: [...]}` hybrid/FTS5 ranked chunks; `400` on invalid input |
| `/web/search` | `POST` | JSON `{query, limit?}` (`1..10`) | `200 {query, results: [...]}` when `NEURAXAI_WEB_ENABLED=true`; `403` when disabled; `400`/`502` on error |
| `/voice/status`, `/voice/transcribe`, `/voice/speak` | `GET`, `POST` | Audio multipart / JSON `{text, language?}` | Voice capabilities (`200`), or `503` when offline STT/TTS binary is unconfigured |
| `/safety/status`, `/safety/emergency-stop`, `/safety/resume`, `/safety/journal` | `GET`, `POST` | Optional JSON `{reason?}` | Kill-switch activation/reset, status, and undo journal entries |
| `/workflows`, `/workflows/<id>/run`, `/workflows/<id>/abort` | `GET`, `POST` | JSON `{goal, steps, max_steps?}` | Create, execute (with `T2` pause/resume), list, or abort workflows |
| `/mcp/servers`, `/mcp/call` | `GET`, `POST` | JSON `{server, tool, arguments?, approved?}` | List allowlisted MCP servers or invoke a gated stdio MCP tool |
| `/invoice/extract`, `/batch/process` | `POST` | JSON `{upload}` / `{uploads, action}` | Extract structured invoice XLSX or run bounded batch jobs (`<= 20` files) |
| `/hybrid/status`, `/hybrid/chat` | `GET`, `POST` | JSON `{message, consent: true, model?}` | Cloud hybrid status (masked key) and consent-gated cloud chat (`403` without consent) |

---

## 10. Security and Privacy

- **Local Binding & Exposure:** `app.py` binds exclusively to `127.0.0.1` with `DEBUG=False` by default. There is **no authentication, CSRF protection, or TLS**; do not expose the app to a LAN or public network without adding auth, CSRF, tenant isolation, and a production WSGI + TLS proxy.
- **Memory Privacy:** `memory: false` prevents reading stored facts/history and prevents writing turns or summaries. SQLite uses `PRAGMA journal_mode = WAL`, `PRAGMA busy_timeout = 5000`, `PRAGMA secure_delete = ON`, FTS5 index optimization, and `PRAGMA wal_checkpoint(TRUNCATE)` on deletion/wipe so deleted text does not linger in `-wal` files, though the database file itself is **not encrypted**.
- **Backup & Recovery:** `core/db.py` provides WAL-safe `backup_database()` and `restore_database()` helpers with `PRAGMA integrity_check` validation, complementing JSON export/import in `core/backup.py`.
- **Prompt Injection & Frontend Safety:** Uploaded file text and tool outputs are injected as labelled untrusted blocks (`core/prompt.py`), and `web/static/app.js` renders model output using DOM `textContent` rather than `innerHTML`.
- **Upload & Archive Controls:** `core/files.py` and `safety/paths.py` reject path traversal (`..`), UNC paths, symlinks outside `data/uploads/` or `data/outputs/`, and unsupported extensions. Upload bodies are capped at `MAX_UPLOAD_BYTES` (30 MiB), and `.xlsx`/`.docx` archives are checked against `MAX_ARCHIVE_UNCOMPRESSED_BYTES` (100 MiB) and `MAX_ARCHIVE_ENTRIES` (10,000) before parsing.
- **Tool Safety:** `safety/policy.py`, `safety/approval.py`, and `safety/audit.py` enforce `T0`–`T3` tiers, single-use expiring `T2` approvals, execution timeouts, per-turn call caps, and append-only `data/audit.jsonl` records.
- **Important Caveat:** Local execution alone does not guarantee complete security. Prompt injection can still influence model phrasing within untrusted context, and local files remain accessible to the OS user account.

---

## 11. Known Limitations

- **Model & Language Quality:** Small local models (`phi3:mini`, `qwen3.5:4b`, `qwen2.5-coder:3b`) can hallucinate or miss formatting rules; Telugu and Roman Telugu quality varies significantly by model.
- **Hardware Performance:** CPU-only systems (e.g., 8 cores, 11.8 GB RAM) experience slower token generation and higher latency on larger models.
- **Context & Extraction Caps:** Uploaded documents are truncated to `MAX_UPLOAD_TEXT_TOKENS` (default `1024`) when sent to `/chat`, so large files are not read in full.
- **PDF & OCR Limits:** `pdfplumber` uses default table extraction and may miss borderless or complex multi-column invoice layouts; scanned/image-only PDFs are rejected (`OCR comes in Stage 16`).
- **Concurrency & Serving:** `app.py` serves via Waitress WSGI (`threads=8`) by default with a pre-flight port-conflict check, and SQLite in WAL mode permits one writer at a time (mitigated by `busy_timeout = 5000` and `_WRITE_LOCK`).
- **Storage Lifecycle:** `data/uploads/` and `data/outputs/` do not auto-expire; users must delete unneeded files manually.

---

## 12. Automated Tests

Run the lint, security, and full regression checks from the repository root:

```powershell
.\.venv\Scripts\python.exe -m ruff check app.py desktop.py core engines safety tools eval tests
.\.venv\Scripts\python.exe -m bandit -r app.py desktop.py core engines safety tools eval -q
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

GitHub Actions (`.github/workflows/ci.yml`) runs Ruff, Bandit, and the `unittest` suite on `ubuntu-latest` and `windows-latest` with Python `3.10` and `3.12`.

---

## 13. Credits and Licensing

Application development: M. Dhanush, with AI-assisted development and review support. Pre-trained models are provided via Ollama; review third-party model and package licenses before redistribution. No repository `LICENSE` file has been selected yet.
