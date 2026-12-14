#!/usr/bin/env bash
set -euo pipefail

# Reproducible deployment of obruno-agent (private) and obruno-web (public) to Cloud Run (southamerica-east1)
PROJECT_ID="${PROJECT_ID:-obruno-dev-prod}"
REGION="${REGION:-southamerica-east1}"
REPO="${REGION}-docker.pkg.dev/${PROJECT_ID}/obruno-dev"
GCLOUD="${GCLOUD:-$(command -v gcloud || echo /home/bruno/.local/bin/gcloud)}"
RECAPTCHA_SITE_KEY="${RECAPTCHA_SITE_KEY:-}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
IMAGE_TAG="${IMAGE_TAG:-$(git -C "${ROOT_DIR}" rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)}"

echo "==> Release tag: ${IMAGE_TAG}"

echo "==> 1/7 Ensuring Firestore 30d TTL on events & adk_sessions..."
for COLL in events adk_sessions; do
  "${GCLOUD}" firestore fields ttls update expires_at \
    --collection-group="${COLL}" \
    --enable-ttl \
    --async \
    --project="${PROJECT_ID}" || true
done

echo "==> 2/7 Tightening IAM: removing unnecessary secretmanager.secretAccessor from obruno-web-sa..."
"${GCLOUD}" projects remove-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:obruno-web-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor" \
  --quiet >/dev/null 2>&1 || true

echo "==> 3/7 Building obruno-agent container (${IMAGE_TAG}) via Cloud Build..."
"${GCLOUD}" builds submit "${ROOT_DIR}/backend" \
  --tag="${REPO}/obruno-agent:${IMAGE_TAG}" \
  --project="${PROJECT_ID}"

echo "==> 4/7 Deploying private obruno-agent Cloud Run service..."
"${GCLOUD}" run deploy obruno-agent \
  --image="${REPO}/obruno-agent:${IMAGE_TAG}" \
  --region="${REGION}" \
  --platform=managed \
  --no-allow-unauthenticated \
  --service-account="obruno-agent-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
  --min-instances=0 \
  --max-instances=3 \
  --cpu-boost \
  --memory=1Gi \
  --cpu=1 \
  --timeout=120 \
  --update-env-vars="APP_ENV=production,GOOGLE_GENAI_USE_VERTEXAI=TRUE,GOOGLE_CLOUD_PROJECT=${PROJECT_ID},GOOGLE_CLOUD_LOCATION=global,MODEL_CONCIERGE=gemini-3.5-flash,MODEL_JOB_FIT=gemini-3.5-flash,MODEL_PROJECT_ARCHITECT=gemini-3.5-flash,MAX_OUTPUT_TOKENS=1536,THINKING_BUDGET=0,STORAGE_BACKEND=firestore,FIRESTORE_DATABASE=(default),SESSION_TTL_DAYS=30,ENABLE_CLOUD_TRACE=true,OTEL_SERVICE_NAME=obruno-agent" \
  --project="${PROJECT_ID}"

echo "==> 5/7 Granting obruno-web-sa roles/run.invoker strictly on obruno-agent..."
"${GCLOUD}" run services add-iam-policy-binding obruno-agent \
  --region="${REGION}" \
  --member="serviceAccount:obruno-web-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
  --role="roles/run.invoker" \
  --project="${PROJECT_ID}" >/dev/null

AGENT_URL="$("${GCLOUD}" run services describe obruno-agent --region="${REGION}" --project="${PROJECT_ID}" --format='value(status.url)')"
echo "    Private obruno-agent URL: ${AGENT_URL}"

echo "==> 6/7 Building obruno-web container (${IMAGE_TAG}) via Cloud Build..."
"${GCLOUD}" builds submit "${ROOT_DIR}/frontend" \
  --tag="${REPO}/obruno-web:${IMAGE_TAG}" \
  --project="${PROJECT_ID}"

echo "==> 7/7 Deploying public obruno-web Cloud Run service..."
WEB_ENV="BACKEND_URL=${AGENT_URL},GCP_PROJECT_ID=${PROJECT_ID},NODE_ENV=production,ALLOW_RECAPTCHA_BYPASS=false"
if [[ -n "${RECAPTCHA_SITE_KEY}" ]]; then
  WEB_ENV="${WEB_ENV},RECAPTCHA_SITE_KEY=${RECAPTCHA_SITE_KEY},REQUIRE_RECAPTCHA=true"
fi

"${GCLOUD}" run deploy obruno-web \
  --image="${REPO}/obruno-web:${IMAGE_TAG}" \
  --region="${REGION}" \
  --platform=managed \
  --allow-unauthenticated \
  --service-account="obruno-web-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
  --min-instances=0 \
  --max-instances=3 \
  --cpu-boost \
  --memory=512Mi \
  --cpu=1 \
  --port=3000 \
  --timeout=120 \
  --update-env-vars="${WEB_ENV}" \
  --project="${PROJECT_ID}"

WEB_URL="$("${GCLOUD}" run services describe obruno-web --region="${REGION}" --project="${PROJECT_ID}" --format='value(status.url)')"

echo "==> Updating obruno-agent ALLOWED_ORIGINS to include ${WEB_URL}..."
"${GCLOUD}" run services update obruno-agent \
  --region="${REGION}" \
  --update-env-vars="ALLOWED_ORIGINS=${WEB_URL}" \
  --project="${PROJECT_ID}" >/dev/null

echo ""
echo "================================================================"
echo "Deployment complete!"
echo "  Public Portfolio (obruno-web):   ${WEB_URL}"
echo "  Private Agent (obruno-agent):    ${AGENT_URL}"
echo "================================================================"
