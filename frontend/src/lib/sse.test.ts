import { describe, expect, it } from "vitest";

import { parseSseBuffer } from "./sse";

describe("parseSseBuffer", () => {
  it("parses multiple SSE events and preserves partial trailing chunks", () => {
    const chunk1 =
      'event: status\ndata: {"stage":"consulting_profile","label":"Consultando..."}\n\n' +
      'event: trace\ndata: {"node_id":"guard_1","kind":"guardrail","status":"done"}\n\n' +
      'event: delta\ndata: {"text":"Ol';

    const first = parseSseBuffer(chunk1);
    expect(first.events).toHaveLength(2);
    expect(first.events[0]).toEqual({
      event: "status",
      data: { stage: "consulting_profile", label: "Consultando..." },
    });
    expect(first.events[1].event).toBe("trace");
    expect(first.remainder).toBe('event: delta\ndata: {"text":"Ol');

    const second = parseSseBuffer(first.remainder + 'á!"}\n\n');
    expect(second.events).toHaveLength(1);
    expect(second.events[0]).toEqual({ event: "delta", data: { text: "Olá!" } });
    expect(second.remainder).toBe("");
  });

  it("handles CRLF line endings and SSE keep-alive comments", () => {
    const raw =
      ": keep-alive\r\n\r\n" +
      'event: done\r\ndata: {"session_id":"sess_1","total_latency_ms":910}\r\n\r\n';
    const { events } = parseSseBuffer(raw);
    expect(events).toHaveLength(1);
    expect(events[0].event).toBe("done");
    expect(events[0].data.session_id).toBe("sess_1");
  });
});
