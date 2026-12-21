import { ApiError, request } from "./client";

const mk = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  (async () => new Response(JSON.stringify(body), { status, headers })) as unknown as typeof fetch;

describe("request", () => {
  it("returns parsed JSON on success", async () => {
    expect(await request("/x", undefined, mk(200, { a: 1 }))).toEqual({ a: 1 });
  });
  it("maps the backend error envelope to ApiError with trace id", async () => {
    const f = mk(503, { error: { code: "llm_unavailable", message: "down", trace_id: "t1" } });
    await expect(request("/x", undefined, f)).rejects.toMatchObject(
      { status: 503, code: "llm_unavailable", message: "down", traceId: "t1" });
  });
  it("wraps network failures", async () => {
    const f = (async () => { throw new Error("boom"); }) as unknown as typeof fetch;
    await expect(request("/x", undefined, f)).rejects.toBeInstanceOf(ApiError);
  });
});
