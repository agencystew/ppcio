# Connect Google Ads to claude.ai or ChatGPT, live and read-only

This puts Google's own Google Ads MCP server (`googleads/google-ads-mcp`) on Cloud Run in **your** Google
Cloud project. Your Google Ads data goes from Google to your server to your AI app. PPC.io never sees it.

It takes about 10 minutes. Two steps are yours to click: making the Google sign-in client, and
applying for Explorer access.

## What you need

- A Google Cloud project with billing on. Google's free tiers usually cover one team's use.
- **Explorer access** for that project on the Google Ads API. Since September 2026 Google needs no
  developer token, only this. A new project starts at Test access, which reads test accounts only.
  With Test access every question fails with "The Google Cloud project is only approved for use with
  test accounts". Apply in the Cloud Console: Google Ads API, Access levels, Apply for access. Google
  reviews it automatically, usually in minutes, but has refused some new projects since October 2026.
  Source: https://developers.google.com/google-ads/api/docs/api-policy/access-levels

## Run it

In the terminal below, run:

```sh
bash plugins/ppcio/core/cloud-run/deploy_google_ads_mcp.sh
```

It asks for your project if Cloud Shell has none set, shows you the one screen to make the sign-in
client, then builds and deploys the server and prints your connector address.

## Then

- **claude.ai:** Settings, Connectors, Add custom connector. Paste the address and click Connect.
- **ChatGPT (web):** chatgpt.com/plugins, click +, Add custom MCP server. Paste the address, set
  Authentication to OAuth, click Create as a plugin, then install it.

Ask PPC.io "Run my Monday check". It reads the account live.

## Remove it

`gcloud run services delete ppcio-google-ads --region us-central1`
