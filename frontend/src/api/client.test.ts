import { ApiError, onUnauthorized, request, tokenStore } from "./client";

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

describe("auth handling", () => {
  afterEach(() => { localStorage.clear(); onUnauthorized(null); });

  it("attaches the bearer token when signed in", async () => {
    tokenStore.set("tok123");
    let seen: Headers | Record<string, string> | undefined;
    const f = (async (_: string, init?: RequestInit) => {
      seen = init?.headers as Record<string, string>;
      return new Response("{}", { status: 200 });
    }) as unknown as typeof fetch;
    await request("/x", undefined, f);
    expect((seen as Record<string, string>).Authorization).toBe("Bearer tok123");
  });

  it("clears the token and notifies on 401 unauthorized", async () => {
    tokenStore.set("expired");
    const spy = vi.fn();
    onUnauthorized(spy);
    await expect(request("/x", undefined, mk(401, { error: { code: "unauthorized", message: "Sign in" } })))
      .rejects.toMatchObject({ status: 401 });
    expect(tokenStore.get()).toBeNull();
    expect(spy).toHaveBeenCalledOnce();
  });

  it("does not sign out on a 403 (wrong role)", async () => {
    tokenStore.set("user-token");
    await expect(request("/x", undefined, mk(403, { error: { code: "forbidden", message: "no" } }))).rejects.toBeInstanceOf(ApiError);
    expect(tokenStore.get()).toBe("user-token");
  });
});
