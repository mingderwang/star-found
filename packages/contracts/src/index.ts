// HTTP request/response shapes for the Sky Discovery API.
// Pure types + tiny validators; no I/O here.
import type {
  Detection,
  IngestTriggerInput,
  IngestTriggerResult,
  ListQuery,
  Paged,
  Transient,
} from "@star-found/shared/types.js";

export interface HealthResponse {
  status: "ok";
  service: "star-found-api";
}

export interface VersionResponse {
  version: string;
  gitSha: string;
}

export type DetectionsListResponse = Paged<Detection>;
export type TransientsListResponse = Paged<Transient>;

export interface ErrorResponse {
  code: string;
  message: string;
  fields?: Record<string, string>;
}

export function parseListQuery(q: Record<string, string | undefined>): Required<ListQuery> {
  const rawLimit = q.limit ?? "20";
  const limit = Math.min(Math.max(parseInt(rawLimit, 10) || 20, 1), 100);
  return { limit, cursor: q.cursor ?? "" };
}

export function validateIngestTrigger(body: unknown): { ok: true; value: IngestTriggerInput } | { ok: false; error: string } {
  if (!body || typeof body !== "object") return { ok: false, error: "body must be an object" };
  const { exposureId } = body as Record<string, unknown>;
  if (typeof exposureId !== "string" || exposureId.length === 0)
    return { ok: false, error: "exposureId must be a non-empty string" };
  return { ok: true, value: { exposureId } };
}

export function ingestAccepted(exposureId: string): IngestTriggerResult {
  return { exposureId, accepted: true, queuedAt: new Date().toISOString() };
}
