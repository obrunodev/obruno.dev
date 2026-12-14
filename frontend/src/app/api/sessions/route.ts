import { NextResponse } from "next/server";

import {
  buildBackendHeaders,
  getBackendBaseUrl,
  getOrCreateVisitorId,
  VISITOR_COOKIE_NAME,
  visitorCookieOptions,
} from "@/lib/server/backend";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const { visitorId, isNew } = await getOrCreateVisitorId();

  try {
    const headers = await buildBackendHeaders(visitorId);
    const upstream = await fetch(`${getBackendBaseUrl()}/api/v1/sessions`, {
      method: "GET",
      headers,
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    const data = await upstream.json().catch(() => ({ sessions: [] }));
    const res = NextResponse.json(data, { status: upstream.status });
    if (isNew) {
      res.cookies.set(VISITOR_COOKIE_NAME, visitorId, visitorCookieOptions());
    }
    return res;
  } catch {
    return NextResponse.json({ sessions: [] }, { status: 200 });
  }
}

export async function DELETE() {
  const { visitorId, isNew } = await getOrCreateVisitorId();

  try {
    const headers = await buildBackendHeaders(visitorId);
    const upstream = await fetch(`${getBackendBaseUrl()}/api/v1/sessions`, {
      method: "DELETE",
      headers,
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    const data = await upstream.json().catch(() => ({ deleted_count: 0 }));
    const res = NextResponse.json(data, { status: upstream.status });
    if (isNew) {
      res.cookies.set(VISITOR_COOKIE_NAME, visitorId, visitorCookieOptions());
    }
    return res;
  } catch {
    return NextResponse.json({ code: "backend_unreachable" }, { status: 502 });
  }
}
