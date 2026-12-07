# Improvement Progress Tracker — Personal AI Dev OS

**Source of Truth for IMP-01 → IMP-08**  
**Last Updated:** 2026-12-06  
**Baseline Commit:** `53ac82d` (`feat/auth-passkeys-workspace`)  

---

## Phase Status Overview

| Phase | Name | Status | Verification Summary | Target Scope |
| :--- | :--- | :---: | :--- | :--- |
| **IMP-01** | Complete Repository Audit & Baseline Stabilization | **COMPLETED** | 224/224 backend tests passing, frontend `tsc` & offline `next build` passing, extension `tsc` passing, 8 audit docs created | Inventory, audits, baseline test/build repairs |
| **IMP-02** | Security Hardening & Access Control | **COMPLETED (AWAITING REVIEW)** | 241/241 backend tests passing (`test_security_imp02.py`, `test_migrations.py`, `test_passkey_auth.py`, `test_rate_limit.py`), `flake8` 0 errors, frontend `tsc` & `next build` passing, extension `tsc` passing, Alembic `0005` round-trip verified + `local_dev.db` upgraded | `SEC-01`–`SEC-16` fixes, Alembic `0001`/`0005` hardening, adversarial security suite |
| **IMP-03** | Database Integrity, Persistence Unification & Migrations | **PENDING** | — | Schema constraints/types, frozen migrations, DB-backed state, backup/restore |
| **IMP-04** | Genuine LLM Integration, RAG Integrity & Provenance | **PENDING** | — | Eliminate silent fallbacks, add provenance metadata, fix RAG/scanner/sync |
| **IMP-05** | Autonomous Agent & Isolated Execution Pipeline | **PENDING** | — | Real LLM agents, plan-driven execution, isolated workspace execution, verified learning |
| **IMP-06** | Trained ML Models: Defect & Vulnerability Prediction | **PENDING** | — | Real datasets, reproducible CPU training, evaluation, explainability, model cards |
| **IMP-07** | Frontend, CLI & VS Code Extension Unification | **PENDING** | — | Remove UI mocks, add frontend/CLI/extension tests, fix CLI auth & extension URLs |
| **IMP-08** | Deployment, Observability, Performance & Final Release | **PENDING** | — | Live stack/Docker verification, CI linting/security scans, final `v2.0.0` sign-off |

---

## IMP-01 Completed Repairs Checklist

- [x] **T1–T6, T8:** Completed full repository inventory, feature matrix, architectural audit, security audit, AI/ML audit, baseline test audit, and hardware capability audit.
- [x] **T7.1:** Fixed `backend/api/files.py` and `backend/services/universal_llm.py` (`allow_fallback=False`) so `/file/fix` rejects missing/unreachable LLM configuration with HTTP 400 instead of returning simulated templates.
- [x] **T7.2:** Fixed `backend/api/router.py` (`sync_repository`) to accept both `SyncRepositoryPayload` objects and legacy string payloads, and isolated `ScannerService.scan_repository` mock in `backend/tests/integration/test_repository_api.py`.
- [x] **T7.3:** Updated `backend/tests/unit/test_migrations.py` to assert current Alembic head `0004_user_biometrics` and verify `user_passkeys`, `user_biometrics`, and `master_passkey_hash`.
- [x] **T7.4:** Removed obsolete `@pytest.mark.xfail` from `test_write_file_dry_run` in `backend/tests/unit/test_dry_run_verification.py` (eliminating `XPASS`) and added default `max_bytes=1_000_000` to `backend/utils/files.py:safe_read_text`.
- [x] **T7.5:** Closed unawaited coroutine in `backend/tests/unit/test_phase5_learning.py` (eliminating `RuntimeWarning`).
- [x] **T7.6:** Fixed `MemoryService(settings)` argument bug in `backend/services/chat_service.py` and `NameError` in `backend/services/phase3_service.py:rollback_checkpoint`.
- [x] **T7.7:** Fixed all 4 TypeScript errors (`project-graph/page.tsx`, `file-tree-view.tsx`, `repository-overview.tsx`), replaced `next/font/google` network dependency in `frontend/app/layout.tsx` + `globals.css`, and parameterized backend rewrite URL in `frontend/next.config.mjs`.
- [x] **T7.8:** Fixed `NameError` for `--json` in `cli/aidev/cli.py` (`execute` and `evolve`).
- [x] **T7.9:** Fixed `scripts/start-backend.ps1` working directory and stabilized `docker/backend.Dockerfile` (`alembic.ini`, no host data baked) and `docker/frontend.Dockerfile` (standalone output, removed missing `public` copy).
- [x] **T7.10:** Added 8 regression tests in `backend/tests/unit/test_baseline_regression.py`.
- [x] **T9:** Authored all 8 audit documents in `docs/improvements/`.

---

## Remaining Open Blockers & Backlog Priorities for IMP-02+

1. **Critical Security (`SEC-01`–`SEC-06`):** Unauthenticated passkey/biometric admin enrollment, refresh tokens accepted as access tokens, unenforced RBAC, path traversal/symlink escapes in tools, approval bypass & non-isolated workspace execution, unrestricted `FormatCodeTool`/shell flags + leaked `os.environ`, writable CTE SQL injection.
2. **Database & State Integrity:** 6 float/int column mismatches, missing indexes/FKs, SQLite FK pragma disabled, `0001_initial_schema.py` using `create_all`, in-memory `v6`/`v7`/`passkeys`/`deployment` singletons.
3. **AI/ML Integrity:** `PlannerAgent` `NameError`, `ToolExecutionRecord` PK collision, post-hoc/hardcoded agent outputs, SHA-256 embedding fallback, ungrounded RAG citations, zero trained ML models (`models/` empty).
4. **Frontend/CLI/Extension/CI:** Unauthenticated CLI `login`, `approve` payload mismatch, extension port `8000`->`3000` & quoting, mocked UI panels (`project-health`, `agent-timeline`, etc.), missing frontend/CLI/extension tests, missing `flake8`/`mypy`/ESLint config, live Docker/Ollama/Postgres verification.
