import type { ApiError } from "../../../packages/shared/src/types.ts";
import {
  getMastJob,
  listMastJobs,
  queueMastValidation,
} from "./mast_jobs.ts";
import {
  ingestAlertRequestSchema,
  ingestExposureRequestSchema,
  mastJobSchema,
  observationSchema,
  type Observation,
} from "./schemas.ts";
import {
  normalizePanStarrsAlert,
  normalizePrivateExposure,
  normalizeZtfAlert,
} from "./surveys.ts";

const PORT = Number(process.env.PORT ?? 3001);

// Comma-separated API keys authorizing private-observatory webhooks.
function authorizedKeys(): Set<string> {
  const raw =
    process.env.PRIVATE_OBSERVATORY_API_KEYS ??
    process.env.OBSERVATORY_API_KEY ??
    "";
  return new Set(
    raw
      .split(",")
      .map((k) => k.trim())
      .filter(Boolean),
  );
}

function isAuthorized(req: Request): boolean {
  const keys = authorizedKeys();
  // Open mode only when no keys configured (local dev); documented in README.
  if (keys.size === 0) return true;
  const presented =
    req.headers.get("x-api-key") ??
    req.headers.get("authorization")?.replace(/^Bearer\s+/i, "");
  return presented != null && keys.has(presented);
}

function json(data: unknown, status = 200): Response {
  return Response.json(data, { status });
}

function apiError(code: ApiError["code"], message: string, status: number) {
  const body: ApiError = { code, message };
  return json(body, status);
}

function zodMessage(err: { issues: { path: (string | number)[]; message: string }[] }): string {
  return err.issues
    .map((i) => `${i.path.join(".") || "<root>"}: ${i.message}`)
    .join("; ");
}

const observations = new Map<string, Observation>();

function handleIngestAlert(body: unknown): Response {
  const parsed = ingestAlertRequestSchema.safeParse(body);
  if (!parsed.success) {
    return apiError(
      "VALIDATION_ERROR",
      `Invalid alert payload: ${zodMessage(parsed.error)}`,
      400,
    );
  }
  let observation: Observation;
  try {
    observation =
      parsed.data.survey === "ztf"
        ? normalizeZtfAlert(parsed.data.alert)
        : normalizePanStarrsAlert(parsed.data.alert);
  } catch (err) {
    const message = err instanceof Error ? err.message : "Normalization failed";
    return apiError("VALIDATION_ERROR", message, 422);
  }
  observations.set(observation.id, observation);
  const jobs = queueMastValidation(observation.id);
  return json(
    {
      observation,
      jobs: jobs.map((j) => mastJobSchema.parse(j)),
    },
    201,
  );
}

function handleIngestExposure(req: Request, body: unknown): Response {
  if (!isAuthorized(req)) {
    return apiError(
      "UNAUTHORIZED",
      "Missing or invalid API key (X-API-Key)",
      401,
    );
  }
  const parsed = ingestExposureRequestSchema.safeParse(body);
  if (!parsed.success) {
    return apiError(
      "VALIDATION_ERROR",
      `Invalid exposure payload: ${zodMessage(parsed.error)}`,
      400,
    );
  }
  const observation = normalizePrivateExposure(parsed.data);
  observations.set(observation.id, observation);
  const jobs = parsed.data.queueMastValidation
    ? queueMastValidation(observation.id)
    : [];
  return json(
    {
      observation: observationSchema.parse(observation),
      jobs,
    },
    201,
  );
}

async function router(req: Request): Promise<Response> {
  const url = new URL(req.url);
  const { pathname } = url;

  if (req.method === "GET" && pathname === "/healthz") {
    return json({ status: "ok", service: "ingestion" });
  }

  if (req.method === "POST" && pathname === "/ingest/alert") {
    const body = await req.json().catch(() => undefined);
    return handleIngestAlert(body);
  }

  if (req.method === "POST" && pathname === "/ingest/exposure") {
    const body = await req.json().catch(() => undefined);
    return handleIngestExposure(req, body);
  }

  if (req.method === "GET" && pathname === "/jobs") {
    const limit = Math.min(
      Number(url.searchParams.get("limit") ?? 50) || 50,
      200,
    );
    const cursor = url.searchParams.get("cursor") ?? undefined;
    return json(listMastJobs(limit, cursor));
  }

  const jobMatch = pathname.match(/^\/jobs\/([^/]+)$/);
  if (req.method === "GET" && jobMatch) {
    const jobId = jobMatch[1] as string;
    const job = getMastJob(jobId);
    if (!job) return apiError("NOT_FOUND", "Job not found", 404);
    return json(job);
  }

  if (req.method === "GET" && pathname === "/observations") {
    return json({ data: [...observations.values()] });
  }

  return apiError("NOT_FOUND", `No route ${req.method} ${pathname}`, 404);
}

if (import.meta.main) {
  Bun.serve({
    port: PORT,
    fetch: router,
  });
  console.log(`ingestion listening on :${PORT}`);
}

export { router };
