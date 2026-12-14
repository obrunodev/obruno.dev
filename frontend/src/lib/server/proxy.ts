import { NextResponse } from "next/server";

import {
  buildBackendHeaders,
  getBackendBaseUrl,
  getOrCreateVisitorId,
  VISITOR_COOKIE_NAME,
  visitorCookieOptions,
} from "./backend";
import { verifyRecaptchaToken } from "./recaptcha";

export async function proxyAgentSseRequest(params: {
  backendPath: string;
  action: string;
  recaptchaToken?: string;
  payload: Record<string, unknown>;
  signal?: AbortSignal;
}): Promise<Response> {
  const captcha = await verifyRecaptchaToken(params.recaptchaToken, params.action);
  if (!captcha.ok) {
    return NextResponse.json(
      { code: "recaptcha_failed", message: "Anti-bot verification failed." },
      { status: 403 },
    );
  }

  const { visitorId, isNew } = await getOrCreateVisitorId();
  const baseUrl = getBackendBaseUrl();

  let upstream: Response;
  try {
    const headers = await buildBackendHeaders(visitorId);
    upstream = await fetch(`${baseUrl}${params.backendPath}`, {
      method: "POST",
      headers,
      body: JSON.stringify(params.payload),
      cache: "no-store",
      signal: params.signal,
    });
  } catch {
    return NextResponse.json(
      { code: "backend_unreachable", message: "Agent backend temporarily unreachable." },
      { status: 502 },
    );
  }

  if (!upstream.ok) {
    const text = await upstream.text();
    const res = new NextResponse(text || JSON.stringify({ code: "upstream_error" }), {
      status: upstream.status,
      headers: {
        "Content-Type": upstream.headers.get("content-type") || "application/json",
        ...(upstream.headers.get("retry-after")
          ? { "Retry-After": upstream.headers.get("retry-after")! }
          : {}),
      },
    });
    if (isNew) {
      res.cookies.set(VISITOR_COOKIE_NAME, visitorId, visitorCookieOptions());
    }
    return res;
  }

  const resHeaders = new Headers({
    "Content-Type": "text/event-stream; charset=utf-8",
    "Cache-Control": "no-cache, no-transform",
    Connection: "keep-alive",
    "X-Accel-Buffering": "no",
  });

  if (isNew) {
    const opts = visitorCookieOptions();
    const parts = [
      `${VISITOR_COOKIE_NAME}=${visitorId}`,
      `Path=${opts.path}`,
      `Max-Age=${opts.maxAge}`,
      "HttpOnly",
      "SameSite=Lax",
    ];
    if (opts.secure) parts.push("Secure");
    resHeaders.append("Set-Cookie", parts.join("; "));
  }

  return new Response(upstream.body, {
    status: 200,
    headers: resHeaders,
  });
}
