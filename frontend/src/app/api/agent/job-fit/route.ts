import { NextResponse } from "next/server";
import { z } from "zod";

import { proxyAgentSseRequest } from "@/lib/server/proxy";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const SAFE_ID_RE = /^[a-zA-Z0-9_-]{8,80}$/;

const JobFitBodySchema = z.object({
  job_description: z.string().min(10).max(4000),
  locale: z.enum(["pt-BR", "en"]).default("pt-BR"),
  session_id: z.string().regex(SAFE_ID_RE).optional(),
  recaptcha_token: z.string().optional(),
});

export async function POST(request: Request) {
  const raw = await request.json().catch(() => null);
  const parsed = JobFitBodySchema.safeParse(raw);
  if (!parsed.success) {
    return NextResponse.json(
      { code: "validation_error", message: "Invalid job description (10 to 4000 chars)." },
      { status: 400 },
    );
  }

  const { recaptcha_token, ...payload } = parsed.data;
  return proxyAgentSseRequest({
    backendPath: "/api/v1/studio/job-fit",
    action: "job_fit",
    recaptchaToken: recaptcha_token,
    payload,
    signal: request.signal,
  });
}
