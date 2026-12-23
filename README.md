# Star-Found — Autonomous Sky Discovery

An AI-assisted astronomical discovery system: it ingests sky images and
survey alerts, detects new/missing/transient sources, supernova candidates,
moving objects, and galaxy morphology anomalies, cross-validates them
against NASA archival data, and presents everything in a triage dashboard
for human verification. Candidates are never discoveries on their own —
every output requires independent evidence or expert review.

## How it works

Images and alerts flow through independent stages:

1. **Ingest** (`services/ingestion`) — ZTF/Pan-STARRS-style alerts and
   private-observatory webhooks, normalised to one Observation schema;
   MAST (JWST/HST) cross-validation job queue.
2. **Detect** (`workers/detection`) — Python workers (SEP, photutils/scipy
   fallbacks, Astropy) for new, missing, transient, supernova-candidate,
   and moving-object detection, plus heuristic real-vs-bogus scoring.
3. **Analyse** (`workers/analysis`) — galaxy morphology anomaly flags,
   epoch-to-epoch comparison, and live MAST cone search with an explicit
   offline-stub fallback.
4. **Serve** (`apps/api`) — Bun + Elysia API over PostgreSQL/PostGIS.
5. **Triage** (`apps/web`) — Astro dashboard with filtering, candidate
   detail, and an explicit API-down banner instead of mock data.

Details: [docs/architecture.md](docs/architecture.md),
[docs/final-report.md](docs/final-report.md),
[docs/scientific-review.md](docs/scientific-review.md).

## Prerequisites

- [Bun](https://bun.sh) 1.3+, Node 22 (dashboard build), Python 3.10+
- Docker (PostGIS) or a local PostgreSQL with PostGIS
- `psql` for applying the migration

## Quickstart

```bash
cp .env.example .env
bun install

# Database: start PostGIS and apply the schema.
docker compose up -d postgres
psql "$DATABASE_URL" -f db/migrations/001_init.sql

# API (http://localhost:3000)
bun run apps/api/src/server.ts

# Ingestion service (http://localhost:3001) — separate terminal
bun run services/ingestion/src/index.ts

# Web UI (Astro) — separate terminal
cd apps/web && npm run dev
```

API surface: `GET /health`, `GET /version`, `POST /v1/ingest` (202/400),
`GET /v1/detections`, `GET /v1/transients` (cursor pagination).
Example alert posts are in `services/ingestion/README.md`.

## Python workers

System Python here lacks scientific packages, so use a venv:

```bash
python3 -m venv .venv
.venv/bin/pip install numpy astropy scipy requests sep photutils
.venv/bin/python workers/detection/self_test.py
.venv/bin/python workers/analysis/selftest.py
```

## Tests and checks

```bash
bun test                          # API unit tests
bun run --filter '*' typecheck     # TS type checking (where configured)
cd apps/web && npm run build      # dashboard production build
```

## Real-data demo

A two-epoch M51 run (real DSS cutouts + live MAST cross-match, 2,906
archival rows) is recorded in [docs/e2e-demo-m51.md](docs/e2e-demo-m51.md)
with machine-readable evidence in `docs/e2e-evidence-m51.json`. Counts in
that report are pipeline outputs dominated by plate differences — not
discoveries.

## Repository layout

| Path | Contents |
| --- | --- |
| `apps/api` | Elysia API, repository layer (only place with SQL) |
| `apps/web` | Astro dashboard + candidate detail (HTTP only, no DB) |
| `services/ingestion` | Survey adapters, webhook, MAST job queue |
| `workers/detection` | Source/transient/SN/moving detectors + scoring |
| `workers/analysis` | Morphology, epoch comparison, MAST cross-match |
| `workers/common` | FITS I/O, synthetic fixtures, config |
| `packages/shared` | Shared TS entities, pagination, errors |
| `packages/contracts` | HTTP request/response types and validators |
| `db/migrations` | PostGIS DDL |
| `.opencode/agents` | Reusable `scientific-reviewer` subagent |

## Status and limits

Working prototype, verified as recorded in
[docs/final-report.md](docs/final-report.md): scores are uncalibrated
heuristics, differencing needs photometric/PSF-matched subtraction, the
PostGIS migration has not run against a live instance, and candidate-detail
API routes are still open. The recommended next milestone is a calibration
run with injected sources (precision/recall) before any threshold change.
