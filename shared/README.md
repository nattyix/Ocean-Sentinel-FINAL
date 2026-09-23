# shared/

Cross-cutting artifacts that both `frontend/` and `backend/` need to agree on,
so the contract lives in one place instead of being duplicated and drifting.

Populated starting Sprint 2, once real endpoints exist to describe:

- `openapi/` — the backend's generated OpenAPI schema, checked in so the
  frontend can generate typed API clients from it.
- `constants/` — enums/constants that must match exactly on both sides
  (e.g. pillar names, risk tiers), as the single source of truth.

Sprint 1 intentionally ships this folder empty aside from this README —
inventing shared contracts before the endpoints they describe exist would
create files that immediately go stale.
