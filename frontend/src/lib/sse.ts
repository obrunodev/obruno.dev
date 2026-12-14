export interface ParsedSseEvent {
  event: string;
  data: Record<string, unknown>;
}

/**
 * Pure incremental SSE parser supporting multi-chunk network reads and multi-line data blocks.
 */
export function parseSseBuffer(buffer: string): {
  events: ParsedSseEvent[];
  remainder: string;
} {
  const normalized = buffer.replace(/\r\n/g, "\n");
  const blocks = normalized.split("\n\n");
  const remainder = blocks.pop() ?? "";
  const events: ParsedSseEvent[] = [];

  for (const block of blocks) {
    const trimmed = block.trim();
    if (!trimmed) continue;

    let eventName = "message";
    const dataLines: string[] = [];

    for (const line of trimmed.split("\n")) {
      if (line.startsWith(":")) continue;
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trimStart());
      }
    }

    if (dataLines.length === 0) continue;
    const rawData = dataLines.join("\n");
    try {
      const parsed = JSON.parse(rawData) as unknown;
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
        events.push({ event: eventName, data: parsed as Record<string, unknown> });
      } else {
        events.push({ event: eventName, data: { value: parsed } });
      }
    } catch {
      events.push({ event: eventName, data: { raw: rawData } });
    }
  }

  return { events, remainder };
}
