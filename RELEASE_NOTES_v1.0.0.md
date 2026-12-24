# NeuraXAi v1.0.0 Release Notes

> **Status:** Release Candidate prepared on `stage20-production-v1`. Tag `v1.0.0` is created and published only upon explicit maintainer approval.

## Highlights
- **Complete 20-Stage Local-First AI Assistant:** Evolved from `v0.3.0` to a full-featured local-first Python/Flask/Waitress/SQLite/Ollama assistant with browser and desktop shell (`desktop.py`).
- **Local RAG & Opt-In Web Intelligence:** Hybrid SQLite FTS5 + Ollama embedding Knowledge Base (`v0.9.0`) and SSRF-protected DuckDuckGo search & page fetcher (`v0.10.0`).
- **Voice, Safety Hardening & Windows Automation (Stages 11–13):** Push-to-talk English/Telugu voice input & TTS toggle, emergency stop kill-switch, dry-run mode, undo journal, secret redaction, and allowlisted `T2`-approved Windows tools.
- **Agent Workflows, MCP, OCR/Batch, Hybrid Cloud & Optimization (Stages 14–19):** SQLite-backed multi-step workflows, stdio MCP client adapter, Tesseract OCR/invoice-to-XLSX/batch processing, consent-gated `CloudEngine`, p95 metrics, and synthetic benchmark runner.
- **Production Hardening (Stage 20):** Waitress WSGI (`threads=8`), `X-Request-ID` structured logging, SQLite WAL hot backup & fresh-restore verification, and Ruff + Bandit CI gates.

## Upgrade & Rollback Notes
- **Database Migrations:** Existing SQLite databases (`v1`–`v5`) migrate automatically to schema `v6` (`workflows` table) on startup. Back up `data/` before upgrading (`POST /memory/export` or `core.db.backup_database()`).
- **Safe Defaults:** `NEURAXAI_WEB_ENABLED`, `NEURAXAI_AUTOMATION_ENABLED`, `NEURAXAI_MCP_ENABLED`, `NEURAXAI_CLOUD_ENABLED`, and `NEURAXAI_DEBUG` all default to `False`; the server binds exclusively to `127.0.0.1`.
- **Rollback:** Stop the app, check out the previous release tag (`v0.10.0`), and restore the pre-upgrade `data/` backup if schema rollback is required.
