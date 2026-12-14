import { parseSseBuffer, type ParsedSseEvent } from "./sse";
import type {
  AgentMode,
  LeadCreateInput,
  Locale,
  MessageCard,
  SessionDetail,
  SessionSummary,
  ShareRecord,
} from "./types";

declare global {
  interface Window {
    grecaptcha?: {
      enterprise?: {
        ready: (cb: () => void) => void;
        execute: (siteKey: string, options: { action: string }) => Promise<string>;
      };
    };
  }
}

export class ApiHttpError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

function getClientRecaptchaSiteKey(): string {
  if (typeof document !== "undefined") {
    const runtimeKey = document.documentElement.getAttribute("data-recaptcha-key");
    if (runtimeKey) return runtimeKey;
  }
  return process.env.NEXT_PUBLIC_RECAPTCHA_SITE_KEY || "";
}

async function getRecaptchaToken(action: string): Promise<string | undefined> {
  const siteKey = getClientRecaptchaSiteKey();
  if (!siteKey || typeof window === "undefined") return undefined;
  const enterprise = window.grecaptcha?.enterprise;
  if (!enterprise) return undefined;

  return new Promise((resolve) => {
    try {
      enterprise.ready(async () => {
        try {
          const token = await enterprise.execute(siteKey, { action });
          resolve(token);
        } catch {
          resolve(undefined);
        }
      });
    } catch {
      resolve(undefined);
    }
  });
}

export interface StreamAgentParams {
  mode: AgentMode;
  text: string;
  locale: Locale;
  sessionId?: string | null;
  caseSlug?: string;
  refinement?: string;
  signal?: AbortSignal;
  onEvent: (ev: ParsedSseEvent) => void;
}

export async function streamAgentTurn(params: StreamAgentParams): Promise<void> {
  const endpointMap: Record<AgentMode, string> = {
    chat: "/api/agent/chat",
    job_fit: "/api/agent/job-fit",
    project_blueprint: "/api/agent/project-blueprint",
  };

  const recaptchaToken = await getRecaptchaToken(params.mode);
  const body =
    params.mode === "job_fit"
      ? {
          job_description: params.text,
          locale: params.locale,
          session_id: params.sessionId ?? undefined,
          recaptcha_token: recaptchaToken,
        }
      : params.mode === "project_blueprint"
        ? {
            project_idea: params.text,
            refinement: params.refinement,
            locale: params.locale,
            session_id: params.sessionId ?? undefined,
            recaptcha_token: recaptchaToken,
          }
        : {
            message: params.text,
            locale: params.locale,
            session_id: params.sessionId ?? undefined,
            case_slug: params.caseSlug,
            recaptcha_token: recaptchaToken,
          };

  const res = await fetch(endpointMap[params.mode], {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: params.signal,
  });

  if (!res.ok) {
    let code = res.status === 429 ? "rate_limited" : "upstream_error";
    let message = `HTTP ${res.status}`;
    try {
      const errJson = (await res.json()) as {
        code?: string;
        message?: string;
        detail?: { code?: string; message?: string } | string;
      };
      if (typeof errJson.detail === "object" && errJson.detail) {
        code = errJson.detail.code ?? code;
        message = errJson.detail.message ?? message;
      } else {
        code = errJson.code ?? code;
        message =
          errJson.message ?? (typeof errJson.detail === "string" ? errJson.detail : message);
      }
    } catch {
      // keep defaults
    }
    throw new ApiHttpError(res.status, code, message);
  }

  if (!res.body) {
    throw new ApiHttpError(502, "empty_stream", "Empty response stream from agent.");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const { events, remainder } = parseSseBuffer(buffer);
      buffer = remainder;
      for (const ev of events) {
        params.onEvent(ev);
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) {
      const { events } = parseSseBuffer(buffer + "\n\n");
      for (const ev of events) {
        params.onEvent(ev);
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export async function listSessions(): Promise<SessionSummary[]> {
  const res = await fetch("/api/sessions", { cache: "no-store" });
  if (!res.ok) return [];
  const data = (await res.json()) as { sessions?: SessionSummary[] };
  return data.sessions ?? [];
}

export async function getSessionDetail(sessionId: string): Promise<SessionDetail | null> {
  const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`, { cache: "no-store" });
  if (!res.ok) return null;
  return (await res.json()) as SessionDetail;
}

export async function clearAllSessions(): Promise<boolean> {
  const res = await fetch("/api/sessions", { method: "DELETE" });
  return res.ok;
}

export async function createShareLink(params: {
  kind: "job_fit" | "project_blueprint";
  locale: Locale;
  card: MessageCard;
  summaryText: string;
}): Promise<ShareRecord> {
  const recaptchaToken = await getRecaptchaToken("share_create");
  const res = await fetch("/api/shares", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      kind: params.kind,
      locale: params.locale,
      card: params.card,
      summary_text: params.summaryText,
      recaptcha_token: recaptchaToken,
    }),
  });
  if (!res.ok) {
    throw new ApiHttpError(res.status, "share_failed", "Could not create share link.");
  }
  return (await res.json()) as ShareRecord;
}

export async function submitLead(
  input: LeadCreateInput,
): Promise<{ lead_id: string; status: string }> {
  const recaptchaToken = await getRecaptchaToken("lead_submit");
  const res = await fetch("/api/leads", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...input, recaptcha_token: recaptchaToken }),
  });
  if (!res.ok) {
    throw new ApiHttpError(res.status, "lead_failed", "Could not submit contact request.");
  }
  return (await res.json()) as { lead_id: string; status: string };
}
