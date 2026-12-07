#!/usr/bin/env bash
# PPC.io: put Google's own Google Ads MCP server on Cloud Run, in YOUR Google Cloud project, read-only.
# Then add it to claude.ai or ChatGPT as a custom connector, and PPC.io reads your account live.
#
# Run it in Google Cloud Shell (it is already signed in to your Google account):
#   bash deploy_google_ads_mcp.sh [PROJECT_ID]
#
# What it does, in order. Nothing here touches a Google Ads account.
#   1. Checks the project has billing on, and turns on the 6 Google Cloud services it needs.
#   2. Works out the server's address before it exists, so you make the sign-in client once.
#   3. Asks for that sign-in client's ID and secret (one screen in the Cloud console, linked below).
#   4. Keeps the secret and a random signing key in Secret Manager, never in a file or the settings.
#   5. Builds googleads/google-ads-mcp at a pinned commit with only the read tools on (search,
#      account list, field help). The tools that change assets and labels are off.
#   6. Deploys it to Cloud Run (scales to zero when idle), checks it answers, and prints the
#      connector address to paste into claude.ai or ChatGPT.
#
# Each person who connects signs in with Google and sees only the Google Ads accounts they can see.
# Run it again at any time: every step checks what exists first.
# Options (environment): REGION (default us-central1), SERVICE (default ppcio-google-ads),
# CLIENT_ID and CLIENT_SECRET (skip the prompts), LOGIN_CUSTOMER_ID (your manager account, optional),
# DRY_RUN=1 (print the commands, change nothing).
set -euo pipefail

UPSTREAM_REPO="https://github.com/googleads/google-ads-mcp.git"
UPSTREAM_COMMIT="c4fd32e9b9dbfce0a4a119c43be3a72704fddb36"  # 1 Dec 2026, v0.0.6. Tested by PPC.io 6 Dec 2026.
REGION="${REGION:-us-central1}"
SERVICE="${SERVICE:-ppcio-google-ads}"
SECRET_OAUTH="${SERVICE}-oauth-secret"
SECRET_JWT="${SERVICE}-jwt-key"

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
run() { if [ "${DRY_RUN:-0}" = 1 ]; then printf '  DRY RUN: %s\n' "$*"; else "$@"; fi; }
die() { printf '\nStopped: %s\n' "$*" >&2; exit 1; }

command -v gcloud >/dev/null || die "gcloud is not installed. Open Google Cloud Shell (shell.cloud.google.com) and run this there."
PROJECT="${1:-${PROJECT:-$(gcloud config get-value project 2>/dev/null || true)}}"
[ -n "$PROJECT" ] || die "Name your Google Cloud project: bash deploy_google_ads_mcp.sh YOUR_PROJECT_ID"
gcloud config set project "$PROJECT" >/dev/null 2>&1 || true

say "1/6 Checking project $PROJECT"
NUMBER="$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')" || die "Cannot read project $PROJECT. Check the ID and that you own it."
BILLING="$(gcloud billing projects describe "$PROJECT" --format='value(billingEnabled)' 2>/dev/null || echo unknown)"
if [ "$BILLING" != "True" ]; then
  echo "Billing is not on for $PROJECT. Cloud Run needs it, even when the free tier covers the use."
  echo "Turn it on here, then run this again: https://console.cloud.google.com/billing/linkedaccount?project=$PROJECT"
  [ "${DRY_RUN:-0}" = 1 ] || exit 1
fi
run gcloud services enable googleads.googleapis.com run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com firestore.googleapis.com secretmanager.googleapis.com --project "$PROJECT"

say "2/6 The server's address"
# Cloud Run gives a service a fixed address from its name, project number and region.
URL="https://${SERVICE}-${NUMBER}.${REGION}.run.app"
echo "It will be: $URL"

say "3/6 The Google sign-in client"
if [ -z "${CLIENT_ID:-}" ] || [ -z "${CLIENT_SECRET:-}" ]; then
  cat <<TXT
Make one sign-in client (about 2 minutes). This is the only step a script cannot do for you.
  a. Open https://console.cloud.google.com/auth/overview?project=$PROJECT
     If it says Get started: name the app "Google Ads for PPC.io", pick your email, then Audience.
     Audience: Internal if you use Google Workspace and only your team will connect. Otherwise External,
     then click Publish app. (In Testing, Google ends every sign-in after 7 days.)
  b. Open https://console.cloud.google.com/auth/clients/create?project=$PROJECT
     Application type: Web application. Name: PPC.io Google Ads.
     Authorised redirect URIs, Add URI: $URL/auth/callback
     Click Create, then copy the Client ID and the Client secret.
TXT
  read -r -p "Client ID: " CLIENT_ID
  read -r -s -p "Client secret (hidden): " CLIENT_SECRET; echo
fi
[[ "$CLIENT_ID" == *.apps.googleusercontent.com ]] || die "That Client ID does not end in .apps.googleusercontent.com."
[ -n "$CLIENT_SECRET" ] || die "The client secret is empty."

say "4/6 Keeping the secrets in Secret Manager"
put_secret() {  # name, value from stdin
  if gcloud secrets describe "$1" --project "$PROJECT" >/dev/null 2>&1; then
    run gcloud secrets versions add "$1" --data-file=- --project "$PROJECT" >/dev/null
  else
    run gcloud secrets create "$1" --replication-policy=automatic --data-file=- --project "$PROJECT" >/dev/null
  fi
}
printf '%s' "$CLIENT_SECRET" | put_secret "$SECRET_OAUTH"
if ! gcloud secrets describe "$SECRET_JWT" --project "$PROJECT" >/dev/null 2>&1; then
  head -c 48 /dev/urandom | base64 | tr -d '\n' | put_secret "$SECRET_JWT"
fi
SA="${NUMBER}-compute@developer.gserviceaccount.com"
for s in "$SECRET_OAUTH" "$SECRET_JWT"; do
  run gcloud secrets add-iam-policy-binding "$s" --member "serviceAccount:$SA" \
    --role roles/secretmanager.secretAccessor --project "$PROJECT" >/dev/null
done
# Sign-ins are kept in Firestore, so they survive a restart. Free tier covers this.
if ! gcloud firestore databases describe --database='(default)' --project "$PROJECT" >/dev/null 2>&1; then
  run gcloud firestore databases create --database='(default)' --location="$REGION" --type=firestore-native --project "$PROJECT"
fi
run gcloud projects add-iam-policy-binding "$PROJECT" --member "serviceAccount:$SA" --role roles/datastore.user \
  --condition=None >/dev/null

say "5/6 Building Google's server, read-only"
WORK="$(mktemp -d)"
git clone -q "$UPSTREAM_REPO" "$WORK/src"
git -C "$WORK/src" checkout -q "$UPSTREAM_COMMIT"
cat > "$WORK/src/tools_config.yaml" <<'YAML'
# PPC.io: read-only. Search (GAQL), the account list and field help. Nothing that changes an account.
namespaces:
  customers: true
  search: true
  metadata: true
  labels: false
  assets: false
YAML
# Firestore keeps sign-ins across restarts; the tools file above is the one the server loads.
sed -i.bak 's#RUN uv pip install --system \.#RUN uv pip install --system ".[firestore]"\nENV GOOGLE_ADS_MCP_TOOLS_CONFIG=/app/tools_config.yaml#' "$WORK/src/Dockerfile"
grep -q 'GOOGLE_ADS_MCP_TOOLS_CONFIG=/app/tools_config.yaml' "$WORK/src/Dockerfile" || die "Google changed its Dockerfile; tell support@ppc.io."

say "6/6 Deploying to Cloud Run (the first build takes about 4 minutes)"
ENVS="GOOGLE_CLOUD_PROJECT=$PROJECT,GOOGLE_ADS_MCP_OAUTH_CLIENT_ID=$CLIENT_ID,GOOGLE_ADS_MCP_BASE_URL=$URL"
ENVS="$ENVS,GOOGLE_ADS_MCP_STORAGE_TYPE=firestore,GOOGLE_ADS_MCP_STORAGE_FIRESTORE_PROJECT=$PROJECT"
[ -n "${LOGIN_CUSTOMER_ID:-}" ] && ENVS="$ENVS,GOOGLE_ADS_LOGIN_CUSTOMER_ID=${LOGIN_CUSTOMER_ID//-/}"
run gcloud run deploy "$SERVICE" --source "$WORK/src" --region "$REGION" --project "$PROJECT" \
  --allow-unauthenticated --min-instances 0 --max-instances 2 --memory 512Mi --quiet \
  --set-env-vars "$ENVS" \
  --set-secrets "GOOGLE_ADS_MCP_OAUTH_CLIENT_SECRET=${SECRET_OAUTH}:latest,GOOGLE_ADS_MCP_JWT_SIGNING_KEY=${SECRET_JWT}:latest"

if [ "${DRY_RUN:-0}" != 1 ]; then
  # The address anyone can reach shows only sign-in information. Without a Google sign-in, /mcp answers 401.
  meta="$(curl -fsS "$URL/.well-known/oauth-protected-resource/mcp" || true)"
  code="$(curl -s -o /dev/null -w '%{http_code}' -X POST "$URL/mcp" -H 'content-type: application/json' -d '{}' || true)"
  [[ "$meta" == *"$URL/mcp"* ]] || die "The server did not answer at $URL. See: gcloud run services logs read $SERVICE --region $REGION"
  [ "$code" = 401 ] || die "The server answered $code without a sign-in, not 401. Do not connect it; tell support@ppc.io."
fi
rm -rf "$WORK"

say "Done. Your Google Ads connector address:"
echo "  $URL/mcp"
cat <<TXT

Before you connect: this project needs Explorer access on the Google Ads API. A new project has only
Test access, and every question then fails with "only approved for use with test accounts".
  Open https://console.cloud.google.com/apis/api/googleads.googleapis.com/overview?project=$PROJECT
  then Access levels, Apply for access. Google reviews it automatically, usually in minutes.

claude.ai: Settings, Connectors, Add custom connector. Name: Google Ads. URL: the address above.
  Click Connect, sign in with the Google account that sees your Google Ads accounts, and allow.
ChatGPT (web): open chatgpt.com/plugins, click +, then Add custom MCP server. Paste the address,
  set Authentication to OAuth, click Create as a plugin, then install it and sign in the same way.
All 3 tools are marked read-only, so neither app asks before each read.
Then ask PPC.io: "Run my Monday check". It reads the account live, read-only.

To remove it all later: gcloud run services delete $SERVICE --region $REGION
TXT
