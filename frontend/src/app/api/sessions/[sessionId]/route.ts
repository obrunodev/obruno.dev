import { NextResponse } from "next/server";

import {
  buildBackendHeaders,
  getBackendBaseUrl,
  getOrCreateVisitorId,
} from "@/lib/server/backend";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const SAFE_ID_RE = /^[a-zA-Z0-9_-]{8,80}$/;

export async function GET(
  _request: Request,
  context: { params: Promise<{ sessionId: string }> },
) {
  const { sessionId } = await context.params;
  if (!SAFE_ID_RE.test(sessionId)) {
    return NextResponse.json({ code: "validation_error" }, { status: 400 });
  }
  const { visitorId } = await getOrCreateVisitorId();

  try {
    const headers = await buildBackendHeaders(visitorId);
    const upstream = await fetch(
      `${getBackendBaseUrl()}/api/v1/sessions/${encodeURIComponent(sessionId)}`,
      { method: "GET", headers, cache: "no-store", signal: AbortSignal.timeout(15000) },
    );
    const data = await upstream.json().catch(() => ({}));
    return NextResponse.json(data, { status: upstream.status });
  } catch {
    return NextResponse.json({ code: "backend_unreachable" }, { status: 502 });
  }
}

export async function DELETE(
  _request: Request,
  context: { params: Promise<{ sessionId: string }> },
) {
  const { sessionId } = await context.params;
  if (!SAFE_ID_RE.test(sessionId)) {
    return NextResponse.json({ code: "validation_error" }, { status: 400 });
  }
  const { visitorId } = await getOrCreateVisitorId();

  try {
    const headers = await buildBackendHeaders(visitorId);
    const upstream = await fetch(
      `${getBackendBaseUrl()}/api/v1/sessions/${encodeURIComponent(sessionId)}`,
      { method: "DELETE", headers, cache: "no-store", signal: AbortSignal.timeout(15000) },
    );
    const data = await upstream.json().catch(() => ({}));
    return NextResponse.json(data, { status: upstream.status });
  } catch {
    return NextResponse.json({ code: "backend_unreachable" }, { status: 502 });
  }
}
