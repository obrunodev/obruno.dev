#!/usr/bin/env bash
set -euo pipefail

# Parameterized IAM & Budget Alert script (no personal billing IDs committed to Git)
# Usage:
#   PROJECT_ID=obruno-dev-prod BILLING_ACCOUNT=<billing-id> ./infra/gcp/bind-iam-and-budget.sh

PROJECT_ID="${PROJECT_ID:-obruno-dev-prod}"
BILLING_ACCOUNT="${BILLING_ACCOUNT:?Set BILLING_ACCOUNT env var}"
GCLOUD="${GCLOUD:-$(command -v gcloud || echo /home/bruno/.local/bin/gcloud)}"

PROJECT_NUM="$("${GCLOUD}" projects describe "${PROJECT_ID}" --format='value(projectNumber)')"

echo "==> Binding least-privilege IAM roles to obruno-agent-sa..."
for ROLE in \
  roles/aiplatform.user \
  roles/datastore.user \
  roles/cloudtrace.agent \
  roles/logging.logWriter; do
  "${GCLOUD}" projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:obruno-agent-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role="${ROLE}" \
    --condition=None \
    --quiet >/dev/null
done

echo "==> Binding least-privilege IAM roles to obruno-web-sa..."
for ROLE in \
  roles/recaptchaenterprise.agent \
  roles/logging.logWriter; do
  "${GCLOUD}" projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:obruno-web-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role="${ROLE}" \
    --condition=None \
    --quiet >/dev/null
done

echo "==> Ensuring Cloud Build default service account can push to Artifact Registry..."
for ROLE in roles/artifactregistry.writer roles/logging.logWriter; do
  "${GCLOUD}" projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${PROJECT_NUM}-compute@developer.gserviceaccount.com" \
    --role="${ROLE}" \
    --condition=None \
    --quiet >/dev/null || true
done

echo "==> Creating GCP Billing Budget Alert (150 BRL, thresholds 50%/80%/100%)..."
if ! "${GCLOUD}" billing budgets list --billing-account="${BILLING_ACCOUNT}" --format="value(displayName)" | grep -qx "obruno-dev-monthly-guardrail"; then
  "${GCLOUD}" billing budgets create \
    --billing-account="${BILLING_ACCOUNT}" \
    --display-name="obruno-dev-monthly-guardrail" \
    --budget-amount=150BRL \
    --filter-projects="projects/${PROJECT_NUM}" \
    --threshold-rule=percent=0.5 \
    --threshold-rule=percent=0.8 \
    --threshold-rule=percent=1.0
else
  echo "Budget obruno-dev-monthly-guardrail already exists."
fi

echo "==> Done!"
