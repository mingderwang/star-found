# Module Dependency Map — star-found

Allowed direction only; no cycles.

```text
apps/web ──imports──> packages/shared

apps/api ──imports──> packages/domain
apps/api ──imports──> packages/data
apps/api ──imports──> packages/shared

packages/data ──imports──> packages/domain
packages/data ──imports──> packages/shared

packages/domain ──imports──> packages/shared

packages/workers ──imports──> packages/domain
packages/workers ──imports──> packages/data
packages/workers ──imports──> packages/shared
```

Forbidden:

- `web` -> `domain`, `data`, `workers`
- `domain` -> `api`, `data`, `web`, `workers`
- `shared` -> anything in the repo
- `api` handlers containing SQL or driver imports

Enforcement:

- Code review checks imports per boundary in `architecture.md`.
- Later: add an ESLint `no-restricted-imports` rule per package.
