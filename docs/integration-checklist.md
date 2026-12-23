# Integration Checklist — star-found

No implementation here; this is the handoff contract for other agents.

## Contracts

- [ ] All cross-module DTOs come from `packages/shared/src/types.ts`.
- [ ] API validates inbound payloads before calling `domain`.
- [ ] Domain throws `DomainError` with stable `code`; API maps it to `ApiError`.
- [ ] Paginated endpoints return `{ data, nextCursor }`.

## Auth

- [ ] JWT verification lives in one middleware.
- [ ] Downstream code receives `AuthContext`, not headers.
- [ ] Unauthorized and forbidden cases are distinct.

## Data

- [ ] All SQL lives in `packages/data`.
- [ ] Migrations are forward-only and sequential.
- [ ] Repositories implement `domain`-defined ports.

## Workers

- [ ] Jobs are durable with at-least-once delivery.
- [ ] Handlers are idempotent.
- [ ] Retries use backoff plus a dead-letter path.

## Web

- [ ] Web imports only `shared` types, no domain or data code.
- [ ] API responses are narrowed at the client boundary.

## Quality gates

- [ ] Contract tests cover DTO encode/decode.
- [ ] API has auth, validation, and not-found tests.
- [ ] Migration up/down (or forward-roll) tested on a scratch DB.
