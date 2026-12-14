import { NextResponse } from "next/server";

import { buildBackendHeaders, getBackendBaseUrl } from "@/lib/server/backend";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const SAFE_ID_RE = /^[a-zA-Z0-9_-]{8,80}$/;

export async function GET(
  _request: Request,
  context: { params: Promise<{ token: string }> },
) {
  const { token } = await context.params;
  if (!SAFE_ID_RE.test(token)) {
    return NextResponse.json({ code: "validation_error" }, { status: 400 });
  }

  try {
    const headers = await buildBackendHeaders();
    const upstream = await fetch(
      `${getBackendBaseUrl()}/api/v1/shares/${encodeURIComponent(token)}`,
      { method: "GET", headers, cache: "no-store", signal: AbortSignal.timeout(15000) },
    );
    const data = await upstream.json().catch(() => ({}));
    return NextResponse.json(data, { status: upstream.status });
  } catch {
    return NextResponse.json({ code: "backend_unreachable" }, { status: 502 });
  }
}
