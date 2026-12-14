import crypto from "crypto";
import { cookies, headers } from "next/headers";

export const VISITOR_COOKIE_NAME = "obruno_vid";

interface CachedToken {
  token: string;
  expiresAt: number;
}

const cachedIdTokens = new Map<string, CachedToken>();

export function getBackendBaseUrl(): string {
  return (process.env.BACKEND_URL || "http://127.0.0.1:8080").replace(/\/+$/, "");
}

function isLocalBackend(url: string): boolean {
  return (
    url.startsWith("http://localhost") ||
    url.startsWith("http://127.0.0.1") ||
    url.startsWith("http://0.0.0.0")
  );
}

/**
 * Fetches an IAM Identity Token from the Cloud Run Metadata Server to invoke the private obruno-agent service.
 * Cached per audience for 45 minutes with a 5s metadata timeout.
 */
export async function getCloudRunIdToken(audience: string): Promise<string | null> {
  if (isLocalBackend(audience)) {
    return null;
  }

  const now = Date.now();
  const cached = cachedIdTokens.get(audience);
  if (cached && cached.expiresAt > now) {
    return cached.token;
  }

  const metadataUrl = `http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity?audience=${encodeURIComponent(audience)}`;
  const res = await fetch(metadataUrl, {
    headers: { "Metadata-Flavor": "Google" },
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });

  if (!res.ok) {
    throw new Error(`Failed to fetch Cloud Run Identity Token (${res.status})`);
  }

  const token = (await res.text()).trim();
  cachedIdTokens.set(audience, {
    token,
    expiresAt: now + 45 * 60 * 1000,
  });
  return token;
}

export async function getOrCreateVisitorId(): Promise<{ visitorId: string; isNew: boolean }> {
  const cookieStore = await cookies();
  const existing = cookieStore.get(VISITOR_COOKIE_NAME)?.value;
  if (existing && /^[a-zA-Z0-9_-]{8,80}$/.test(existing)) {
    return { visitorId: existing, isNew: false };
  }
  const generated = `vis_${crypto.randomBytes(12).toString("hex")}`;
  return { visitorId: generated, isNew: true };
}

export function visitorCookieOptions() {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: 60 * 60 * 24 * 30,
  };
}

/**
 * Extracts the trusted client IP appended by Google Frontend (Cloud Run GFE appends rightmost).
 */
function extractTrustedClientIp(xff: string | null): string | null {
  if (!xff) return null;
  const parts = xff
    .split(",")
    .map((p) => p.trim())
    .filter(Boolean);
  if (parts.length === 0) return null;
  const rightmost = parts[parts.length - 1];
  return /^[0-9a-fA-F:.]{3,45}$/.test(rightmost) ? rightmost : null;
}

export async function buildBackendHeaders(visitorId?: string): Promise<Headers> {
  const baseUrl = getBackendBaseUrl();
  const outHeaders = new Headers({
    "Content-Type": "application/json",
  });

  if (visitorId) {
    outHeaders.set("X-Visitor-Id", visitorId);
  }

  try {
    const reqHeaders = await headers();
    const trustedIp = extractTrustedClientIp(reqHeaders.get("x-forwarded-for"));
    if (trustedIp) {
      outHeaders.set("X-Client-Ip", trustedIp);
    }
  } catch {
    // headers() unavailable outside request scope
  }

  const idToken = await getCloudRunIdToken(baseUrl);
  if (idToken) {
    outHeaders.set("Authorization", `Bearer ${idToken}`);
  }

  return outHeaders;
}
