# AGENTS.md — rules for AI coding agents (and humans)

This repository uses **spec-driven development**. Read [specs/README.md](specs/README.md) first.

## Before you write code
1. Read `specs/requirements.md` and find the requirement IDs your change touches.
   If none exists, **add the requirement first** (new ID + acceptance criteria).
2. If you add/rename a route, file, JSON field or module, update
   `specs/contracts.md` / `specs/design.md` in the same change.
3. Add or update the task in `specs/tasks.md` citing the IDs.

## While coding
- Smallest change that satisfies the acceptance criteria. No speculative features —
  put ideas in the *Backlog* section of `specs/tasks.md` instead.
- Keep the traceability chain intact: **summary → segment id → timestamp → video**.
  Never let the LLM produce timestamps; it cites segment IDs only (ADR-003).
- Backend: Python ≥ 3.10, type hints, `pathlib`, no global mutable state outside
  the documented singletons (worker, watchdog, cached Whisper model).
  Long work runs in the worker thread, never inside a request handler.
- Frontend: React + TypeScript strict, function components and hooks, no UI
  framework; types in `src/types.ts` mirror `specs/contracts.md` exactly.
- Media never leaves the machine (NFR-02). Bind to `127.0.0.1` only.
- Do not commit secrets: `.env` is git-ignored; document new variables in
  `.env.example` **and** `specs/contracts.md`.

## Before you finish
- Run it: `python launch.py` (or `--dev`), exercise the acceptance criteria.
- Type-check the frontend: `cd frontend && npm run build`.
- Tick tasks in `specs/tasks.md`; add an ADR to `specs/decisions.md` for any
  non-obvious choice (context → decision → consequences).
- Commit spec and code together with a message that cites the IDs, e.g.
  `feat(summary): regenerate button (FR-04 AC7)`.

## Map
```
launch.py            single launcher (stdlib only)
backend/server.py    uvicorn entry point + shutdown wiring
backend/app/         config, storage, media, transcribe, summarize, jobs, lifecycle, main
frontend/src/        React app (api, types, session, components/)
specs/               source of truth
data/                runtime data (git-ignored)
```
