#!/usr/bin/env bash
set -euo pipefail

# Reproducible, idempotent GCP infrastructure bootstrap for obruno.dev
# Usage:
#   PROJECT_ID=obruno-dev-prod BILLING_ACCOUNT=<your-billing-id> ./infra/gcp/setup.sh

PROJECT_ID="${PROJECT_ID:-obruno-dev-prod}"
REGION="${REGION:-southamerica-east1}"
REPO_NAME="${REPO_NAME:-obruno-dev}"
BILLING_ACCOUNT="${BILLING_ACCOUNT:-}"
GCLOUD="${GCLOUD:-$(command -v gcloud || echo /home/bruno/.local/bin/gcloud)}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> Target project: ${PROJECT_ID} (region: ${REGION})"

if ! "${GCLOUD}" projects describe "${PROJECT_ID}" >/dev/null 2>&1; then
  "${GCLOUD}" projects create "${PROJECT_ID}" --name="obruno dev"
fi

if [[ -n "${BILLING_ACCOUNT}" ]]; then
  "${GCLOUD}" billing projects link "${PROJECT_ID}" --billing-account="${BILLING_ACCOUNT}"
fi

echo "==> Enabling required GCP APIs..."
"${GCLOUD}" services enable \
  aiplatform.googleapis.com \
  run.googleapis.com \
  firestore.googleapis.com \
  secretmanager.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  cloudtrace.googleapis.com \
  recaptchaenterprise.googleapis.com \
  billingbudgets.googleapis.com \
  iam.googleapis.com \
  --project="${PROJECT_ID}"

echo "==> Creating Artifact Registry repository (${REPO_NAME}) with 3-image cleanup policy..."
if ! "${GCLOUD}" artifacts repositories describe "${REPO_NAME}" --location="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  "${GCLOUD}" artifacts repositories create "${REPO_NAME}" \
    --repository-format=docker \
    --location="${REGION}" \
    --description="obruno.dev container images" \
    --project="${PROJECT_ID}"
fi

"${GCLOUD}" artifacts repositories set-cleanup-policies "${REPO_NAME}" \
  --location="${REGION}" \
  --policy="${SCRIPT_DIR}/cleanup-policy.json" \
  --project="${PROJECT_ID}"

echo "==> Creating Firestore Native database in ${REGION}..."
if ! "${GCLOUD}" firestore databases describe --database="(default)" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  "${GCLOUD}" firestore databases create \
    --database="(default)" \
    --location="${REGION}" \
    --type=firestore-native \
    --project="${PROJECT_ID}"
fi

echo "==> Enabling Firestore 30-day TTL policy on expires_at (including events subcollection)..."
for COLL in sessions events adk_sessions shared_reports rate_limits; do
  "${GCLOUD}" firestore fields ttls update expires_at \
    --collection-group="${COLL}" \
    --enable-ttl \
    --async \
    --project="${PROJECT_ID}" || true
done

echo "==> Creating least-privilege Service Accounts..."
for SA in obruno-agent-sa obruno-web-sa; do
  if ! "${GCLOUD}" iam service-accounts describe "${SA}@${PROJECT_ID}.iam.gserviceaccount.com" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    "${GCLOUD}" iam service-accounts create "${SA}" --display-name="${SA}" --project="${PROJECT_ID}"
  fi
done

echo "==> Binding least-privilege IAM roles..."
for ROLE in roles/aiplatform.user roles/datastore.user roles/cloudtrace.agent roles/logging.logWriter; do
  "${GCLOUD}" projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:obruno-agent-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role="${ROLE}" \
    --condition=None \
    --quiet >/dev/null
done

for ROLE in roles/recaptchaenterprise.agent roles/logging.logWriter; do
  "${GCLOUD}" projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:obruno-web-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role="${ROLE}" \
    --condition=None \
    --quiet >/dev/null
done

echo "==> GCP base provisioning complete!"
