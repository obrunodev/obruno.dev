import { NextResponse } from "next/server";
import { z } from "zod";

import { proxyAgentSseRequest } from "@/lib/server/proxy";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const SAFE_ID_RE = /^[a-zA-Z0-9_-]{8,80}$/;

const ProjectBodySchema = z.object({
  project_idea: z.string().min(10).max(2000),
  refinement: z.string().max(1000).optional(),
  locale: z.enum(["pt-BR", "en"]).default("pt-BR"),
  session_id: z.string().regex(SAFE_ID_RE).optional(),
  recaptcha_token: z.string().optional(),
});

export async function POST(request: Request) {
  const raw = await request.json().catch(() => null);
  const parsed = ProjectBodySchema.safeParse(raw);
  if (!parsed.success) {
    return NextResponse.json(
      { code: "validation_error", message: "Invalid project idea (10 to 2000 chars)." },
      { status: 400 },
    );
  }

  const { recaptcha_token, ...payload } = parsed.data;
  return proxyAgentSseRequest({
    backendPath: "/api/v1/studio/project-blueprint",
    action: "project_blueprint",
    recaptchaToken: recaptcha_token,
    payload,
    signal: request.signal,
  });
}
