// Typed fetch client for the Sky Discovery API.
// No direct DB access: all data flows through HTTP.
// Relative import keeps the web app dependency-free of workspace linking.
import type {
  ArchivalMatch,
  Detection,
  MovingObject,
  Observation,
  Paged,
  SNcandidate,
  Transient,
  TransientStatus,
} from "../../../packages/shared/src/types.ts";

const API_URL =
  import.meta.env.PUBLIC_API_URL ??
  process.env.PUBLIC_API_URL ??
  "http://localhost:3000";

export function apiUrl(): string {
  return API_URL.replace(/\/$/, "");
}

export interface CandidateDetail {
  transient: Transient;
  candidate?: SNcandidate;
  moving?: MovingObject;
  observations: Observation[];
  archival: ArchivalMatch[];
  detection?: Detection;
}

async function get<T>(path: string): Promise<T | null> {
  try {
    const res = await fetch(`${apiUrl()}${path}`, {
      headers: { accept: "application/json" },
    });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

export async function listTransients(
  params: { limit?: number; status?: TransientStatus } = {},
): Promise<Paged<Transient>> {
  const q = new URLSearchParams();
  if (params.limit) q.set("limit", String(params.limit));
  const data = await get<Paged<Transient>>(
    `/v1/transients${q.size ? `?${q}` : ""}`,
  );
  return data ?? { data: [] };
}

export async function listDetections(
  limit = 20,
): Promise<Paged<Detection>> {
  const data = await get<Paged<Detection>>(`/v1/detections?limit=${limit}`);
  return data ?? { data: [] };
}

export async function getTransient(id: string): Promise<Transient | null> {
  return get<Transient>(`/v1/transients/${encodeURIComponent(id)}`);
}

export async function getCandidate(id: string): Promise<CandidateDetail | null> {
  const transient = await getTransient(id);
  if (!transient) return null;
  // Best-effort enrichment: every sub-fetch degrades to a default.
  const [candidate, observations, archival] = await Promise.all([
    get<SNcandidate>(`/v1/transients/${encodeURIComponent(id)}/candidate`),
    get<Paged<Observation>>(
      `/v1/transients/${encodeURIComponent(id)}/observations`,
    ),
    get<Paged<ArchivalMatch> | ArchivalMatch[]>(
      `/v1/transients/${encodeURIComponent(id)}/archival-matches`,
    ),
  ]);
  const obs = Array.isArray(observations)
    ? observations
    : (observations?.data ?? []);
  const arch = Array.isArray(archival) ? archival : (archival?.data ?? []);
  return {
    transient,
    candidate: candidate ?? undefined,
    observations: obs,
    archival: arch,
  };
}
