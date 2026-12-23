import { Elysia } from "elysia";
import { parseListQuery } from "@star-found/contracts";
import { listDetections, listTransients, markExposureQueued } from "./db/repositories";
import { ingestAccepted, validateIngestTrigger } from "@star-found/contracts";

export const API_VERSION = "0.1.0";

export function buildApp(gitSha = process.env.GIT_SHA ?? "dev") {
  return new Elysia()
    .get("/health", () => ({ status: "ok" as const, service: "star-found-api" as const }))
    .get("/version", () => ({ version: API_VERSION, gitSha }))
    .post("/v1/ingest", async ({ body, set }) => {
      const v = validateIngestTrigger(body);
      if (!v.ok) {
        set.status = 400;
        return { code: "VALIDATION_ERROR", message: v.error };
      }
      await markExposureQueued(v.value.exposureId);
      set.status = 202;
      return ingestAccepted(v.value.exposureId);
    })
    .get("/v1/detections", async ({ query }) => {
      const { limit, cursor } = parseListQuery(query as Record<string, string | undefined>);
      return listDetections(limit, cursor || undefined);
    })
    .get("/v1/transients", async ({ query }) => {
      const { limit, cursor } = parseListQuery(query as Record<string, string | undefined>);
      return listTransients(limit, cursor || undefined);
    });
}

export type App = ReturnType<typeof buildApp>;
