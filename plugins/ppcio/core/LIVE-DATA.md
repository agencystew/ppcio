# Reading a live Google Ads connection

Use this when the app can reach the account live. Two routes, both read-only:

- **A Google Ads MCP server** the owner runs with their own Google access: Google's own
  `googleads/google-ads-mcp` in their own Cloud project, or one the person chose. Run the GAQL below
  through its search tool. PPC.io never hosts one for buyers (Google's API policy forbids sharing our access).
- **The PPC.io folder in their own Google Drive**, written daily by the PPC.io Google Ads script
  (connect-data-sources sets it up; the owner pastes it once): one CSV file per report, already named and headed as below. Download
  each file through the app's Google Drive connector (its download tool, not a summary of the file:
  summaries cut long tables) into one folder, then file them with
  `connect-data-sources/scripts/google_ads_sync.py pull-bridge --folder <it> --out-dir data/live`. `about.csv` gives account, currency and dates.

Live data comes first. Use uploaded exports only when there is no connection or the person
uploaded files without being asked.

## Steps

1. Ask which account, if the connector sees more than one. Use read-only tools only. Never change
   anything in the account.
2. Pick one date range for the whole job: the last 90 days to yesterday, unless the job says
   otherwise. Every file below uses the same range, so no figure mixes windows.
3. Pull each report the job needs and save it as a CSV with the exact headers below, in
   `data/live/<account>/`. The job's scripts read these headers. Money is in the account's currency,
   not micros (divide `cost_micros` by 1,000,000). Impression share is a percent. Leave it blank,
   not 0, when Google gives none (Performance Max, Display).
4. Write `data/live/<account>/sync_meta.json`: `{"account_name", "currency_code", "date_from",
   "date_to", "source": "connector"}`.
5. Run the job as written, pointing it at that folder.

If the connector cannot run a report (no GAQL tool, or a field it does not return), say which
check is missing in one line and run the rest. Never fill a gap with a guess.

## Files

| File | Headers | GAQL (when the connector accepts a query) |
|---|---|---|
| `campaigns_daily.csv` | Account, Day, Campaign ID, Campaign, Status, Channel, Budget, Impressions, Clicks, Cost, Conversions, Conv. value, Search lost IS (budget), Search lost IS (rank) | `SELECT segments.date, customer.descriptive_name, customer.currency_code, campaign.id, campaign.name, campaign.status, campaign.advertising_channel_type, campaign_budget.amount_micros, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.conversions_value, metrics.search_budget_lost_impression_share, metrics.search_rank_lost_impression_share FROM campaign WHERE segments.date BETWEEN '<from>' AND '<to>' AND campaign.status != 'REMOVED'` |
| `search_terms.csv` (also `_30d`, `_7d`) | Account, Campaign, Ad group, Search term, Impressions, Clicks, Cost, Conversions, Conv. value | `SELECT campaign.name, ad_group.name, search_term_view.search_term, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.conversions_value FROM search_term_view WHERE segments.date BETWEEN '<from>' AND '<to>' AND metrics.cost_micros > 0 ORDER BY metrics.cost_micros DESC LIMIT 2500` |
| `landing_pages.csv` | Account, Campaign, Landing page, Clicks, Cost, Conversions, Conv. value | `SELECT campaign.name, landing_page_view.unexpanded_final_url, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.conversions_value FROM landing_page_view WHERE segments.date BETWEEN '<from>' AND '<to>' AND metrics.cost_micros > 0` |
| `conversion_actions.csv` | Account, Conversion action, Type, Category, Primary, Counted, Counting, Call length (s), Conversions, All conversions | `SELECT conversion_action.id, conversion_action.name, conversion_action.type, conversion_action.category, conversion_action.primary_for_goal, conversion_action.counting_type, conversion_action.phone_call_duration_seconds, conversion_action.include_in_conversions_metric FROM conversion_action WHERE conversion_action.status = 'ENABLED'`, then counts per action: `SELECT segments.conversion_action, metrics.conversions, metrics.all_conversions FROM customer WHERE segments.date BETWEEN '<from>' AND '<to>'` |
| `bidding.csv` | Account, Campaign, Channel, Bid strategy, Shared strategy, Max CPC limit | `SELECT campaign.name, campaign.advertising_channel_type, campaign.bidding_strategy_type, campaign.bidding_strategy, campaign.target_spend.cpc_bid_ceiling_micros FROM campaign WHERE campaign.status = 'ENABLED'` |
| `products.csv` | Account, Item ID, Product title, Campaign, Impr., Clicks, Cost, Conversions, Conv. value | `SELECT segments.product_item_id, segments.product_title, campaign.name, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.conversions_value FROM shopping_performance_view WHERE segments.date BETWEEN '<from>' AND '<to>' AND metrics.cost_micros > 0` (shops only; summed per product and campaign) |
| `networks.csv` | Account, Campaign, Campaign type, Network, Cost, Clicks, Conversions | `SELECT campaign.name, campaign.advertising_channel_type, segments.ad_network_type, metrics.cost_micros, metrics.clicks, metrics.conversions FROM campaign WHERE campaign.advertising_channel_type = 'SEARCH' AND segments.date BETWEEN '<from>' AND '<to>' AND metrics.impressions > 0` (Network: SEARCH = Google search, SEARCH_PARTNERS = Search partners, CONTENT = Display Network) |
| `days_to_conversion.csv` | Account, Campaign, Days to conversion, Conversions | `SELECT campaign.name, segments.conversion_lag_bucket, metrics.conversions FROM campaign WHERE segments.date BETWEEN '<to minus 120 days>' AND '<to minus 30 days>' AND metrics.conversions > 0` (the account's own lag, ending 30+ days ago so late conversions are in; the Monday check uses it to judge the newest week) |
| `change_history.csv` | Account, Date & time, User, Campaign, Changes | `SELECT change_event.change_date_time, change_event.user_email, change_event.change_resource_type, change_event.resource_change_operation, change_event.changed_fields, campaign.name FROM change_event WHERE change_event.change_date_time >= '<to minus 29 days>' AND change_event.change_date_time <= '<to>' ORDER BY change_event.change_date_time DESC LIMIT 1000` (Google keeps 30 days here) |

Facts the owner gives (target cost per lead, budget, what counts as a lead) are not in Google Ads.
Ask for them once and keep them in the account's memory file (see the job's memory step).

## If every call fails with "only approved for use with test accounts"

The error is `CLOUD_PROJECT_NOT_APPROVED_FOR_PRODUCTION`. The connector works, but its Google Cloud
project has only Test access. Tell the owner, in one line, to apply for Explorer access: Cloud Console,
Google Ads API, Access levels, Apply for access. Do not retry, and do not fall back to guesses.
