# Backend Server Fix TODO

## Goal
Fix 500 errors on observability endpoints (`/api/v2/system/health`, `/api/v2/observability/agents`) caused by unhandled Celery/Redis connection failures when running locally without Redis.

## Steps
- [x] 1. Analyze the backend server issue
- [x] 2. Identify root cause (celery inspect fails without Redis)
- [x] 3. Add `_safe_celery_inspect()` helper to `backend/api/v2/observability.py`
- [x] 4. Apply helper in `agent_observability` and `system_health`
- [x] 5. Add `psutil` to `backend/requirements.txt`
- [x] 6. Install `psutil` in the environment
- [x] 7. Restart server and verify endpoints return HTTP 200



