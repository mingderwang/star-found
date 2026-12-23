import { z } from "zod";

// Shared-contract primitives (re-exported, not redefined).
// UUID / ISODateTime shapes mirror packages/shared; validation lives here
// because shared currently defines no astro entities.
export const uuidSchema = z.string().uuid();
export const isoDateTimeSchema = z
  .string()
  .datetime({ offset: true })
  .describe("ISO-8601 datetime with offset");

export const observationSourceSchema = z.enum([
  "ztf",
  "panstarrs",
  "private",
]);
export type ObservationSource = z.infer<typeof observationSourceSchema>;

/**
 * Common normalized Observation. All survey / private adapters target this.
 */
export const observationSchema = z.object({
  id: uuidSchema.describe("Server-assigned observation UUID"),
  source: observationSourceSchema,
  surveyAlertId: z.string().min(1).optional(),
  observatoryId: z.string().min(1).optional(),
  targetName: z.string().min(1).optional(),
  raDeg: z.number().min(0).max(360).describe("Right ascension, degrees"),
  decDeg: z.number().min(-90).max(90).describe("Declination, degrees"),
  mag: z.number().optional(),
  magErr: z.number().nonnegative().optional(),
  band: z.string().min(1).optional(),
  observedAt: isoDateTimeSchema,
  exposureSec: z.number().positive().optional(),
  programId: z.string().optional(),
  field: z.string().optional(),
  metadata: z.record(z.string(), z.unknown()).optional(),
});
export type Observation = z.infer<typeof observationSchema>;

// --- ZTF-like public alert packet (subset of the real ZTF Avro schema) ---
export const ztfAlertSchema = z.object({
  objectId: z.string().min(1),
  candidate: z.object({
    ra: z.number().min(0).max(360),
    dec: z.number().min(-90).max(90),
    magpsf: z.number().optional(),
    sigmapsf: z.number().nonnegative().optional(),
    fid: z.number().int().optional(),
    jd: z.number().positive().optional(),
    programid: z.number().int().optional(),
    field: z.number().int().optional(),
    ssdistnr: z.number().optional(),
  }),
});
export type ZtfAlert = z.infer<typeof ztfAlertSchema>;

// --- Pan-STARRS-like public alert ---
export const panstarrsAlertSchema = z.object({
  detectionId: z.string().min(1),
  objectId: z.string().min(1).optional(),
  ra: z.number().min(0).max(360),
  dec: z.number().min(-90).max(90),
  mag: z.number().optional(),
  magErr: z.number().nonnegative().optional(),
  filter: z.enum(["g", "r", "i", "z", "y", "w"]).optional(),
  mjd: z.number().positive().optional(),
  obsTime: isoDateTimeSchema.optional(),
});
export type PanStarrsAlert = z.infer<typeof panstarrsAlertSchema>;

// --- Generic private-observatory exposure webhook payload ---
export const privateExposureSchema = z.object({
  observatoryId: z.string().min(1),
  targetName: z.string().min(1).optional(),
  raDeg: z.number().min(0).max(360),
  decDeg: z.number().min(-90).max(90),
  mag: z.number().optional(),
  magErr: z.number().nonnegative().optional(),
  band: z.string().min(1).optional(),
  observedAt: isoDateTimeSchema,
  exposureSec: z.number().positive().optional(),
  programId: z.string().optional(),
  metadata: z.record(z.string(), z.unknown()).optional(),
});
export type PrivateExposure = z.infer<typeof privateExposureSchema>;

// --- Ingest request envelopes ---
export const ingestAlertRequestSchema = z.discriminatedUnion("survey", [
  z.object({ survey: z.literal("ztf"), alert: ztfAlertSchema }),
  z.object({ survey: z.literal("panstarrs"), alert: panstarrsAlertSchema }),
]);
export type IngestAlertRequest = z.infer<typeof ingestAlertRequestSchema>;

export const ingestExposureRequestSchema = privateExposureSchema.extend({
  queueMastValidation: z.boolean().default(true),
});
export type IngestExposureRequest = z.infer<typeof ingestExposureRequestSchema>;

// --- MAST archival cross-validation job ---
export const mastMissionSchema = z.enum(["JWST", "HST", "BOTH"]);
export type MastMission = z.infer<typeof mastMissionSchema>;

export const mastJobStatusSchema = z.enum([
  "queued",
  "running",
  "succeeded",
  "failed",
]);
export type MastJobStatus = z.infer<typeof mastJobStatusSchema>;

export const mastJobSchema = z.object({
  id: uuidSchema,
  observationId: uuidSchema,
  mission: mastMissionSchema,
  radiusArcsec: z.number().positive().default(10),
  status: mastJobStatusSchema,
  createdAt: isoDateTimeSchema,
  updatedAt: isoDateTimeSchema,
  error: z.string().optional(),
});
export type MastJob = z.infer<typeof mastJobSchema>;

export const queueMastJobRequestSchema = z.object({
  observationId: uuidSchema,
  mission: mastMissionSchema.default("BOTH"),
  radiusArcsec: z.number().positive().max(3600).default(10),
});
export type QueueMastJobRequest = z.infer<typeof queueMastJobRequestSchema>;
