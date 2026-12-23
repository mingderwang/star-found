# Architecture Proposal — star-found

Status: draft (greenfield baseline).
Reason: workspace root is empty, so there is no existing code or schema to review.

## 1. Assumed product shape

Name `star-found` suggests a discovery-oriented app (search, save, share found items).
Assumption is intentionally narrow: users, searchable items, saved collections.
If the product is different, keep the module shape and swap the domain entities.

## 2. Chosen style

TypeScript monorepo, modular monolith first.
One deployable API plus one web client. Extract services only when a module needs independent scaling.

Proposed layout:

```
/apps/api       — HTTP API, auth, request validation
/apps/web       — web client
/packages/shared — shared TypeScript interfaces, DTOs, errors
/packages/domain — pure business rules (no I/O)
/packages/data   — database access, migrations, repositories
/packages/workers — background jobs (indexing, notifications)
```

## 3. Module boundaries

| Module | Owns | Must not own |
|---|---|---|
| `shared` | DTOs, error shapes, IDs, pagination | Business rules, SQL |
| `domain` | Validation, state transitions, permissions | HTTP, SQL, queues |
| `api` | Routes, auth middleware, DTO mapping | Direct SQL |
| `data` | Schema, migrations, repository impls | HTTP, business decisions |
| `web` | Views, client state | Direct DB access |
| `workers` | Async jobs, retries | Request/response handling |

Dependency rule: `api -> domain -> shared`, `api -> data`, `data -> domain`, `web -> shared`. No reverse edges.

## 4. Shared contracts

Canonical types live in [types.ts](/Users/mingderwang/projects/sky/star-found/packages/shared/src/types.ts).
All cross-module data uses those DTOs. Domain errors use `DomainError` with a stable `code`.

API conventions:

- JSON over REST, `GET /v1/<resource>`.
- Paginated lists return `{ data, page }`.
- Mutations are idempotent where feasible via client-supplied `Idempotency-Key`.
- Auth is Bearer JWT; user identity flows as `AuthContext`, never raw headers past middleware.

## 5. Database schema (proposed, since none exists)

Postgres, UUIDv7 primary keys, `timestamptz` audit columns.

- `users(id, email unique, name, password_hash, created_at, updated_at)`
- `items(id, owner_id -> users, title, description, status, created_at, updated_at)`
- `collections(id, owner_id -> users, title, created_at, updated_at)`
- `collection_items(collection_id, item_id, added_at, primary key (collection_id, item_id))`

Indexes: `users(email)`, `items(owner_id, created_at)`, `collection_items(item_id)`.
Migrations are forward-only and owned by `packages/data`.

## 6. Integration requirements

- API validates every inbound DTO against `shared` types before calling `domain`.
- Repositories implement `domain`-defined ports; `api` never imports a driver.
- Workers consume durable jobs with at-least-once delivery plus idempotent handlers.
- Web treats API DTOs as untrusted and narrows them at the boundary.
- Full checklist: [integration-checklist.md](/Users/mingderwang/projects/sky/star-found/docs/integration-checklist.md).

## 7. Architectural risks

1. Empty repo means contracts are unverified; first implementation may drift. Mitigation: add contract tests on `shared` DTOs early.
2. Auth scope creep (sessions, OAuth, teams). Mitigation: ship email/password plus JWT first; isolate behind `AuthContext`.
3. Search relevance can pull toward a separate engine too early. Mitigation: start with Postgres trigram/full-text, extract later.
4. Frontend bypassing DTOs for speed. Mitigation: lint boundary (`web` may import only `shared`).
5. Background-job reliability. Mitigation: durable queue, retries with backoff, idempotency keys.
6. Migration conflicts from parallel agents. Mitigation: one owner (`data`), sequential migration numbers, no direct DDL elsewhere.
