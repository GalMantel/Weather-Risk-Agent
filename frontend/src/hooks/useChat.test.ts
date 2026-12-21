import { chatReducer, initialState } from "./useChat";

describe("chatReducer", () => {
  it("adds the user message and sets loading on send", () => {
    const s = chatReducer(initialState, { type: "send", text: "hi", id: "1" });
    expect(s.loading).toBe(true);
    expect(s.messages[0]).toMatchObject({ role: "user", text: "hi" });
  });
  it("stores session id and assistant message on success", () => {
    let s = chatReducer(initialState, { type: "send", text: "hi", id: "1" });
    s = chatReducer(s, { type: "success", id: "1", sessionId: "S",
      message: { id: "1-a", role: "assistant", text: "ok", traceId: "T" } });
    expect(s).toMatchObject({ sessionId: "S", loading: false });
    expect(s.messages).toHaveLength(2);
  });
  it("appends an inline error with trace id on failure", () => {
    let s = chatReducer(initialState, { type: "send", text: "hi", id: "1" });
    s = chatReducer(s, { type: "failure", id: "1", error: { message: "bad", traceId: "T" } });
    expect(s.loading).toBe(false);
    expect(s.messages[1].error).toEqual({ message: "bad", traceId: "T" });
  });
  it("attaches steps to the matching trace", () => {
    let s = chatReducer(initialState, { type: "load", sessionId: "S",
      messages: [{ id: "a", role: "assistant", text: "x", traceId: "T" }] });
    s = chatReducer(s, { type: "steps", traceId: "T", steps: [] });
    expect(s.messages[0].steps).toEqual([]);
  });
});
