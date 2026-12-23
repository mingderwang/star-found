import { describe, expect, test } from "bun:test";
import { decodeCursor, encodeCursor } from "../src/db/repositories";

describe("cursor pagination", () => {
  test("round-trips createdAt and id", () => {
    const c = encodeCursor("2026-05-01T00:00:00.000Z", "abc-123");
    expect(decodeCursor(c)).toEqual({
      ts: "2026-05-01T00:00:00.000Z",
      id: "abc-123",
    });
  });

  test("rejects empty and malformed cursors", () => {
    expect(decodeCursor(undefined)).toBeNull();
    expect(decodeCursor("")).toBeNull();
    expect(decodeCursor("!!!not-base64!!!")).toBeNull();
  });
});
