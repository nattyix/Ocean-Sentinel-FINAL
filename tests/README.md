# tests/

This top-level folder is for **cross-service integration tests** (frontend
+ backend + database together, e.g. via Playwright or a docker-compose-based
test harness) — added once there's real end-to-end behavior worth testing.

Service-level tests live alongside their service and run independently in CI:
- `backend/tests/` — pytest (unit + API integration tests)
- `frontend/` — component/unit tests (added when the first component needs
  behavioral, not just type/lint, verification)
