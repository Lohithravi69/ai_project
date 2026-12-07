# Security Findings Register — Personal AI Dev OS

**Audit Date:** 2026-12-06  
**IMP-02 Remediation Date:** 2026-12-06  
**Scope:** Authentication, RBAC, Secrets, Workspace/Filesystem Isolation, Subprocess Execution, SQL, Prompt Injection, Containers, Backups, Logging.

---

## Resolution Summary (IMP-02)

| ID | Severity | Title | Status | Remediation Summary |
| :--- | :--- | :--- | :---: | :--- |
| **SEC-01** | Critical | Unauthenticated Admin Passkey & Biometric Enrollment | **REMEDIATED** | Removed owner auto-provisioning from status routes; added `POST /api/auth/bootstrap-owner` with optional `OWNER_BOOTSTRAP_TOKEN`; required `CurrentUser` on `/passkey/register/*` & `/biometrics/enroll`. |
| **SEC-02** | Critical | Refresh Tokens Accepted as Access Tokens & Unenforced RBAC | **REMEDIATED** | Enforced `expected_type=ACCESS`, JTI `RevokedTokenRecord` & `token_version` checks in `deps.py`; added rotating `RefreshTokenRecord` reuse detection, `/api/auth/logout`, scoped/expiring API keys, and `ROLE_ADMIN`/resource ownership checks across routers. |
| **SEC-03** | Critical | Path Traversal & Symlink Escape in Tools / Services | **REMEDIATED** | Added `resolve_safe_path()` checking `is_relative_to()`, absolute paths, `..`, and symlinks across `tools.py`, `phase3_service.py`, `workspace.py`, `deployment_service.py`, and v2 `repo_root` endpoints. |
| **SEC-04** | Critical | Approval Bypass & Missing Workspace Isolation | **REMEDIATED** | Enforced deny-by-default approval (`verify_plan_approval` bound to `repository_id`, `base_commit_sha`, `diff_hash`), blocked self-approval, isolated modifying execution in `workspace_path`, and propagated `user_role`. |
| **SEC-05** | Critical | Unsafe Shell / Subprocess Execution & Secret Env Leakage | **REMEDIATED** | Replaced shell prefix matching with `parse_and_validate_command()`, strict `FormatCodeTool` allowlist (`ruff`/`black`), `validate_container_name()`, and `build_safe_subprocess_env()` across tools, `validation_engine.py`, and `deployment_service.py`. |
| **SEC-06** | Critical | Writable CTE SQL Injection in `QueryPostgres` | **REMEDIATED** | Added `SET TRANSACTION READ ONLY` and blocked writable CTE DML/DDL keywords, comments, stacked queries, PG file/sleep functions, and sensitive tables (`users`, `api_keys`, `refresh_tokens`, `revoked_tokens`, `github_connections`, `user_passkeys`, `user_biometrics`). |
| **SEC-07** | High | WebAuthn Origin Bypass, In-Memory Challenge Store & Weak Biometrics | **REMEDIATED** | Removed untrusted `Origin` header appending, enforced strict `EXPECTED_ORIGINS` & `user_verification=REQUIRED`, added Redis-backed `ChallengeStore`, upgraded biometrics to PBKDF2-HMAC-SHA256 + Fernet-encrypted vector storage, removed `metadata_json["ref_template"]`. |
| **SEC-08** | High | Plaintext GitHub PAT in `.git/config` & Ephemeral Keys | **REMEDIATED** | Switched `GitHubClient` to `Auth.Token(...)`, sanitized remote URLs (`_sanitize_remote_url`), injected ephemeral `http.extraHeader` via `_git_auth_env`, added persisted local keystore (`secrets_dir`) + `MultiFernet` key rotation (`rotate_secret`, `POST /api/auth/secrets/rotate-encryption-key`). |
| **SEC-09** | High | Rate Limiter Bypass via `X-API-Key` & Redis Bugs | **REMEDIATED** | Enforced IP-only stricter rate limits on `/api/auth/*`, SHA-256 hashed API key buckets, `time.time()` Redis windows, transient Redis backoff recovery, and bounded memory buckets. |
| **SEC-10** | High | Frontend Client Token Exposure & Hardcoded Admin Fallback | **PARTIALLY REMEDIATED** | Removed `NEXT_PUBLIC_API_KEY` client fallback (`auth.ts`), removed hardcoded `loginWithMasterPasskey('admin')` (`login/page.tsx`), enforced server `fetchMe()` validation for API-key sessions and server-side `/api/auth/logout` revocation (`auth-gate.tsx`). *(HttpOnly cookie BFF migration remains optional for IMP-07).* |
| **SEC-11** | High | Unencrypted Backups & PS 5.1 Encoding Corruption | **REMEDIATED** | Updated `scripts/backup.ps1` & `scripts/restore.ps1` to write BOM-free UTF-8, support Fernet encryption (`BACKUP_ENCRYPTION_KEY` / `.enc`), and fail-stop (`ON_ERROR_STOP=1`) on restore. |
| **SEC-12** | High | Prompt Injection via Unsanitized Repo Content | **REMEDIATED** | Created `backend/security/prompt_guard.py` (`UNTRUSTED_DATA_SYSTEM_RULE`, `wrap_untrusted_content`) + `redact_secrets()` and wired them into `UniversalLLMClient.chat`, `OllamaClient.chat`, `ChatService`, `RagOrchestrator`, and `backend/api/files.py`. |
| **SEC-13** | Medium | Unauthenticated `/metrics` & Secret Logging | **REMEDIATED** | Protected `/api/metrics` & `/system/health` with `ROLE_ADMIN`, added `_RedactingFilter` / `_loguru_patcher` in `monitoring/logging.py`, redacted tool logs/metadata in `ExecutionManager`. |
| **SEC-14** | Medium | `validate_workspace_path` Prefix Bypass & Webhook Replay | **PARTIALLY REMEDIATED** | Replaced `startswith` with `Path.resolve().is_relative_to()` in `execution/security.py`; `X-GitHub-Delivery` replay nonce tracking deferred (webhook requires valid HMAC signature and is disabled when `GITHUB_WEBHOOK_SECRET` is unset). |
| **SEC-15** | Medium | VS Code Extension Terminal Argument Quoting | **REMEDIATED** | Added `sanitizeArg()` in `extensions/aidex/src/extension.ts` stripping control characters/newlines and escaping quotes/subshell characters; fixed default `AIDEV_URL` to `http://localhost:3000`. |
| **SEC-16** | Low / Operational | Dependency Vulnerability Scanning & Frontend Advisories | **PARTIALLY REMEDIATED** | Added `pip-audit` and `npm audit --audit-level=high` steps to `.github/workflows/ci.yml` and upgraded Python security pins (`cryptography==50.0.0`, `PyJWT==2.12.1`, `argon2-cffi==23.1.0`, `webauthn==3.0.0`, `pytest==9.1.1`). Local `npm audit --prefix frontend --audit-level=high` reports 6 advisories (`next@15.1.3` -> `15.5.29`, `nanoid`, `postcss`, `postcss-selector-parser`, `sharp`, `source-map-js`) requiring a Next.js upgrade evaluation; local `pip-audit` timed out against OSV in this environment. |

---

## Original Findings Detail

### SEC-01: Unauthenticated Admin Passkey & Biometric Enrollment (Full Auth Bypass) — **REMEDIATED**
- **Severity:** Critical
- **Evidence:**
  - `backend/api/auth.py:197-268` (`POST /api/auth/passkey/register/options`, `/verify`) and `backend/api/auth.py:440-467` (`POST /api/auth/biometrics/enroll`) are mounted on unauthenticated `auth_router` (`backend/main.py:81`).
  - Both endpoints bind credentials to `_get_or_create_owner(session)` (`role="admin"`, `backend/api/auth.py:94`) and return admin `access_token` + `refresh_token` (`L268, L467`).
  - `_get_or_create_owner` is also triggered by unauthenticated status checks (`L186, L424`), silently creating an admin account and locking out `/register` (`L124-125`).
- **Acceptance Criteria:** Registration/enrollment of passkeys and biometrics requires an authenticated `CurrentUser` (or verified initial bootstrap flow); unauthenticated callers receive `401 Unauthorized`; status endpoints are read-only and do not mutate DB state.

### SEC-02: Refresh Tokens Accepted as Access Tokens & Unenforced RBAC
- **Severity:** Critical
- **Evidence:**
  - `backend/security/tokens.py:50` allows both `"access"` and `"refresh"` token types in `decode_token()`; `backend/security/deps.py:43-46` never verifies `payload["type"] == "access"`.
  - `backend/main.py:84-98` enforces only `get_current_user` (which blocks `readonly` on non-GET requests at `deps.py:51-52`), never `require_roles("admin")`. Any `developer` user can overwrite global API keys / `ollama_base_url` via `POST /api/settings/ai` (`backend/api/router.py:324-340`), self-approve plans (`backend/api/v4/router.py:110`), execute shell/container/SQL tools, and deploy apps.
- **Acceptance Criteria:** `get_current_user` strictly accepts `type == "access"` tokens; sensitive admin routes (`/api/settings/ai`, approval decisions, container/shell/SQL tools, user management) enforce `require_roles("admin")` or explicit ownership/reviewer rules; self-approval is rejected (`403`).

### SEC-03: Arbitrary Path Traversal & Symlink Escape in Tool Registry and Phase 3 Tools
- **Severity:** Critical
- **Evidence:**
  - `backend/tool_registry/tools.py`: `ReadFileTool` (`L212`), `WriteFileTool` (`L250, L274`), `CreateFileTool` (`L307, L314`), `DeleteFileTool` (`L343, L356`), `MoveFileTool` (`L384-385, L399-400`), `ListFilesTool` (`L481`), and `SearchRepositoryTool` (`L442`) join `Path(repo_path) / payload["path"]` without `.resolve().is_relative_to(root.resolve())`, symlink checks, or rejection of absolute paths.
  - `backend/services/phase3_service.py:874-876` (`_resolve_repo_path`) performs no containment check.
  - `backend/api/v2/project_health.py:29` and `backend/api/v2/repository_analyze.py:30-31` accept arbitrary host `repo_root` paths from client requests.
  - `backend/execution/workspace.py:38` joins unsanitized `branch_name` into workspace paths used by `shutil.rmtree` (`L122`).
- **Acceptance Criteria:** All file/directory/workspace operations use a shared path-containment helper checking `resolved.is_relative_to(root.resolve())`, rejecting symlinks escaping root, rejecting absolute paths, and validating branch/workspace names; `repo_root` cannot escape `settings.repositories_root`.

### SEC-04: Approval Bypass & Non-Functional Workspace Isolation in `ExecutionManager`
- **Severity:** Critical
- **Evidence:**
  - `backend/execution/execution_manager.py:142-143`: Approval is skipped if `request.plan_id` is `None` or not found in DB (`POST /api/v4/tools/run` at `backend/api/v4/router.py:82-87` forces `dry_run=False`).
  - `backend/execution/execution_manager.py:170`: Executes modifying tools directly against live `RepositoryRecord.local_path` rather than `workspace.workspace_path`.
  - `backend/execution/execution_manager.py:72`: Passes `spec.permission_level` as both `tool_name` and `permission_level` with default `user_role="developer"`.
- **Acceptance Criteria:** Modifying tools (`dry_run=False`) unconditionally require a valid, persisted `approved` plan and matching `ApprovalRequestRecord` (default-deny); execution occurs strictly inside an isolated workspace copy until validated/committed; user role from `CurrentUser` is enforced.

### SEC-05: Unsafe Shell / Subprocess Execution & Secret Env Leakage
- **Severity:** Critical
- **Evidence:**
  - `backend/tool_registry/tools.py:890-898` (`FormatCodeTool`): Executes arbitrary binary in `payload["tool"]` with zero allowlist.
  - `backend/tool_registry/tools.py:816-821` (`RunShellRestrictedTool`), `phase3_service.py:941-964`, `execution/security.py:52-58`: Prefix checks without trailing spaces (`"git"`, `"pytest"`) match `git-evil` and allow dangerous flags (`git -c`, `git push`, `pytest -o`).
  - `backend/services/deployment_service.py:155, 254`, `tools.py:765, 803, 859, 898`, `validation_engine.py:38-90`: Pass full `os.environ` (containing `DATABASE_URL`, `JWT_SECRET_KEY`, `TOKEN_ENCRYPTION_KEY`, `GITHUB_TOKEN`, AI API keys) into untrusted repository subprocesses.
- **Acceptance Criteria:** Strict executable + subcommand + flag allowlists; `FormatCodeTool` restricted to approved formatters; all subprocesses executing repo code/tests/previews receive a scrubbed environment allowlist (`PATH`, `HOME`/`USERPROFILE`, `LANG`, `PORT`) with zero backend secrets.

### SEC-06: Writable CTE SQL Injection in `QueryPostgres`
- **Severity:** Critical
- **Evidence:** `backend/tool_registry/tools.py:956, 974-980` (`QueryPostgresTool`), `backend/services/phase3_service.py:681-705, 852`, and `backend/execution/security.py:45-50` allow any query matching `^(select|with)\b`, which permits PostgreSQL writable CTEs (`WITH d AS (DELETE FROM users RETURNING *) SELECT * FROM d`), stacked queries, and querying sensitive tables (`users`, `github_connections`, `user_biometrics`).
- **Acceptance Criteria:** Enforce strict read-only transaction (`SET TRANSACTION READ ONLY`), reject DML/DDL keywords (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `GRANT`, `COPY`, `;`), restrict accessible tables/columns (block `users`, `user_passkeys`, `user_biometrics`, `github_connections`), and require admin RBAC.

---

## High Findings

### SEC-07: WebAuthn Origin Bypass, In-Memory Challenge Store, and Weak/Plaintext Biometrics
- **Severity:** High
- **Evidence:**
  - `backend/security/passkeys.py:118, 162` & `backend/api/auth.py:231, 311`: Trusts untrusted `Origin` request header by appending it to `valid_origins`. `require_user_verification=False` (`passkeys.py:125, 171`). Challenges stored in process dict (`passkeys.py:44-75`).
  - `backend/api/auth.py:459`: Stores plaintext biometric float vectors in `UserBiometric.metadata_json["ref_template"]`.
  - `backend/security/biometrics.py:18-23, 54-58`: Single-round SHA-256 hash; fallback string similarity compares character positions; `auth.py:478` falls back across all biometric types.
- **Acceptance Criteria:** Validate WebAuthn origins strictly against configured allowlist; enforce `user_verification` policy; persist challenges in Redis/DB with TTL; never store plaintext biometric templates in `metadata_json`; use KDF/salted verification without cross-type fallback.

### SEC-08: Plaintext GitHub PAT Persisted in `.git/config` & Ephemeral Encryption Keys
- **Severity:** High
- **Evidence:**
  - `backend/github/client.py:64-66`: Passes `https://{token}@github.com/...` to `Repo.clone_from()`, writing the plaintext PAT into `.git/config` on disk.
  - `backend/security/keys.py:27-42`: Generates random per-process `JWT_SECRET_KEY` and `TOKEN_ENCRYPTION_KEY` when unset, breaking tokens and encrypted GitHub PATs across restarts/workers.
- **Acceptance Criteria:** Use `GIT_ASKPASS` / `http.extraHeader` via environment during clone/pull so `.git/config` never stores credentials; enforce explicit non-ephemeral secrets in non-test environments (or persisted local keystore with `0600` permissions).

### SEC-09: Rate Limiter Bypass via `X-API-Key` Header & Redis Bugs
- **Severity:** High
- **Evidence:** `backend/middleware/rate_limit.py:58, 77-79, 49, 91` — `_client_key` trusts unvalidated `X-API-Key` before IP (letting unauthenticated attackers bypass login/passkey brute-force limits by changing `X-API-Key`), logs raw header into Redis key, uses `time.monotonic()` for Redis window keys, permanently disables Redis on first transient error, and never evicts in-memory `_requests`.
- **Acceptance Criteria:** Rate-limit by IP (plus hashed API key / user ID only when verified) on auth endpoints; use wall-clock `time.time()` for Redis keys; recover after transient Redis errors; bound in-memory dict size/TTL.

### SEC-10: Frontend Plaintext Token/PAT Storage & Client Auth Bypass
- **Severity:** High
- **Evidence:**
  - `frontend/lib/auth.ts:14-60` and `frontend/lib/workspace-context.tsx:26, 50-55` store JWTs, API keys, and GitHub PATs in `localStorage` (and `NEXT_PUBLIC_API_KEY` in client bundle).
  - `frontend/components/auth-gate.tsx:19-24` grants access when `getApiKey()` is present without server verification.
  - `frontend/app/login/page.tsx:221-225` attempts hardcoded `loginWithMasterPasskey('admin')`.
- **Acceptance Criteria:** Validate all session credentials against `/api/auth/me` in `AuthGate`; move GitHub PAT handling server-side; migrate auth tokens to `HttpOnly; SameSite=Lax` cookies or eliminate `NEXT_PUBLIC_API_KEY` client exposure; remove hardcoded `'admin'` passkey button.

### SEC-11: Unencrypted Database Backups & PS 5.1 Encoding Corruption
- **Severity:** High
- **Evidence:** `scripts/backup.ps1:13` writes unencrypted `pg_dump` (containing `users`, `user_biometrics`, `github_connections.token_encrypted`) via `Set-Content -Encoding utf8` (BOM + CRLF corruption in PS 5.1); `scripts/restore.ps1:12` restores without `--clean`/`--if-exists`.
- **Acceptance Criteria:** Write binary/custom-format dumps (`pg_dump -Fc`) without PowerShell text-pipeline corruption, support symmetric encryption (e.g., age/openssl/Fernet) with documented key handling, and verify clean restore round-trip.

### SEC-12: Prompt Injection via Unsanitized Repo Content & User Input
- **Severity:** High
- **Evidence:** `backend/agents/*.py`, `backend/services/chat_service.py:111-125`, `backend/services/rag_orchestrator.py:57-68`, `backend/api/files.py:81-98`, `backend/learning/evaluator.py:234-239` interpolate raw repository code, error messages, and user input directly into prompts without structural delimiters or untrusted-data framing; agent outputs are not constrained before tool calls.
- **Acceptance Criteria:** Wrap repository code/logs/errors in explicit untrusted-data delimiters with system instructions forbidding execution of instructions found inside analyzed source files; validate all tool arguments strictly before execution.

---

## Medium & Low Findings

### SEC-13: Unauthenticated `/metrics` Endpoint & Raw Exception Leakage
- **Severity:** Medium
- **Evidence:** `backend/main.py:80` exposes `/metrics` without auth; `backend/api/router.py:66,75,166,194,298`, `backend/api/files.py:104-105`, `backend/api/webhooks.py:69` return raw `str(exc)` in HTTP 400 responses; `ToolInvocationLog`/`ToolExecutionRecord` persist unredacted inputs.
- **Acceptance Criteria:** Protect or scope `/metrics`; sanitize HTTP error responses and redact secret-like fields (`token`, `password`, `api_key`, `authorization`) before logging or persisting tool payloads.

### SEC-14: Path Prefix Bypass in `validate_workspace_path` & Missing Webhook Replay Protection
- **Severity:** Medium
- **Evidence:** `backend/execution/security.py:40-43` uses `startswith` instead of `is_relative_to`/`commonpath`; `backend/api/webhooks.py:31-70` does not track `X-GitHub-Delivery` nonces.
- **Acceptance Criteria:** Replace `startswith` with `Path.resolve().is_relative_to()`; track recent `X-GitHub-Delivery` IDs.

### SEC-15: VS Code Extension Unescaped Terminal Command Interpolation
- **Severity:** Medium
- **Evidence:** `extensions/aidex/src/extension.ts:22, 26` interpolates `objective` directly into `runInTerminal(\`plan "${objective}"\`)`.
- **Acceptance Criteria:** Safely escape/quote arguments or invoke via structured IPC/stdin rather than raw double-quoted shell interpolation.

### SEC-16: Unpinned Dependency Vulnerability Scanning Missing
- **Severity:** Low / Operational
- **Evidence:** `.github/workflows/ci.yml` has no `pip-audit`, `safety`, or `npm audit` step; `backend/requirements.txt` pins packages (`chromadb==0.6.3`, `fastapi==0.115.6`, `PyJWT==2.10.1`, etc.) without automated CVE checks.
- **Acceptance Criteria:** Add dependency audit checks (`pip-audit` / `npm audit`) to CI and `SecurityAdvisor` / SCA reporting.
