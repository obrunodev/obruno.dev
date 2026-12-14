import { NextResponse } from "next/server";
import { z } from "zod";

import { proxyAgentSseRequest } from "@/lib/server/proxy";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const SAFE_ID_RE = /^[a-zA-Z0-9_-]{8,80}$/;

const ChatBodySchema = z.object({
  message: z.string().min(1).max(1000),
  current_section: z.enum(["top", "projects", "contact"]).optional(),
  locale: z.enum(["pt-BR", "en"]).default("pt-BR"),
  session_id: z.string().regex(SAFE_ID_RE).optional(),
  case_slug: z.enum(["g30", "epigene", "primo", "obruno"]).optional(),
  recaptcha_token: z.string().optional(),
});

export async function POST(request: Request) {
  const raw = await request.json().catch(() => null);
  const parsed = ChatBodySchema.safeParse(raw);
  if (!parsed.success) {
    return NextResponse.json(
      { code: "validation_error", message: "Invalid chat request." },
      { status: 400 },
    );
  }

  const { recaptcha_token, ...payload } = parsed.data;
  return proxyAgentSseRequest({
    backendPath: "/api/v1/agent/chat",
    action: "chat",
    recaptchaToken: recaptcha_token,
    payload,
    signal: request.signal,
  });
}
