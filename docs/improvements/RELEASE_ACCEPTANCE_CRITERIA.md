# Release Acceptance Criteria (`v2.0.0`)

A release of Personal AI Dev OS may be declared production-ready (`v2.0.0`) **only** when every criterion below is verified with direct runtime/automated evidence:

## 1. Zero-Regression & Build Integrity
- [ ] All backend unit, integration, API, security, ML, and e2e tests pass (`0` failures, `0` unexpected passes, no skipped tests masking defects).
- [ ] Backend linting (`flake8` / `ruff`) and static type checking (`mypy`) pass cleanly.
- [ ] Frontend `npx tsc --noEmit`, `npm run lint`, and offline `npm run build` pass with `0` errors.
- [ ] Frontend automated component/integration tests pass.
- [ ] CLI (`aidev`) tests pass and all commands authenticate and match backend schemas.
- [ ] VS Code extension (`aidex`) compiles cleanly (`tsc`) and passes automated tests.
- [ ] Docker images (`backend.Dockerfile`, `frontend.Dockerfile`) and `docker compose config` validate and build cleanly.

## 2. Database & Migration Integrity
- [ ] Fresh database migration (`alembic upgrade head`) uses explicit, immutable migration DDL (not `Base.metadata.create_all` in `0001`).
- [ ] All schema column types match ORM types (no `Integer` columns for `float` metrics), all FKs/indexes/unique constraints are enforced, and SQLite enables `PRAGMA foreign_keys=ON`.
- [ ] Backup and restore scripts (`backup.ps1`, `restore.ps1`) produce uncorrupted, confidentiality-protected dumps and pass an automated restore verification test.

## 3. Security & Access Control
- [ ] All `SEC-01` through `SEC-16` findings in `SECURITY_FINDINGS.md` are remediated and covered by automated security regression tests.
- [ ] Refresh tokens cannot be used as access tokens; unauthenticated passkey/biometric admin enrollment is closed; RBAC separates `admin`, `developer`, and `readonly`.
- [ ] Tool execution enforces path containment, symlink safety, strict executable/arg allowlists, scrubbed subprocess environments, read-only SQL protection, and mandatory workspace isolation + human approval for modifying runs.
- [ ] GitHub PATs are encrypted at rest with persistent keys and never written in plaintext to `.git/config`, logs, or client bundles.

## 4. Genuine AI & LLM Integrity
- [ ] System explicitly distinguishes genuine LLM inference, RAG responses, deterministic rule-based analysis, trained ML predictions, and unavailable/degraded services (`inference_mode` / `provider` metadata).
- [ ] Never presents simulated templates (`_generate_deep_reasoning`) or SHA-256 hash vectors as genuine LLM inference or semantic embeddings.
- [ ] All 8 agents use genuine structured LLM reasoning/generation when available and fail or degrade transparently when unavailable.
- [ ] Generated plans (tools, affected files, execution order, risk) directly drive and constrain execution.
- [ ] RAG citations include valid `file_path`, line/chunk metadata, and verified content snippets.
- [ ] Experience learning records only verified execution outcomes (real test/build results).

## 5. Trained Machine Learning Models (Defect & Vulnerability Detection)
- [ ] Real, documented open-source datasets (no fabricated labels or AI-generated ground truth) with provenance and versioned manifests.
- [ ] Leakage-free train/validation/test splits (grouped by repository/project/commit).
- [ ] Reproducible training scripts, feature schemas, saved model artifacts in `models/`, model versions, independent test metrics (PR-AUC, ROC-AUC, F1, calibration/Brier), limitations, and model cards.
- [ ] Explainable per-prediction attributions (top contributing features / SHAP / line-level evidence) exposed via API and UI.
- [ ] Models failing acceptance thresholds are blocked from promotion.

## 6. Operational Reliability & Documentation
- [ ] End-to-end runtime verification against live Postgres, Redis, ChromaDB, Ollama, backend, worker, and frontend (or explicit `BLOCKED` status for any unavailable external dependency).
- [ ] Complete, accurate API, architecture, operations, deployment, and model documentation.
