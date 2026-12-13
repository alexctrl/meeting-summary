# Specs — how this project is driven

Meeting Summary is built with **spec-driven development**: the documents in this
folder are the source of truth, code is the implementation of them. When the
two disagree, either the code has a bug or the spec is out of date — fix one of
them in the same change, never leave them diverged.

| File | Answers | Changes when |
|---|---|---|
| [product.md](product.md) | *Why* does this exist, for whom, what is out of scope? | Vision or scope changes |
| [requirements.md](requirements.md) | *What* must the system do? (numbered, testable) | A behaviour is added/changed/removed |
| [design.md](design.md) | *How* is it built? (architecture, flows, lifecycle) | Structure or a flow changes |
| [contracts.md](contracts.md) | *Exact shapes*: HTTP API, files on disk, JSON schemas | Any field, route or file name changes |
| [decisions.md](decisions.md) | *Why this way?* (ADRs: context → decision → consequences) | A non-obvious technical choice is made |
| [tasks.md](tasks.md) | *What is left?* (checklist, each task cites requirement IDs) | Work is planned, started or finished |

## Workflow (for humans and AI agents)

1. **Spec first.** Before writing code for a new behaviour, add or edit the
   requirement in `requirements.md` (new ID, acceptance criteria).
2. **Design if structure changes.** Update `design.md` / `contracts.md` when
   you add a module, route, file, or JSON field.
3. **Plan.** Add the work to `tasks.md`, referencing requirement IDs
   (e.g. `FR-07`).
4. **Implement** the smallest change that satisfies the acceptance criteria.
5. **Verify** against the acceptance criteria (run it, test it).
6. **Close the loop.** Tick the task, record any non-obvious choice as an ADR in
   `decisions.md`, and commit spec + code together.

## Conventions

- Requirement IDs are stable: never renumber; mark removed ones `~~FR-xx~~ (removed: reason)`.
- Acceptance criteria use EARS-style phrasing: *WHEN \<trigger\> THE SYSTEM SHALL \<response\>*.
- Contracts are normative: the frontend's `types.ts` and backend models must match `contracts.md`.
