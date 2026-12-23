# Ingestion service — Autonomous Sky Discovery

TypeScript/Bun service. Owns `services/ingestion/**` only.
Normalizes public survey alerts (ZTF-like, Pan-STARRS-like) and private
private-observatory exposure webhooks into one common `Observation` schema,
then queues MAST (JWST/Hubble) archival cross-validation jobs.

Cross-module types come from `packages/shared` by relative import
(`ApiError`, `Paged`). The astro `Observation` contract lives here in
`src/schemas.ts` because `packages/shared` defines no astro entities yet;
if an `Observation` is promoted to shared, this service will import it
instead of defining it.

## Layout

- `src/schemas.ts` — zod validation: ZTF / Pan-STARRS / private-exposure
  payloads, common `Observation`, MAST job contracts.
- `src/surveys.ts` — survey adapters → normalized `Observation`.
- `src/mast_jobs.ts` — in-memory MAST cross-validation queue (ingestion-side
  producer + read model; durable queue/worker delivery lives in `workers/`).
- `src/index.ts` — standalone Bun HTTP server (`Bun.serve`, no framework).

## Env vars

| Var | Purpose | Default |
|---|---|---|
| `PORT` | HTTP listen port | `3001` |
| `PRIVATE_OBSERVATORY_API_KEYS` | Comma-separated API keys accepted on `POST /ingest/exposure` (`X-API-Key` or `Authorization: Bearer <key>`) | empty = open (local dev only) |
| `OBSERVATORY_API_KEY` | Single-key fallback when the plural var is unset | — |

## Run

```sh
cd services/ingestion
bun install
bun run src/index.ts            # listens on $PORT (default 3001)
```

## API

- `GET /healthz` → `{ status, service }`
- `POST /ingest/alert` — public survey alert; body:
  `{ survey: "ztf" | "panstarrs", alert: {...} }`.
  Returns `201 { observation, jobs }` (two MAST jobs: JWST + HST).
- `POST /ingest/exposure` — private-observatory webhook, requires API key.
  Returns `201 { observation, jobs }`.
- `GET /jobs?limit=&cursor=` — paged MAST queue (`{ data, nextCursor? }`).
- `GET /jobs/:id` — one MAST job.
- `GET /observations` — normalized observations seen by this instance.

## Example curl

```sh
BASE=http://localhost:3001

# Health
curl $BASE/healthz

# ZTF-like public alert
curl -X POST $BASE/ingest/alert -H 'content-type: application/json' -d '{
  "survey": "ztf",
  "alert": {
    "objectId": "ZTF24abc123",
    "candidate": { "ra": 187.5, "dec": 12.3, "magpsf": 19.4,
      "sigmapsf": 0.05, "fid": 1, "jd": 2460600.5, "programid": 1, "field": 777 }
  }
}'

# Pan-STARRS-like public alert
curl -X POST $BASE/ingest/alert -H 'content-type: application/json' -d '{
  "survey": "panstarrs",
  "alert": {
    "detectionId": "PS1-987654", "objectId": "PSO J123.4+56.7",
    "ra": 123.4, "dec": 56.7, "mag": 20.1, "magErr": 0.08,
    "filter": "r", "mjd": 60600.25
  }
}'

# Private-observatory exposure (API key required when configured)
curl -X POST $BASE/ingest/exposure \
  -H 'content-type: application/json' -H 'X-API-Key: $KEY' -d '{
    "observatoryId": "private-lco-ogg-2m",
    "targetName": "AT2026abc",
    "raDeg": 187.51, "decDeg": 12.31,
    "mag": 19.2, "band": "r",
    "observedAt": "2026-12-23T08:00:00.000Z",
    "exposureSec": 120
  }'

# MAST cross-validation queue
curl "$BASE/jobs?limit=10"
```
