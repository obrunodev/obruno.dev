/**
 * Server-side invisible GCP reCAPTCHA Enterprise verifier.
 * - Fails CLOSED in production whenever RECAPTCHA_SITE_KEY is configured or metadata fails.
 * - Verifies both tokenProperties.valid and tokenProperties.action === expectedAction.
 * - Caches GCP metadata OAuth2 access token with a 5s timeout.
 */

interface CachedAccessToken {
  token: string;
  expiresAt: number;
}

let cachedAccessToken: CachedAccessToken | null = null;

export function getRuntimeRecaptchaSiteKey(): string {
  return (
    process.env.RECAPTCHA_SITE_KEY ||
    process.env.NEXT_PUBLIC_RECAPTCHA_SITE_KEY ||
    ""
  ).trim();
}

async function getMetadataAccessToken(): Promise<string> {
  const now = Date.now();
  if (cachedAccessToken && cachedAccessToken.expiresAt > now) {
    return cachedAccessToken.token;
  }

  const res = await fetch(
    "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
    {
      headers: { "Metadata-Flavor": "Google" },
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    },
  );
  if (!res.ok) {
    throw new Error(`Metadata OAuth token failed (${res.status})`);
  }

  const data = (await res.json()) as { access_token: string; expires_in?: number };
  const ttlSec = Math.max(60, (data.expires_in ?? 3000) - 300);
  cachedAccessToken = {
    token: data.access_token,
    expiresAt: now + ttlSec * 1000,
  };
  return data.access_token;
}

export async function verifyRecaptchaToken(
  token: string | undefined,
  expectedAction: string,
): Promise<{ ok: boolean; reason?: string }> {
  const siteKey = getRuntimeRecaptchaSiteKey();
  const projectId = (process.env.GCP_PROJECT_ID || "").trim();
  const allowDevBypass =
    process.env.NODE_ENV !== "production" && process.env.ALLOW_RECAPTCHA_BYPASS === "true";

  if (allowDevBypass) {
    return { ok: true };
  }

  // If siteKey is intentionally not configured yet in an early staging/prod test, fail closed ONLY if strict mode is set
  if (!siteKey) {
    if (process.env.REQUIRE_RECAPTCHA === "true") {
      return { ok: false, reason: "recaptcha_not_configured" };
    }
    return { ok: true };
  }

  if (!projectId) {
    return { ok: false, reason: "missing_gcp_project_id" };
  }

  if (!token) {
    return { ok: false, reason: "missing_recaptcha_token" };
  }

  try {
    const accessToken = await getMetadataAccessToken();

    const assessRes = await fetch(
      `https://recaptchaenterprise.googleapis.com/v1/projects/${encodeURIComponent(projectId)}/assessments`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${accessToken}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          event: {
            token,
            siteKey,
            expectedAction,
          },
        }),
        cache: "no-store",
        signal: AbortSignal.timeout(5000),
      },
    );

    if (!assessRes.ok) {
      return { ok: false, reason: "recaptcha_assessment_failed" };
    }

    const data = (await assessRes.json()) as {
      tokenProperties?: { valid?: boolean; action?: string };
      riskAnalysis?: { score?: number };
    };

    if (!data.tokenProperties?.valid) {
      return { ok: false, reason: "invalid_recaptcha_token" };
    }

    if (data.tokenProperties.action !== expectedAction) {
      return { ok: false, reason: "recaptcha_action_mismatch" };
    }

    const score = data.riskAnalysis?.score ?? 0;
    if (score < 0.3) {
      return { ok: false, reason: "low_recaptcha_score" };
    }

    return { ok: true };
  } catch {
    return { ok: false, reason: "recaptcha_verification_error" };
  }
}
