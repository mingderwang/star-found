import { randomUUID } from "node:crypto";
import type { ApiError } from "../../../packages/shared/src/types.ts";
import {
  observationSchema,
  privateExposureSchema,
  type Observation,
  type PanStarrsAlert,
  type PrivateExposure,
  type ZtfAlert,
} from "./schemas.ts";

// ZTF filter id -> band. Real ZTF: 1 = g, 2 = r, 3 = i.
const ZTF_FID_BAND: Record<number, string> = { 1: "g", 2: "r", 3: "i" };

/** Julian Date -> ISO-8601. Returns undefined for invalid input. */
export function jdToIso(jd: number): string | undefined {
  if (!Number.isFinite(jd)) return undefined;
  const unixMs = (jd - 2440587.5) * 86_400_000;
  if (!Number.isFinite(unixMs)) return undefined;
  return new Date(unixMs).toISOString();
}

/** MJD -> ISO-8601. Returns undefined for invalid input. */
export function mjdToIso(mjd: number): string | undefined {
  return jdToIso(mjd + 2_400_000.5);
}

function baseObservation(
  source: Observation["source"],
  observedAt: string | undefined,
): Pick<Observation, "id" | "source" | "observedAt"> {
  const parsed = observationSchema.shape.observedAt.safeParse(observedAt);
  if (!parsed.success) {
    const err: ApiError = {
      code: "VALIDATION_ERROR",
      message: "Alert carries no usable observation time (jd/mjd/obsTime)",
    };
    throw Object.assign(new Error(err.message), { apiError: err });
  }
  return { id: randomUUID(), source, observedAt: parsed.data };
}

/** Normalize a ZTF-like public alert packet to the common Observation. */
export function normalizeZtfAlert(alert: ZtfAlert): Observation {
  const c = alert.candidate;
  const observedAt = c.jd !== undefined ? jdToIso(c.jd) : undefined;
  const obs = {
    ...baseObservation("ztf", observedAt),
    surveyAlertId: alert.objectId,
    raDeg: c.ra,
    decDeg: c.dec,
    mag: c.magpsf,
    magErr: c.sigmapsf,
    band: c.fid !== undefined ? ZTF_FID_BAND[c.fid] : undefined,
    programId: c.programid !== undefined ? String(c.programid) : undefined,
    field: c.field !== undefined ? String(c.field) : undefined,
    metadata: c.ssdistnr !== undefined ? { ssdistnr: c.ssdistnr } : undefined,
  };
  return observationSchema.parse(obs);
}

/** Normalize a Pan-STARRS-like public alert to the common Observation. */
export function normalizePanStarrsAlert(alert: PanStarrsAlert): Observation {
  const observedAt =
    alert.obsTime ?? (alert.mjd !== undefined ? mjdToIso(alert.mjd) : undefined);
  const obs = {
    ...baseObservation("panstarrs", observedAt),
    surveyAlertId: alert.detectionId,
    targetName: alert.objectId,
    raDeg: alert.ra,
    decDeg: alert.dec,
    mag: alert.mag,
    magErr: alert.magErr,
    band: alert.filter,
    metadata: alert.mjd !== undefined ? { mjd: alert.mjd } : undefined,
  };
  return observationSchema.parse(obs);
}

/** Normalize a private-observatory exposure webhook to Observation. */
export function normalizePrivateExposure(
  exposure: PrivateExposure,
): Observation {
  const parsed = privateExposureSchema.parse(exposure);
  return observationSchema.parse({
    id: randomUUID(),
    source: "private" as const,
    observatoryId: parsed.observatoryId,
    targetName: parsed.targetName,
    raDeg: parsed.raDeg,
    decDeg: parsed.decDeg,
    mag: parsed.mag,
    magErr: parsed.magErr,
    band: parsed.band,
    observedAt: parsed.observedAt,
    exposureSec: parsed.exposureSec,
    programId: parsed.programId,
    metadata: parsed.metadata,
  });
}
