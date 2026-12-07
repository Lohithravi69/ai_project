# Baseline Test Report — IMP-01

**Date:** 2026-12-06  
**Branch:** `feat/auth-passkeys-workspace`  
**Starting Commit:** `53ac82d`  

---

## 1. Initial Baseline (Before IMP-01 Stabilization)

| Suite / Check | Command | Passed | Failed | Skipped | XFailed | XPassed | Notes |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Backend Pytest** (`backend/tests/`) | `.\.venv-1\Scripts\python.exe -m pytest backend/tests/ -q` | 210 | 5 | 0 | 0 | 1 | 2 warnings (1 PyGithub deprecation, 1 unawaited coroutine `RuntimeWarning`) |
| **Frontend Typecheck** | `cd frontend; npx tsc --noEmit` | — | 4 errors | — | — | — | `project-graph/page.tsx`, `file-tree-view.tsx`, `repository-overview.tsx` |
| **Frontend ESLint** | `cd frontend; npm run lint` | — | Unconfigured | — | — | — | Prompts interactively (`eslint`/`eslint-config-next` not installed) |
| **Frontend Automated Tests** | — | 0 | 0 | 0 | 0 | 0 | **No frontend test suite exists** |
| **CLI Tests** | — | 0 | 0 | 0 | 0 | 0 | **No CLI test suite existed**; `python -m aidev` failed due to stale `C:\ai_project\cli` editable path in `.venv-1` |
| **VS Code Extension** (`extensions/aidex`) | `cd extensions\aidex; npx tsc --noEmit` | Pass | 0 | 0 | 0 | 0 | **No extension runtime test suite exists** |
| **Backend Lint / Typecheck** (`flake8`, `mypy`) | — | — | — | — | — | — | Not installed in `.venv-1` |
| **Docker Build / Compose** | `docker --version` | — | — | — | — | — | `docker` CLI unavailable in sandbox; `frontend.Dockerfile` had broken `COPY /app/public` |

### 1.1 Pre-Existing Failures & XPASS Investigation
1. **`test_fix_requires_ollama_config`** (`backend/tests/integration/test_files_api.py:114-137`): Expected HTTP `400`, returned `200` because `backend/api/files.py` called `UniversalLLMClient.chat()` which silently returned `_generate_deep_reasoning()` template output when `OLLAMA_BASE_URL` was empty.
2. **`TestRepositorySync::test_sync_repository_clones` & `test_sync_repository_not_found`** (`backend/tests/integration/test_repository_api.py:187-216`): Returned HTTP `422` because tests sent bare JSON string `'"ghp_valid_token"'` while `router.py` required `SyncRepositoryPayload` object; `test_sync_repository_clones` also lacked a mock for `ScannerService.scan_repository()` (added in `53ac82d`), causing live network `git clone` attempts and returning `scan_status == "scanned"` instead of `"synced"`.
3. **`test_migrations_upgrade_head` & `test_migrations_idempotent`** (`backend/tests/unit/test_migrations.py:52-60`): Asserted Alembic head `0002_users_and_encryption`, while actual head was `0004_user_biometrics`.
4. **Unexpected Pass (`XPASS`) — `test_write_file_dry_run`** (`backend/tests/unit/test_dry_run_verification.py:71-78`): Marked `@pytest.mark.xfail` for a missing `max_bytes` arg in `WriteFileTool.dry_run()`, which had already been fixed at `backend/tool_registry/tools.py:253`.

---

## 2. Post-Stabilization Verification (After IMP-01 Repairs)

| Suite / Check | Command | Passed | Failed | Skipped | XFailed | XPassed | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Backend Pytest (Unit + Integration + Regression)** | `.\.venv-1\Scripts\python.exe -m pytest backend/tests/ -q` | **224** | **0** | **0** | **0** | **0** | **PASS** (70.70s; 1 PyGithub deprecation warning) |
| **Frontend TypeScript** | `cd frontend; npx tsc --noEmit` | Pass | 0 | — | — | — | **PASS** |
| **Frontend Production Build (Offline)** | `cd frontend; npm run build` | Pass (39 routes) | 0 | — | — | — | **PASS** |
| **VS Code Extension TypeScript** | `cd extensions\aidex; npx tsc --noEmit` | Pass | 0 | — | — | — | **PASS** |
| **Backend App Import** | `.\.venv-1\Scripts\python.exe -c "from backend.main import app; ..."` | Pass (`119` routes) | 0 | — | — | — | **PASS** |
| **CLI Execution** | `$env:PYTHONPATH='cli'; .\.venv-1\Scripts\python.exe -m aidev --help` + `test_cli_json_execute_and_evolve_no_nameerror` | Pass | 0 | — | — | — | **PASS** (note: `.venv-1` editable pointer still needs `pip install -e ./cli` locally) |

---

## 3. External Service Dependencies in Tests
- **SQLite in-memory / temp DBs:** All 224 backend tests run against SQLite (`aiosqlite`), not live PostgreSQL 16 (PostgreSQL-specific SQL/JSONB/CTE behaviors remain unverified without a live Postgres instance).
- **Ollama / Redis / Chroma HTTP / GitHub / Docker:** Unit and integration tests mock GitHub, LLM calls, and scans; live Ollama inference, live Redis rate limiting, live Celery workers, live Chroma server (`CHROMA_API_URL`), and Docker Compose builds remain **BLOCKED BY EXTERNAL REQUIREMENT** in the sandboxed environment and will be verified in IMP-04 / IMP-08 where services are available.
