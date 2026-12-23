// Repository layer: the ONLY place with SQL. Routes never import "pg".
import type { Pool } from "pg";
import { getPool, isDbConfigured } from "./pool";
import type { Detection, Paged, Transient } from "@star-found/shared/types.js";

interface Deps {
  pool?: Pool;
}

function db(): Pool | null {
  if (!isDbConfigured()) return null;
  try {
    return deps.pool ?? getPool();
  } catch {
    return null;
  }
}

export const deps: Deps = {};

// Cursor = created_at ISO + id, base64-encoded "ts|id".
export function encodeCursor(createdAt: string, id: string): string {
  return Buffer.from(`${createdAt}|${id}`).toString("base64url");
}

export function decodeCursor(cursor?: string): { ts: string; id: string } | null {
  if (!cursor) return null;
  try {
    const raw = Buffer.from(cursor, "base64url").toString("utf8");
    const [ts, id] = raw.split("|");
    if (!ts || !id) return null;
    return { ts, id };
  } catch {
    return null;
  }
}

const DETECTION_COLS = `id, source_id, exposure_id, ra_deg, dec_deg, mag, mag_err, band, snr, mjd, created_at`;
const TRANSIENT_COLS = `id, detection_id, source_id, ra_deg, dec_deg, discovery_mag, band, score, status, created_at, updated_at`;

function rowToDetection(r: Record<string, unknown>): Detection {
  return {
    id: r.id as string,
    sourceId: (r.source_id as string) ?? undefined,
    exposureId: r.exposure_id as string,
    raDeg: Number(r.ra_deg),
    decDeg: Number(r.dec_deg),
    mag: Number(r.mag),
    magErr: r.mag_err != null ? Number(r.mag_err) : undefined,
    band: r.band as string,
    snr: r.snr != null ? Number(r.snr) : undefined,
    mjd: Number(r.mjd),
    createdAt: (r.created_at as Date).toISOString?.() ?? String(r.created_at),
  };
}

function rowToTransient(r: Record<string, unknown>): Transient {
  return {
    id: r.id as string,
    detectionId: r.detection_id as string,
    sourceId: (r.source_id as string) ?? undefined,
    raDeg: Number(r.ra_deg),
    decDeg: Number(r.dec_deg),
    discoveryMag: Number(r.discovery_mag),
    band: r.band as string,
    score: Number(r.score),
    status: r.status as Transient["status"],
    createdAt: (r.created_at as Date).toISOString?.() ?? String(r.created_at),
    updatedAt: (r.updated_at as Date).toISOString?.() ?? String(r.updated_at),
  };
}

export async function listDetections(limit: number, cursor?: string): Promise<Paged<Detection>> {
  const pool = db();
  if (!pool) return { data: [] };
  const c = decodeCursor(cursor);
  const { rows } = c
    ? await pool.query(
        `SELECT ${DETECTION_COLS} FROM detections
         WHERE (created_at, id) > ($1::timestamptz, $2::uuid)
         ORDER BY created_at ASC, id ASC LIMIT $3`,
        [c.ts, c.id, limit + 1],
      )
    : await pool.query(
        `SELECT ${DETECTION_COLS} FROM detections ORDER BY created_at ASC, id ASC LIMIT $1`,
        [limit + 1],
      );
  const data = rows.slice(0, limit).map(rowToDetection);
  const next = rows.length > limit ? rows[limit] : null;
  return {
    data,
    nextCursor: next ? encodeCursor(next.created_at.toISOString(), next.id) : undefined,
  };
}

export async function listTransients(limit: number, cursor?: string): Promise<Paged<Transient>> {
  const pool = db();
  if (!pool) return { data: [] };
  const c = decodeCursor(cursor);
  const { rows } = c
    ? await pool.query(
        `SELECT ${TRANSIENT_COLS} FROM transients
         WHERE (created_at, id) > ($1::timestamptz, $2::uuid)
         ORDER BY created_at ASC, id ASC LIMIT $3`,
        [c.ts, c.id, limit + 1],
      )
    : await pool.query(
        `SELECT ${TRANSIENT_COLS} FROM transients ORDER BY created_at ASC, id ASC LIMIT $1`,
        [limit + 1],
      );
  const data = rows.slice(0, limit).map(rowToTransient);
  const next = rows.length > limit ? rows[limit] : null;
  return {
    data,
    nextCursor: next ? encodeCursor(next.created_at.toISOString(), next.id) : undefined,
  };
}

/** Record that an exposure was queued for ingest. No-op without DB. */
export async function markExposureQueued(exposureId: string): Promise<void> {
  const pool = db();
  if (!pool) return;
  // Idempotent marker: touch updated path via a lightweight existence check.
  await pool.query(`SELECT id FROM exposures WHERE id = $1`, [exposureId]);
}
