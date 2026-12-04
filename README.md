# NeuraXAi — Personal Local AI Assistant

**Developer:** M. Dhanush  
**Domain:** Artificial Intelligence / Generative AI / Software Engineering  
**Existing baseline:** v0.3.0 | **Current development:** post-v0.4 work on `main` (target-device acceptance pending)  
**Target release:** v1.0.0

## Table of contents

- [Project overview](#project-overview)
- [Objectives](#objectives)
- [Technology stack](#technology-stack)
- [Development process](#development-process)
- [Version history](#version-history)
- [Architecture and flowcharts](#architecture-and-flowcharts)
- [Project structure](#project-structure)
- [Installation and setup](#installation-and-setup)
- [Upgrade from v0.3.0](#upgrade-from-v030)
- [Usage and testing](#usage-and-testing)
- [Memory and API](#memory-and-api)
- [Known limitations](#known-limitations)
- [Development roadmap](#development-roadmap)
- [Security and troubleshooting](#security-and-troubleshooting)

## Project overview

NeuraXAi is a personal, local-first AI assistant built with Python, Flask, HTML, CSS, JavaScript and Ollama. It integrates Microsoft's pre-trained Phi-3 Mini language model to generate conversational responses on the user's computer. Once the dependencies and model are installed, basic conversations do not require a cloud AI API or internet access.

The application combines a web chat interface, HTTP response streaming, language detection, system prompts and local SQLite-backed memory. It supports separate chat sessions, search, backup/restore, rolling summaries and approval-only memory suggestions. The long-term goal is to evolve this conversational assistant into a permission-controlled AI agent capable of using tools, processing documents and executing productivity workflows.

NeuraXAi is an application built around an existing model, not a newly trained foundation model. Development includes AI-assisted coding, integration, debugging and testing.

## Objectives

- Provide a customizable local AI assistant with English and Telugu support.
- Keep personal memory on the local computer and provide control over its use.
- Reduce dependence on paid cloud AI APIs for basic conversations.
- Learn practical software engineering, backend/frontend integration and AI application development.
- Eventually support document processing, coding, personal productivity and freelance workflows with human verification.

## Technology stack

| Component | Technology | Purpose |
|---|---|---|
| Language | Python | Backend and application logic |
| Web framework | Flask | HTTP routes and streaming responses |
| Frontend | HTML, CSS, JavaScript | Chat interface and interaction |
| Local runtime | Ollama | Run pre-trained models locally |
| Default model | `phi3:mini` | Natural language generation |
| HTTP client | Requests | Communicate with Ollama |
| Storage | SQLite (`sqlite3`) | Local facts, chat sessions, search index and summaries; imports legacy JSON once |
| Testing | Python unittest | Backend regression tests in v0.4.0 |
| IDE | Visual Studio Code | Development and debugging |

## Development process

1. Define the requirements for a personal local assistant.
2. Set up Python, VS Code and Ollama.
3. Download and run Phi-3 Mini; integrate its local HTTP API using Python.
4. Create conversational logic and system instructions for the NeuraXAi identity.
5. Implement local personal facts and conversation history, later migrated from JSON to SQLite.
6. Add English/Telugu language detection and response formatting instructions.
7. Build the Flask backend and browser-based chat interface.
8. Stream model output to the browser; add scrolling, stop and code-copy controls.
9. Review the v0.3.0 source and identify privacy, reliability and usability defects.
10. Prepare the v0.4.0 stability update with modular language/intent logic and regression tests.
11. Validate the update on the target laptop before declaring it stable.
12. Add sessions, search, backup/restore, summaries and approval-only suggested memories; continue with model evaluation, tools, retrieval and automation in later releases.

## Version history

The v0.1.0 and v0.2.0 entries are reconstructed development milestones based on the earlier project progression, not verified historical Git tags or release snapshots. The exact feature introduction dates are unavailable. v0.3.0 is the supplied baseline source. The v0.4.0 milestone has automated CI coverage, while target-device acceptance and its historical release tag remain pending; current `main` also contains later Stage 5 work.

### v0.1.0 — Foundation and local AI (reconstructed)

- Python project setup and basic command-line conversation workflow.
- Ollama installation and local model integration.
- Basic user input and generated responses.
- Initial application structure and assistant behavior.

### v0.2.0 — Memory and conversational behavior (reconstructed)

- Early personal information storage and retrieval.
- Conversation memory and greeting shortcuts.
- Early English/Telugu response handling and prompt customization.
- Improvements to conversational behavior before the web-based baseline.

### v0.3.0 — Web-based local assistant (existing baseline)

- Flask `/` and `/chat` routes; HTML/CSS/JavaScript chat interface.
- Ollama `/api/generate` integration with Phi-3 Mini and streaming.
- JSON facts and recent conversation history; name capture and retrieval.
- Telugu Unicode detection; English as the default.
- Hi/hello/hey shortcuts and custom system prompt.
- Bullet/paragraph instructions and a default three-line response limit.
- Auto-growing input, automatic scrolling, stop button, basic code formatting and copy.
- Partial memory control: backend accepts a memory flag, but the original UI has no toggle and the name lookup bypasses the flag.

### v0.4.0 — Intelligence and stability (implemented; target-device acceptance pending)

| Area | Change from v0.3.0 |
|---|---|
| Memory privacy | Name and history retrieval and saving respect the per-request memory flag; UI checkbox added |
| Name extraction | Explicit name phrases support multi-word names; generic `I am` no longer triggers storage |
| Storage | Project-relative absolute path, structure validation, process-local lock and atomic file replacement |
| Language | Separate `language.py`; Telugu Unicode and keyword-based Roman Telugu detection |
| Intent | Separate `intent.py`; greetings, thanks, farewell, identity and time-of-day greetings |
| Prompts | More flexible detail and formatting instructions; uncertainty guidance |
| Ollama | Configurable model, HTTP status checks, connect/read timeouts and stream error detection |
| Backend | JSON input validation, request size limit, local binding and debug disabled |
| Frontend | Safer DOM text rendering, fenced code copy, improved stop state and error display |
| Tests | Five unittest cases covering homepage, memory-off lookup, name extraction, invalid input and mocked streaming |
| Dependencies | Flask and Requests version ranges; README and gitignore included |

GitHub Actions runs the automated suite on Ubuntu and Windows with Python 3.10 and 3.12. Live Ollama behavior, browser interaction and the target-device acceptance checklist still require manual validation.

### Feature comparison

| Feature | v0.3.0 | v0.4.0 source |
|---|---|---|
| Local chat and streaming | Implemented | Retained |
| Name memory | Partial | Improved |
| Memory toggle | Backend flag only | UI and backend |
| Roman Telugu | Not supported | Heuristic support |
| Greetings and identity | Basic | Expanded shortcuts |
| Error handling | Limited | Improved |
| Code rendering | Basic HTML formatter | Safe text and fenced code rendering |
| General Markdown rendering | Basic formatting | Plain text outside code fences |
| Automated tests | Not supplied | Five tests supplied |
| PDF/Excel, RAG, web search, voice, agents | Not implemented | Planned |

## Architecture and flowcharts

### System architecture

```mermaid
flowchart TD
    U[User] --> UI[Browser: HTML CSS JavaScript]
    UI -->|POST /chat JSON| B[Flask backend]
    B --> L[Language detection]
    L --> I[Intent and shortcut detection]
    I --> D{Direct response available?}
    D -->|Yes| R[Response]
    D -->|No| P[Build prompt]
    M[(Local JSON memory)] -->|If memory enabled| P
    S[System prompt] --> P
    P --> C[Python LLM integration]
    C --> O[Ollama local HTTP API]
    O --> A[Phi-3 Mini]
    A -->|Generated chunks| R
    R -->|HTTP text streaming| UI
    R -->|Completed turn if enabled| M
```

### Request lifecycle (v0.4.0)

```mermaid
flowchart TD
    A[Receive user message] --> B{Valid input?}
    B -->|No| X[Return HTTP 400]
    B -->|Yes| C[Detect language and intent]
    C --> D{Name command or shortcut?}
    D -->|Yes| E[Resolve direct reply; respect memory flag]
    D -->|No| F{Memory enabled?}
    F -->|Yes| G[Read recent history and saved name]
    F -->|No| H[Build prompt without stored memory]
    G --> H2[Build prompt with memory]
    H --> I[Call Ollama]
    H2 --> I
    I --> J[Stream generated text]
    E --> J2[Return direct text]
    J --> K{Completed and memory enabled?}
    J2 --> K
    K -->|Yes| L[Save turn and optional name]
    K -->|No| M[Finish without saving]
    L --> M
```

For example, when the user asks `Explain Python in bullet points`, JavaScript sends the message to Flask. The backend detects the language, checks for shortcuts, retrieves recent memory if enabled, and builds a prompt. Ollama generates text, Flask streams it to the browser, and the completed turn is saved if memory is enabled.

## Project structure

```text
NeuraXAi/
├── app.py
├── requirements.txt
├── README.md
├── core/
│   ├── backup.py             # JSON backup preview, merge and replace
│   ├── chat.py               # streamed reply persistence
│   ├── config.py             # environment-backed settings
│   ├── db.py                 # SQLite schema and legacy JSON migration
│   ├── facts.py              # structured facts and suggested-fact validation
│   ├── llm.py                # Ollama chat client
│   ├── memory.py             # sessions, messages, facts and search
│   ├── prompt.py             # role-tagged prompt construction
│   └── summary.py            # rolling session summaries
├── data/
│   └── neuraxai.db           # local runtime data; not distributed
├── web/
│   ├── static/
│   │   ├── app.js
│   │   └── style.css
│   └── templates/
│       └── index.html
├── tests/
│   └── test_*.py             # backend and static frontend contracts
└── tasks/
    └── todo.md               # planned work; reviewer-maintained
```

| File | Responsibility |
|---|---|
| `app.py` | Flask routes, request validation, orchestration and streaming |
| `core/llm.py` | Ollama API client |
| `core/memory.py` | SQLite-backed sessions, messages, facts and search |
| `core/db.py` | Schema initialization, migrations and legacy JSON backup |
| `core/backup.py` | Preview, export and import local backups |
| `core/summary.py` | Rolling summaries for long sessions |
| `core/prompt.py` | Assistant identity, facts and role-tagged context |
| `core/language.py` | Language detection |
| `core/intent.py` | Name extraction and deterministic replies |
| `web/templates/index.html` | Chat page and controls |
| `web/static/app.js` | HTTP requests, rendering, scrolling, stop and copy |
| `web/static/style.css` | Visual layout |
| `tests/` | Route, migration, storage, prompt, streaming, session, search, backup and summary tests |

Python generates `__pycache__` automatically; do not edit or commit it.

## Installation and setup

### Prerequisites

- Python 3.10+ for the updated project (3.12 recommended).
- Ollama installed from <https://ollama.com/>.
- Sufficient RAM and disk space for the local model; performance depends on hardware.
- Internet access for initial downloads.

### 1. Open the project folder

In VS Code, select **File → Open Folder**, then open the extracted project directory. Open the integrated terminal.

```powershell
python --version
ollama --version
```

### 2. Create a virtual environment (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If activation is blocked, use the environment's interpreter directly rather than changing system security policy:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

For Windows Command Prompt, activate with `.venv\Scripts\activate.bat`. For Linux/macOS, use `python3 -m venv .venv` followed by `source .venv/bin/activate`.

### 3. Download and verify the model

```bash
ollama pull phi3:mini
ollama list
ollama run phi3:mini
```

Enter a test prompt, then type `/bye` to exit the interactive model session. If the Ollama service is not already running, start it in a separate terminal:

```bash
ollama serve
```

Do not start a second server if Ollama is already listening on port 11434.

### 4. Run NeuraXAi

```bash
python app.py
```

Open <http://127.0.0.1:5000> in a browser. Keep the Flask terminal and Ollama service running. Press `Ctrl+C` in the Flask terminal to stop the application.

### 5. Optional model and runtime configuration

Set environment variables before starting Flask. NeuraXAi reads them at startup and logs a warning when an invalid value falls back to its default.
NeuraXAi asks Ollama to skip the thinking step so thinking models such as qwen3.5 answer directly.

| Variable | Default | Meaning |
|---|---|---|
| `NEURAXAI_MODEL` | `phi3:mini` | Installed Ollama model tag |
| `NEURAXAI_OLLAMA_URL` | `http://localhost:11434` | Base URL for Ollama |
| `NEURAXAI_CONNECT_TIMEOUT` | `3.0` | Positive connection timeout in seconds, used starting in Task 6 |
| `NEURAXAI_READ_TIMEOUT` | `120.0` | Positive read timeout in seconds, used starting in Task 6 |
| `NEURAXAI_TEMPERATURE` | `0.7` | Sampling temperature from 0 to 2 inclusive |
| `NEURAXAI_MAX_MESSAGE_CHARS` | `4000` | Positive message length limit in characters, used starting in Task 7 |
| `NEURAXAI_DEBUG` | `False` | Flask debug flag, used starting in Task 7. Accepts `1`, `true`, or `yes` for ON and `0`, `false`, or `no` for OFF |
| `NEURAXAI_NUM_CTX` | `4096` | Ollama context window in tokens, sent as `num_ctx`. `phi3:mini` is a 4k model; raise it for larger-context models if RAM allows |
| `NEURAXAI_REPLY_TOKENS` | `1024` | Tokens of the window kept free for the reply. Chat history fills the rest, by an estimate that never undercounts (Telugu script counts about 3 tokens per character) |
| `NEURAXAI_DATA_DIR` | `<project root>/data` | Directory for memory storage. Relative paths resolve against the project root |

```powershell
$env:NEURAXAI_MODEL = "qwen3.5:4b"; python app.py
```

## Upgrade from v0.3.0

1. Stop the old Flask application.
2. Back up the entire existing `Local_AI_Agent` folder, including `data/memory.json`.
3. Extract the v0.4.0 ZIP into a separate directory.
4. Copy the existing `data/memory.json` into the new project's `data/` folder before starting it. The first time the app uses memory, it imports the file into `data/neuraxai.db` and keeps the original as `data/memory.json.bak`.
5. Open the new project in VS Code and install its dependencies using a virtual environment.
6. Verify Ollama and the model, run the automated tests, then start Flask.
7. Complete the manual test checklist before switching permanently to the new version.

## Usage and testing

### Example prompts

| Prompt | Expected behavior in v0.4.0 |
|---|---|
| `Hello` | Direct greeting |
| `What is your name?` | NeuraXAi identity |
| `My name is Alex Kumar` | Store full name if memory is on |
| `What is my name?` | Retrieve saved name if enabled |
| `I am a student` | Must not overwrite the saved name |
| `Naa peru enti?` | Retrieve name using Roman Telugu shortcut |
| `Python ante enti?` | Request Telugu response; model quality may vary |
| `తెలుగులో AI గురించి చెప్పు` | Request Telugu response |
| `Explain Python in detail` | Request detailed model response |
| `Write Python hello world code` | Generate code; copy control if fenced |
| `Thank you` / `Bye` / `Good night` | Direct conversational response |

### Automated tests

```bash
python -m unittest discover -s tests -v
```

The automated unittest suite covers Flask routes, SQLite migration/storage, sessions, search, backup/import, prompt construction, summaries and mocked Ollama streaming. GitHub Actions runs it on Ubuntu and Windows with Python 3.10 and 3.12. It does not replace real Ollama or browser acceptance testing.

### Manual acceptance checklist

- [ ] Homepage loads and sends messages.
- [ ] Real Ollama response streams successfully.
- [ ] Full name persists across application restart.
- [ ] Memory OFF prevents name lookup, history retrieval and new writes.
- [ ] Memory ON restores access to previously saved data.
- [ ] English, Telugu and Roman Telugu examples behave acceptably.
- [ ] Stop button cancels browser generation and allows a subsequent request.
- [ ] Code copy works; HTML-like model output is displayed safely.
- [ ] Ollama offline and invalid model errors are visible.
- [ ] Existing memory survives the upgrade.
- [ ] Automated tests pass on the target environment.

### v0.5.0 / v0.6.0 release checks

The Stage 5 and Stage 6 implementation is on `main`, but a release tag must
wait for these target-laptop checks. They use real local data and Ollama, so
the automated suite cannot replace them.

- [ ] Upgrade a copy of a v0.4.0 `data/memory.json`; confirm that
  `data/memory.json.bak` exists after the first start.
- [ ] Create two chats, switch between them, search both, edit a fact, then
  export, wipe and import the backup. Confirm that sessions, facts and
  messages return while wipe-all leaves no readable data before the import.
- [ ] Restart the app and confirm that the selected chat, saved facts and
  memory switch still behave as expected.
- [ ] Select two installed models from the Model dropdown, send one request
  with each, then reload the page and confirm that the selection persists.
- [ ] Check `http://127.0.0.1:5000/health` for the selected model and
  `http://127.0.0.1:5000/stats` after several requests. No message text must
  appear in the stats response.
- [ ] Test a missing primary model with a configured fallback; confirm the UI
  names the fallback model and that an already-started reply is never replaced.
- [ ] Confirm the committed evaluation baselines: qwen3.5:4b scores 90% with
  routing both OFF and ON; routing ON is slower, so it remains opt-in.

## Memory and API

Memory uses a local SQLite database (`data/neuraxai.db`) for facts, sessions, messages, search and summaries. On first use, a legacy `data/memory.json` is imported once and retained as `data/memory.json.bak`. The JSON below is the legacy import format:

```json
{
  "facts": {"user_name": "Alex Kumar"},
  "history": [
    {"role": "user", "content": "Hello"},
    {"role": "assistant", "content": "Hello! How can I help you?"}
  ]
}
```

The backend includes up to ten recent valid history entries from the selected chat session in its prompt, along with the saved name. Create and switch chats from the sidebar; the selected session is restored after a page reload. Deleting a chat removes only that chat's messages, not saved facts. This is not semantic retrieval or model training. Memory OFF applies to the submitted request and does not delete existing memory. The checkbox defaults to ON when the page reloads. The database is not encrypted.

| Endpoint | Method | Purpose |
|---|---|---|
| `/` | GET | Render chat page |
| `/chat` | POST | Accept JSON message, memory flag and `session_id`; stream plain text |
| `/sessions` | GET / POST | List chat sessions or create a new chat |
| `/sessions/<id>/messages` | GET | Load one session's messages |
| `/sessions/<id>` | DELETE | Delete one session and its messages |
| `/search?q=<query>` | GET | Search saved messages |
| `/facts` | GET / PUT / DELETE | List, edit or delete structured facts |
| `/memory` | DELETE | Clear local sessions and facts |
| `/memory/export` | GET | Download a local backup |
| `/memory/import` | POST | Preview, merge or replace from a backup |
| `/suggestions` | POST | Generate approval-only fact suggestions when memory is enabled |
| `/suggestions/approve` | POST | Save one approved suggested fact |
| `/models` | GET | List installed models with registry options |
| `/health` | GET | Check Ollama reachability and a selected/default model |
| `/system` | GET | Show local hardware and model-fit recommendations |
| `/stats` | GET | Return privacy-safe per-model performance medians |
| `http://127.0.0.1:11434/api/chat` | POST | Local Ollama chat generation |

Test the Flask endpoint in a separate PowerShell terminal while the app is running:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:5000/chat -Method Post -ContentType 'application/json' -Body '{"message":"Hello","memory":false}'
```

Linux/macOS example:

```bash
curl -N http://127.0.0.1:5000/chat -H 'Content-Type: application/json' -d '{"message":"Hello","memory":false}'
```

## Known limitations

- Phi-3 Mini can generate inaccurate answers and may not follow every language or formatting instruction.
- Roman Telugu detection is keyword-based, not a trained language classifier. Name extraction is heuristic and may misinterpret ambiguous phrases.
- Browser Stop aborts the fetch; immediate cancellation of model computation is not guaranteed.
- General Markdown rendering outside fenced code blocks is not implemented in the update.
- SQLite history grows over time; sessions, search and rolling summaries exist, but semantic retrieval and multi-user isolation do not.
- File locking is process-local; the storage design is intended for a single local application process.
- No live web search, document upload, PDF/Excel tools, voice, tool execution or autonomous planning is implemented yet.
- No authentication or production deployment configuration is supplied. Keep the service on localhost.

## Development roadmap

The following stages and version numbers are proposed planning milestones, not commitments or measured completion percentages.

| Stage | Version | Scope | Status |
|---|---|---|---|
| 1 | v0.1.0 | Foundation | Reconstructed milestone |
| 2 | v0.1–0.2 | Local LLM integration | Implemented in baseline |
| 3 | v0.3.0 | Web UI and basic memory | Baseline implemented |
| 4 | v0.4.0 | Intelligence and stability | Automated CI verified; target-device acceptance and historical tag pending |
| 5 | v0.5.0 | Advanced memory and chat sessions | Implemented on `main`; target-laptop release checks and tag pending |
| 6 | v0.6.0 | Multi-model AI engine, evaluation and routing | Implemented on `main`; target-laptop release checks and tag pending |
| 7 | v0.7.0 | Document intelligence and RAG | Planned |
| 8 | v0.8.0 | Live web search and optional cloud models | Planned |
| 9 | v0.9.0 | Coding and freelance productivity | Planned |
| 10 | v0.10.0 | Voice and approved desktop actions | Planned |
| 11 | v0.11.0 | Agent planning and automation | Planned |
| 12 | v1.0.0 | Security, testing, optimization and packaging | Planned |

### Twenty major improvement workstreams

| # | Improvement | Status |
|---|---|---|
| 1 | Bug fixes and error handling | Initial update prepared |
| 2 | Advanced language detection | Initial heuristic prepared |
| 3 | Intent detection | Initial shortcuts prepared |
| 4 | Dynamic response instructions | Initial update prepared |
| 5 | Editable personal facts and profiles | Planned |
| 6 | SQLite, chat sessions, search and backup | Implemented on `main` |
| 7 | Rolling summaries and approval-only suggested memories | Implemented on `main`; semantic memory remains planned |
| 8 | Tool calling and permission registry | Planned |
| 9 | PDF, CSV and Excel processing | Planned |
| 10 | Document upload and analysis | Planned |
| 11 | Retrieval-augmented generation (RAG) | Planned |
| 12 | Live internet search | Planned |
| 13 | Optional hybrid local/cloud AI | Planned |
| 14 | Coding and debugging assistant | Planned |
| 15 | Invoice extraction and freelance workflows | Planned |
| 16 | Speech recognition and synthesis | Planned |
| 17 | Approved desktop actions | Planned |
| 18 | Multi-step planning | Planned |
| 19 | Scheduled automation and human approval | Planned |
| 20 | Production hardening and packaging | Planned |

### Proposed future agent architecture

```mermaid
flowchart TD
    U[User text or voice] --> UI[Web or desktop interface]
    UI --> B[Backend API]
    B --> A[Agent orchestrator]
    A --> P[Intent and task planner]
    P --> M[(SQLite and semantic memory)]
    P --> L[Local or optional cloud model]
    P --> T[Tool registry]
    T --> G{Permission and approval checks}
    G -->|Approved| E[Execute tools: files search coding automation]
    G -->|Denied| R[Explain or request approval]
    E --> V[Validate results]
    M --> V
    L --> V
    R --> V
    V --> UI
```

The immediate priority is to validate v0.4.0. Then develop advanced memory before adding tools. Freelance use should begin only after relevant file-processing features are implemented, tested against representative inputs, and reviewed for accuracy and client data privacy.

## Security and troubleshooting

| Problem | Action |
|---|---|
| `ModuleNotFoundError: flask` | Activate the correct virtual environment and run `python -m pip install -r requirements.txt` |
| Ollama connection refused | Chat displays `Ollama is not reachable at <configured URL>. Start Ollama and try again.` Start the Ollama application or run `ollama serve`, then resend the message. |
| Model not found | Run `ollama list` and `ollama pull phi3:mini` |
| Port 5000 already in use | Stop the previous Flask process before starting the new one |
| Invalid memory file | Back up the file and restore valid JSON; do not silently erase history |
| Slow responses | Check available RAM, CPU/GPU load and model size |
| Browser displays old assets | Refresh the page or use Ctrl+F5 |

Keep `data/` (including the database, journals, and legacy memory backups), credentials, `.venv/` and `__pycache__/` out of Git. Do not expose Flask or Ollama to the public internet without appropriate authentication and deployment security. Review AI-generated outputs before relying on them. Do not give future tools unrestricted filesystem or shell access.

### Optional Git workflow

After reviewing `.gitignore` and confirming no private data will be committed:

```bash
git init
git status --short
git add .
git diff --cached --stat
git commit -m "Document NeuraXAi v0.4.0 stability update"
```

Create a release tag only after validating the release. Do not fabricate historical tags for reconstructed milestones.

## Final project goal

NeuraXAi aims to become a reliable, customizable personal AI agent that can understand instructions, remember useful information, select approved tools, validate outputs and assist with everyday productivity. The current implementation is a local conversational assistant; autonomous task execution remains a future goal.

## Credits and licensing

NeuraXAi application development: M. Dhanush, with AI-assisted development support. Phi-3 is a Microsoft pre-trained model; Ollama provides the local runtime. Review the respective third-party licenses before redistribution. No project license has been specified yet.
