import { randomUUID } from "node:crypto";
import type { Paged } from "../../../packages/shared/src/types.ts";
import {
  type MastJob,
  type MastMission,
  type QueueMastJobRequest,
} from "./schemas.ts";

export interface MastQueueOptions {
  mission?: MastMission;
  radiusArcsec?: number;
}

// In-memory MAST archival cross-validation queue.
// Durable-queue wiring (workers/ ownership) consumes via GET /jobs;
// this module is the ingestion-side producer + read model.
const jobs = new Map<string, MastJob>();

function nowIso(): string {
  return new Date().toISOString();
}

export function queueMastJob(
  observationId: string,
  opts: MastQueueOptions = {},
): MastJob {
  const req: QueueMastJobRequest = {
    observationId,
    mission: opts.mission ?? "BOTH",
    radiusArcsec: opts.radiusArcsec ?? 10,
  };
  const now = nowIso();
  const job: MastJob = {
    id: randomUUID(),
    observationId: req.observationId,
    mission: req.mission,
    radiusArcsec: req.radiusArcsec,
    status: "queued",
    createdAt: now,
    updatedAt: now,
  };
  jobs.set(job.id, job);
  return job;
}

/** Queue one MAST job per mission when mission === "BOTH" (JWST + HST). */
export function queueMastValidation(
  observationId: string,
  mission: MastMission = "BOTH",
  radiusArcsec = 10,
): MastJob[] {
  if (mission === "BOTH") {
    return [
      queueMastJob(observationId, { mission: "JWST", radiusArcsec }),
      queueMastJob(observationId, { mission: "HST", radiusArcsec }),
    ];
  }
  return [queueMastJob(observationId, { mission, radiusArcsec })];
}

export function getMastJob(id: string): MastJob | undefined {
  return jobs.get(id);
}

export function listMastJobs(limit = 50, cursor?: string): Paged<MastJob> {
  const all = [...jobs.values()].sort((a, b) =>
    a.createdAt < b.createdAt ? 1 : -1,
  );
  const start = cursor
    ? all.findIndex((j) => j.id === cursor) + 1
    : 0;
  const from = start < 0 ? 0 : start;
  const slice = all.slice(from, from + limit);
  const next = all[from + limit] ? slice.at(-1)?.id : undefined;
  return next ? { data: slice, nextCursor: next } : { data: slice };
}

export function markJobStatus(
  id: string,
  status: MastJob["status"],
  error?: string,
): MastJob | undefined {
  const job = jobs.get(id);
  if (!job) return undefined;
  const updated: MastJob = {
    ...job,
    status,
    updatedAt: nowIso(),
    ...(error !== undefined ? { error } : {}),
  };
  jobs.set(id, updated);
  return updated;
}

/** Test helper: reset the in-memory queue. */
export function clearMastJobs(): void {
  jobs.clear();
}
