import { NextResponse } from "next/server";
import { z } from "zod";

import { buildBackendHeaders, getBackendBaseUrl } from "@/lib/server/backend";
import { verifyRecaptchaToken } from "@/lib/server/recaptcha";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const LeadSchema = z.object({
  name: z.string().min(2).max(120),
  contact: z.string().min(4).max(160),
  contact_channel: z.enum(["email", "whatsapp", "other"]).default("other"),
  message: z.string().max(3000).default(""),
  context_type: z.enum(["job_fit", "project", "general"]).default("general"),
  context_summary: z.string().max(2000).optional(),
  client_request_id: z.string().min(8).max(100),
  recaptcha_token: z.string().optional(),
});

export async function POST(request: Request) {
  const raw = await request.json().catch(() => null);
  const parsed = LeadSchema.safeParse(raw);
  if (!parsed.success) {
    return NextResponse.json(
      { code: "validation_error", message: "Invalid contact fields." },
      { status: 400 },
    );
  }

  const { recaptcha_token, ...payload } = parsed.data;
  const captcha = await verifyRecaptchaToken(recaptcha_token, "lead_submit");
  if (!captcha.ok) {
    return NextResponse.json(
      { code: "recaptcha_failed", message: "Anti-bot verification failed." },
      { status: 403 },
    );
  }

  try {
    const headers = await buildBackendHeaders();
    const upstream = await fetch(`${getBackendBaseUrl()}/api/v1/leads`, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    const data = await upstream.json().catch(() => ({}));
    return NextResponse.json(data, { status: upstream.status });
  } catch {
    return NextResponse.json({ code: "backend_unreachable" }, { status: 502 });
  }
}
