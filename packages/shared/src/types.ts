export type UUID = string;
export type ISODateTime = string;

export type ID = UUID;

export interface Page {
  cursor?: string;
  limit: number;
}

export interface Paged<T> {
  data: T[];
  nextCursor?: string;
}

export interface AuthContext {
  userId: UUID;
  email: string;
  roles: string[];
}

export type ItemStatus = "draft" | "published" | "archived";

export interface User {
  id: UUID;
  email: string;
  name: string;
  createdAt: ISODateTime;
  updatedAt: ISODateTime;
}

export interface Item {
  id: UUID;
  ownerId: UUID;
  title: string;
  description: string;
  status: ItemStatus;
  createdAt: ISODateTime;
  updatedAt: ISODateTime;
}

export interface Collection {
  id: UUID;
  ownerId: UUID;
  title: string;
  itemIds: UUID[];
  createdAt: ISODateTime;
  updatedAt: ISODateTime;
}

export interface CreateItemInput {
  title: string;
  description: string;
}

export interface UpdateItemInput {
  title?: string;
  description?: string;
  status?: ItemStatus;
}

export interface CreateCollectionInput {
  title: string;
  itemIds?: UUID[];
}

export type ErrorCode =
  | "NOT_FOUND"
  | "UNAUTHORIZED"
  | "FORBIDDEN"
  | "VALIDATION_ERROR"
  | "CONFLICT"
  | "INTERNAL_ERROR";

export interface ApiError {
  code: ErrorCode;
  message: string;
  fields?: Record<string, string>;
}

export class DomainError extends Error {
  code: Exclude<ErrorCode, "INTERNAL_ERROR">;
  fields?: Record<string, string>;

  constructor(
    code: Exclude<ErrorCode, "INTERNAL_ERROR">,
    message: string,
    fields?: Record<string, string>,
  ) {
    super(message);
    this.code = code;
    this.fields = fields;
  }
}

// ---------------------------------------------------------------------------
// Autonomous Sky Discovery domain contracts
// ---------------------------------------------------------------------------

/** J2000 sky position in decimal degrees. */
export interface SkyCoord {
  raDeg: number;
  decDeg: number;
}

/** A catalogued astrophysical source (static sky object). */
export interface Source {
  id: UUID;
  name: string;
  raDeg: number;
  decDeg: number;
  /** Mean magnitude (any band) if known. */
  magMean?: number;
  band?: string;
  sourceType?: string;
  createdAt: ISODateTime;
  updatedAt: ISODateTime;
}

export interface CreateSourceInput {
  name: string;
  raDeg: number;
  decDeg: number;
  magMean?: number;
  band?: string;
  sourceType?: string;
}

/** Single-epoch detection of a source on an exposure. */
export interface Detection {
  id: UUID;
  sourceId?: UUID;
  exposureId: UUID;
  raDeg: number;
  decDeg: number;
  mag: number;
  magErr?: number;
  band: string;
  snr?: number;
  mjd: number;
  createdAt: ISODateTime;
}

export interface CreateDetectionInput {
  sourceId?: UUID;
  exposureId: UUID;
  raDeg: number;
  decDeg: number;
  mag: number;
  magErr?: number;
  band: string;
  snr?: number;
  mjd: number;
}

/** A transient: detection(s) inconsistent with a static source. */
export type TransientStatus = "new" | "confirmed" | "rejected" | "archived";

export interface Transient {
  id: UUID;
  detectionId: UUID;
  sourceId?: UUID;
  raDeg: number;
  decDeg: number;
  discoveryMag: number;
  band: string;
  score: number;
  status: TransientStatus;
  createdAt: ISODateTime;
  updatedAt: ISODateTime;
}

export interface CreateTransientInput {
  detectionId: UUID;
  sourceId?: UUID;
  raDeg: number;
  decDeg: number;
  discoveryMag: number;
  band: string;
  score?: number;
}

/** Supernova candidate derived from a transient light curve. */
export type SNType = "Ia" | "Ib" | "Ic" | "II" | "IIn" | "unknown";

export interface SNcandidate {
  id: UUID;
  transientId: UUID;
  score: number;
  snType: SNType;
  redshift?: number;
  createdAt: ISODateTime;
  updatedAt: ISODateTime;
}

/** Solar-system / high-proper-motion candidate. */
export interface MovingObject {
  id: UUID;
  transientId?: UUID;
  arcsecPerHour: number;
  directionDeg?: number;
  mpcDesignation?: string;
  createdAt: ISODateTime;
}

/** Morphology anomaly flag (extended/hostless/blob). */
export interface MorphologyAnomaly {
  id: UUID;
  detectionId: UUID;
  kind: string;
  score: number;
  detail?: string;
  createdAt: ISODateTime;
}

/** Cross-match of a transient against an archival catalog. */
export interface ArchivalMatch {
  id: UUID;
  transientId: UUID;
  catalog: string;
  catalogId: string;
  separationArcsec: number;
  createdAt: ISODateTime;
}

/** One photometric observation (light-curve point). */
export interface Observation {
  id: UUID;
  transientId: UUID;
  exposureId?: UUID;
  mjd: number;
  mag: number;
  magErr?: number;
  band: string;
  createdAt: ISODateTime;
}

export interface CreateObservationInput {
  transientId: UUID;
  exposureId?: UUID;
  mjd: number;
  mag: number;
  magErr?: number;
  band: string;
}

/** Telescope that produced exposures. */
export interface Telescope {
  id: UUID;
  name: string;
  latitudeDeg?: number;
  longitudeDeg?: number;
  apertureM?: number;
  createdAt: ISODateTime;
}

/** Single exposure (image frame). */
export interface Exposure {
  id: UUID;
  telescopeId: UUID;
  fieldName?: string;
  raDeg: number;
  decDeg: number;
  mjd: number;
  band: string;
  exptimeS?: number;
  createdAt: ISODateTime;
}

export interface CreateExposureInput {
  telescopeId: UUID;
  fieldName?: string;
  raDeg: number;
  decDeg: number;
  mjd: number;
  band: string;
  exptimeS?: number;
}

/** Ingest trigger payload (worker picks up the exposure). */
export interface IngestTriggerInput {
  exposureId: UUID;
}

export interface IngestTriggerResult {
  exposureId: UUID;
  accepted: boolean;
  queuedAt: ISODateTime;
}

/** Paginated query params shared by list endpoints. */
export interface ListQuery {
  limit?: number;
  cursor?: string;
}
