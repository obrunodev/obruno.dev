import { NextResponse } from "next/server";
import { z } from "zod";

import {
  buildBackendHeaders,
  getBackendBaseUrl,
  getOrCreateVisitorId,
  VISITOR_COOKIE_NAME,
  visitorCookieOptions,
} from "@/lib/server/backend";
import { verifyRecaptchaToken } from "@/lib/server/recaptcha";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const CardSchema = z.object({
  kind: z.enum(["job_fit", "project_blueprint"]),
  title: z.string().min(1).max(160),
  badge: z.string().min(1).max(60),
  badge_tier: z.enum(["ok", "warn", "err", "inv"]),
  left_title: z.string().min(1).max(80),
  left_tier: z.enum(["ok", "warn", "err", "inv"]),
  left_items: z.array(z.string().max(300)).max(10),
  right_title: z.string().min(1).max(80),
  right_tier: z.enum(["ok", "warn", "err", "inv"]),
  right_items: z.array(z.string().max(300)).max(10),
  handoff_summary: z.string().max(600).nullable().optional(),
});

const ShareSchema = z.object({
  kind: z.enum(["job_fit", "project_blueprint"]),
  locale: z.enum(["pt-BR", "en"]).default("pt-BR"),
  card: CardSchema,
  summary_text: z.string().min(1).max(1500),
  recaptcha_token: z.string().optional(),
});

export async function POST(request: Request) {
  const raw = await request.json().catch(() => null);
  const parsed = ShareSchema.safeParse(raw);
  if (!parsed.success) {
    return NextResponse.json({ code: "validation_error" }, { status: 400 });
  }

  const { recaptcha_token, ...payload } = parsed.data;
  const captcha = await verifyRecaptchaToken(recaptcha_token, "share_create");
  if (!captcha.ok) {
    return NextResponse.json(
      { code: "recaptcha_failed", message: "Anti-bot verification failed." },
      { status: 403 },
    );
  }

  const { visitorId, isNew } = await getOrCreateVisitorId();
  try {
    const headers = await buildBackendHeaders(visitorId);
    const upstream = await fetch(`${getBackendBaseUrl()}/api/v1/shares`, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    const data = await upstream.json().catch(() => ({}));
    const res = NextResponse.json(data, { status: upstream.status });
    if (isNew) {
      res.cookies.set(VISITOR_COOKIE_NAME, visitorId, visitorCookieOptions());
    }
    return res;
  } catch {
    return NextResponse.json({ code: "backend_unreachable" }, { status: 502 });
  }
}
