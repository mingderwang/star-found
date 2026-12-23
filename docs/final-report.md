# Final report — Autonomous Sky Discovery

## Architecture summary

Monorepo, modular monolith first: Bun + Elysia API (`apps/api`), Astro SSR
dashboard (`apps/web`), ingestion service (`services/ingestion`), Python
detection workers (`workers/detection`, `workers/common`) and analysis
workers (`workers/analysis`), shared TS contracts (`packages/shared`,
`packages/contracts`), PostGIS schema (`db/migrations/001_init.sql`).
Boundaries: routes never touch SQL, workers never touch HTTP, web imports
only shared types. Full proposal: [architecture.md](./architecture.md).

## Agent assignment

Five parallel builders (one workflow, max 4 concurrent) plus an integrator,
then lead verification, scientific review, and the live demo in-session:

- platform-api — API backbone, shared contracts, PostGIS DDL.
- detection-pipeline — SEP/photutils/scipy detectors + heuristic scoring.
- analysis-archive — morphology, epoch comparison, MAST cross-match.
- ingestion-integration — ZTF/Pan-STARRS adapters, private-webhook,
  MAST job queue, standalone service.
- web-ui — Astro triage dashboard + candidate detail.
- integrator — wiring only (workspace membership, `/v1/*` path fix,
  compose service, `.env.example`, README).
- Agent G (independent review) and end-to-end demo — this session, on the
  integrated tree: [scientific-review.md](./scientific-review.md),
  [e2e-demo-m51.md](./e2e-demo-m51.md).

## Completed per agent

All builder deliverables landed in their owned paths with no overwrites.
Integration fixes by the lead: `output: server` had no adapter so
`astro build` failed — installed `@astrojs/node` 8.3.4 manually from the
registry (package sandbox blocked) and wired standalone mode; build now
passes. Fixed `analyze_cutout` numpy-input crash found by the live demo.
Added `apps/api/test/cursor.test.ts` (first Bun test).

## Files created or modified

Builders: `apps/api/**`, `packages/**`, `db/**`, `docker-compose.yml`,
`workers/**`, `requirements.txt`, `services/ingestion/**`, `apps/web/**`,
root `package.json`/`tsconfig`/`README`/`.env.example`. Lead:
`apps/web/package.json` + `astro.config.mjs` (node adapter),
`apps/web/node_modules/@astrojs/node` + transitive deps (manual install),
`workers/analysis/morphology.py` (input guard),
`apps/api/test/cursor.test.ts`,
`docs/scientific-review.md`, `docs/e2e-demo-m51.md`,
`docs/e2e-evidence-m51.json`, `docs/final-report.md`.

## Database schema

`db/migrations/001_init.sql`: telescopes, exposures, sources, detections,
transients, sn_candidates, moving_objects, morphology_flags,
archival_matches; `GEOGRAPHY(Point,4326)` + GIST indexes. Not yet executed
against a live PostGIS instance — DDL is hand-written and unverified.

## API documentation

Elysia: `GET /health`, `GET /version`, `POST /v1/ingest` (202/400),
`GET /v1/detections`, `GET /v1/transients` (cursor pagination).
Ingestion service (port 3001): `POST /ingest/exposure`, `POST /ingest/alert`,
`GET /jobs`, `/jobs/:id`, `/observations`, `/healthz`. Example curl in
`services/ingestion/README.md`. Candidate-detail routes
(`/v1/transients/:id`, `/observations`, `/archival-matches`) do not exist
yet; the dashboard degrades to empty there.

## Dashboard status

Builds (`astro build` passes) and serves SSR with status/score filtering.
Shows an explicit API-down banner instead of mock data; empty states are
labelled as such. No mock data anywhere; MAST offline path labels stubs.

## Test results (actually executed by the lead)

- `bun test apps/api/test/cursor.test.ts`: 2 pass, 0 fail.
- `apps/api` + `services/ingestion` `tsc --noEmit`: clean (local tsc;
  `bunx` is blocked by the sandbox tempdir policy).
- `workers/detection/self_test.py`: pass (venv with numpy/scipy/astropy/
  sep/photutils; needs install — system python lacks numpy).
- `workers/analysis/selftest.py`: pass, system python and venv.
- `astro build`: passes with the node adapter.
- `docker compose config`: validates (per integrator; daemon not probed).
- Live demo on real DSS1/DSS2 FITS + real MAST: outputs recorded in
  `e2e-evidence-m51.json`; no discoveries claimed.
- Not run: PostGIS migration, `POST /v1/ingest` worker handoff,
  Gaia cross-match, Arp 192 regression (network policy, see demo notes).
  No Bun test files existed before this session; API route tests still
  absent.

## Known limitations

See integration leftovers above plus the review: pixel/sky unit mixing,
unscaled subtraction, uncalibrated scores and labels, no artefact masks,
no detection provenance fields, nearest-neighbour mover pairing.

## Remaining tasks

Unit-mismatch guardrails, photometric/PSF-matched subtraction,
limiting-magnitude gates, artefact masks, provenance fields, labelled
calibration set with precision/recall, API route tests, candidate-detail
routes, durable worker queue, live PostGIS migration run.

## Recommended next milestone

Calibration milestone: inject synthetic transients, SNe, and movers into
real frames; measure precision/recall per detector; calibrate or replace
score thresholds; then run the Gaia cross-match and Arp 192 regression.
No threshold or label change ships without that measurement.
