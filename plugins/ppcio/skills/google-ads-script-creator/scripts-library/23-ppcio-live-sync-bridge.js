/**
 * PPC.io live data (one account or a manager account). Read-only: it changes nothing in Google Ads.
 *
 * 1. Paste this script into Google Ads > Tools > Bulk actions > Scripts, click Authorise, then Preview.
 * 2. The first run makes a private Google Sheet in your own Drive, named "PPC.io data - <account>",
 *    and prints its link in the log. Only you can open it. Do not share it.
 * 3. Schedule the script daily at 5 AM.
 * 4. In Claude or ChatGPT, connect Google Drive once. PPC.io then reads the sheet through your own
 *    Drive connection. No public link, no Cloud project, no developer token.
 *
 * Tabs (the same files and headers as PPC.io's live data, see core/LIVE-DATA.md):
 * about, campaigns_daily, search_terms, search_terms_30d, search_terms_7d, landing_pages,
 * conversion_actions, bidding, networks, change_history, products (shops only).
 */
var CONFIG = {
  SPREADSHEET_URL: '',          // Leave blank: the first run makes a private sheet and logs its link.
  LOOKBACK_DAYS: 90,
  ACCOUNT_LABEL_FILTER: ''      // Optional for manager accounts, e.g. 'Active'
};

var ST_HEAD = ['Account', 'Campaign', 'Ad group', 'Search term', 'Impressions', 'Clicks', 'Cost', 'Conversions', 'Conv. value'];
var TABS = {
  about: ['Account', 'Customer ID', 'Currency', 'Date from', 'Date to', 'Synced at', 'Notes'],
  campaigns_daily: ['Account', 'Day', 'Campaign ID', 'Campaign', 'Status', 'Channel', 'Budget', 'Impressions',
    'Clicks', 'Cost', 'Conversions', 'Conv. value', 'Search lost IS (budget)', 'Search lost IS (rank)'],
  search_terms: ST_HEAD,
  search_terms_30d: ST_HEAD,
  search_terms_7d: ST_HEAD,
  landing_pages: ['Account', 'Campaign', 'Landing page', 'Clicks', 'Cost', 'Conversions', 'Conv. value'],
  conversion_actions: ['Account', 'Conversion action', 'Type', 'Category', 'Primary', 'Counted', 'Counting',
    'Call length (s)', 'Conversions', 'All conversions'],
  bidding: ['Account', 'Campaign', 'Channel', 'Bid strategy', 'Shared strategy', 'Max CPC limit'],
  networks: ['Account', 'Campaign', 'Campaign type', 'Network', 'Cost', 'Clicks', 'Conversions'],
  products: ['Account', 'Item ID', 'Product title', 'Campaign', 'Impr.', 'Clicks', 'Cost', 'Conversions', 'Conv. value'],
  change_history: ['Account', 'Date & time', 'User', 'Campaign', 'Changes']
};

function main() {
  var ss = openSheet();
  var out = {};
  for (var t in TABS) out[t] = [];
  if (typeof AdsManagerApp !== 'undefined') {
    var selector = AdsManagerApp.accounts();
    if (CONFIG.ACCOUNT_LABEL_FILTER) {
      selector = selector.withCondition("LabelNames CONTAINS '" + CONFIG.ACCOUNT_LABEL_FILTER + "'");
    }
    var it = selector.get();
    while (it.hasNext()) {
      AdsManagerApp.select(it.next());
      collectAccount(out);
    }
  } else {
    collectAccount(out);
  }
  for (var name in TABS) writeTab(ss, name, TABS[name], out[name]);
  Logger.log('PPC.io live data written to ' + ss.getUrl() + ' (' + out.campaigns_daily.length + ' campaign-days, ' +
    out.search_terms.length + ' search terms).');
}

function openSheet() {
  if (CONFIG.SPREADSHEET_URL) return SpreadsheetApp.openByUrl(CONFIG.SPREADSHEET_URL);
  // Remember the sheet between runs, so the schedule keeps writing to the same one.
  var props = PropertiesService.getScriptProperties();
  var id = props.getProperty('PPCIO_SHEET_ID');
  if (id) {
    try { return SpreadsheetApp.openById(id); } catch (e) { /* deleted: make a new one */ }
  }
  var ss = SpreadsheetApp.create('PPC.io data - ' + AdsApp.currentAccount().getName());
  props.setProperty('PPCIO_SHEET_ID', ss.getId());
  Logger.log('Made a private sheet in your Drive: ' + ss.getUrl());
  return ss;
}

function ymd(d, tz) { return Utilities.formatDate(d, tz, 'yyyy-MM-dd'); }

function money(micros) { return Number((micros || 0) / 1000000).toFixed(2); }

// Blank, not 0, when Google gives no share (Performance Max, Display): a 0 reads as "lost nothing".
function share(v) { return (v === undefined || v === null || v === '') ? '' : Number(v * 100).toFixed(1); }

function rows(query) {
  var res = [];
  var it = AdsApp.search(query);
  while (it.hasNext()) res.push(it.next());
  return res;
}

function collectAccount(out) {
  var acct = AdsApp.currentAccount();
  var name = acct.getName();
  var tz = acct.getTimeZone();
  // End on yesterday in the account's time zone: today is half a day and looks like a drop.
  var end = new Date(new Date().getTime() - 86400000);
  var from = ymd(new Date(end.getTime() - (CONFIG.LOOKBACK_DAYS - 1) * 86400000), tz);
  var to = ymd(end, tz);
  var dr = "segments.date BETWEEN '" + from + "' AND '" + to + "'";
  var notes = [];

  rows('SELECT segments.date, campaign.id, campaign.name, campaign.status, campaign.advertising_channel_type, ' +
    'campaign_budget.amount_micros, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, ' +
    'metrics.conversions_value, metrics.search_budget_lost_impression_share, metrics.search_rank_lost_impression_share ' +
    'FROM campaign WHERE ' + dr + " AND campaign.status != 'REMOVED'").forEach(function (r) {
    out.campaigns_daily.push([name, r.segments.date, r.campaign.id, r.campaign.name, r.campaign.status,
      r.campaign.advertisingChannelType, money(r.campaignBudget.amountMicros), Number(r.metrics.impressions || 0),
      Number(r.metrics.clicks || 0), money(r.metrics.costMicros), Number(r.metrics.conversions || 0).toFixed(2),
      Number(r.metrics.conversionsValue || 0).toFixed(2), share(r.metrics.searchBudgetLostImpressionShare),
      share(r.metrics.searchRankLostImpressionShare)]);
  });

  // Search terms over the whole window and the last 30 and 7 days, so a weekly report never shows
  // 90 days of searches under its own dates.
  [['search_terms', from], ['search_terms_30d', ymd(new Date(end.getTime() - 29 * 86400000), tz)],
   ['search_terms_7d', ymd(new Date(end.getTime() - 6 * 86400000), tz)]].forEach(function (p) {
    rows('SELECT campaign.name, ad_group.name, search_term_view.search_term, metrics.impressions, metrics.clicks, ' +
      'metrics.cost_micros, metrics.conversions, metrics.conversions_value FROM search_term_view ' +
      "WHERE segments.date BETWEEN '" + p[1] + "' AND '" + to + "' AND metrics.cost_micros > 0 " +
      'ORDER BY metrics.cost_micros DESC LIMIT 2500').forEach(function (r) {
      out[p[0]].push([name, r.campaign.name, r.adGroup.name, r.searchTermView.searchTerm,
        Number(r.metrics.impressions || 0), Number(r.metrics.clicks || 0), money(r.metrics.costMicros),
        Number(r.metrics.conversions || 0).toFixed(2), Number(r.metrics.conversionsValue || 0).toFixed(2)]);
    });
  });

  rows('SELECT campaign.name, landing_page_view.unexpanded_final_url, metrics.clicks, metrics.cost_micros, ' +
    'metrics.conversions, metrics.conversions_value FROM landing_page_view WHERE ' + dr +
    ' AND metrics.cost_micros > 0 ORDER BY metrics.cost_micros DESC LIMIT 500').forEach(function (r) {
    out.landing_pages.push([name, r.campaign.name, r.landingPageView.unexpandedFinalUrl, Number(r.metrics.clicks || 0),
      money(r.metrics.costMicros), Number(r.metrics.conversions || 0).toFixed(2),
      Number(r.metrics.conversionsValue || 0).toFixed(2)]);
  });

  // Each check below is optional: a query Google refuses is noted on the about tab, never guessed.
  try {
    var counts = {};
    rows('SELECT segments.conversion_action, metrics.conversions, metrics.all_conversions FROM customer WHERE ' + dr)
      .forEach(function (r) {
        var id = String(r.segments.conversionAction).split('/').pop();
        var c = counts[id] || [0, 0];
        c[0] += Number(r.metrics.conversions || 0);
        c[1] += Number(r.metrics.allConversions || 0);
        counts[id] = c;
      });
    rows('SELECT conversion_action.id, conversion_action.name, conversion_action.type, conversion_action.category, ' +
      'conversion_action.primary_for_goal, conversion_action.counting_type, conversion_action.phone_call_duration_seconds, ' +
      "conversion_action.include_in_conversions_metric FROM conversion_action WHERE conversion_action.status = 'ENABLED'")
      .forEach(function (r) {
        var a = r.conversionAction;
        var got = counts[String(a.id)] || [0, 0];
        var isCall = String(a.type).toUpperCase().indexOf('CALL') >= 0;
        out.conversion_actions.push([name, a.name, a.type, a.category, a.primaryForGoal ? 'Yes' : 'No',
          a.includeInConversionsMetric ? 'Yes' : 'No', a.countingType, isCall ? (a.phoneCallDurationSeconds || '') : '',
          got[0].toFixed(2), got[1].toFixed(2)]);
      });
  } catch (e) { notes.push('Conversion setup not read: ' + e); }

  try {
    // A shared (portfolio) strategy keeps its limit on the strategy, not the campaign. Read those too,
    // and write "unknown" when one cannot be read, so the check never calls a set limit missing.
    var shared = {};
    try {
      rows('SELECT bidding_strategy.resource_name, bidding_strategy.name, ' +
        'bidding_strategy.target_spend.cpc_bid_ceiling_micros, bidding_strategy.maximize_conversions.cpc_bid_ceiling_micros, ' +
        'bidding_strategy.target_cpa.cpc_bid_ceiling_micros, bidding_strategy.target_roas.cpc_bid_ceiling_micros ' +
        'FROM bidding_strategy').forEach(function (r) {
        var b = r.biddingStrategy, c = 0;
        ['targetSpend', 'maximizeConversions', 'targetCpa', 'targetRoas'].forEach(function (k) {
          if (!c && b[k] && b[k].cpcBidCeilingMicros) c = b[k].cpcBidCeilingMicros;
        });
        shared[b.resourceName] = { name: b.name, ceil: c };
      });
    } catch (e) { notes.push('Shared bid strategies not read: ' + e); }
    rows('SELECT campaign.name, campaign.advertising_channel_type, campaign.bidding_strategy_type, ' +
      "campaign.bidding_strategy, campaign.target_spend.cpc_bid_ceiling_micros FROM campaign WHERE campaign.status = 'ENABLED'").forEach(function (r) {
      var strat = String(r.campaign.biddingStrategyType).replace('TARGET_SPEND', 'MAXIMIZE_CLICKS');
      var res = r.campaign.biddingStrategy, sName = '', limit;
      if (res) {
        var s = shared[res];
        sName = s ? s.name : '';
        limit = s ? money(s.ceil) : 'unknown';
      } else {
        limit = money(r.campaign.targetSpend ? r.campaign.targetSpend.cpcBidCeilingMicros : 0);
      }
      out.bidding.push([name, r.campaign.name, r.campaign.advertisingChannelType, strat, sName, limit]);
    });
  } catch (e) { notes.push('Bid strategies not read: ' + e); }

  try {
    var netName = { SEARCH: 'Google search', SEARCH_PARTNERS: 'Search partners', CONTENT: 'Display Network' };
    rows('SELECT campaign.name, campaign.advertising_channel_type, segments.ad_network_type, metrics.cost_micros, ' +
      "metrics.clicks, metrics.conversions FROM campaign WHERE campaign.advertising_channel_type = 'SEARCH' AND " + dr +
      ' AND metrics.impressions > 0').forEach(function (r) {
      var n = String(r.segments.adNetworkType);
      out.networks.push([name, r.campaign.name, r.campaign.advertisingChannelType, netName[n] || n,
        money(r.metrics.costMicros), Number(r.metrics.clicks || 0), Number(r.metrics.conversions || 0).toFixed(2)]);
    });
  } catch (e) { notes.push('Network split not read: ' + e); }

  try {
    // Shops only: sales per product and campaign, for the "products with no sale" check. Same columns as
    // products.csv from google_ads_sync.py. An account with no Shopping or PMax feed writes no rows.
    var prod = {};
    rows('SELECT segments.product_item_id, segments.product_title, campaign.name, metrics.impressions, metrics.clicks, ' +
      'metrics.cost_micros, metrics.conversions, metrics.conversions_value FROM shopping_performance_view WHERE ' + dr +
      ' AND metrics.cost_micros > 0').forEach(function (r) {
      var k = r.segments.productItemId + '|' + r.campaign.name;
      var a = prod[k] || (prod[k] = [r.segments.productItemId, r.segments.productTitle || '', r.campaign.name, 0, 0, 0, 0, 0]);
      a[3] += Number(r.metrics.impressions || 0);
      a[4] += Number(r.metrics.clicks || 0);
      a[5] += Number(r.metrics.costMicros || 0);
      a[6] += Number(r.metrics.conversions || 0);
      a[7] += Number(r.metrics.conversionsValue || 0);
    });
    Object.keys(prod).map(function (k) { return prod[k]; }).sort(function (x, y) { return y[5] - x[5]; })
      .slice(0, 5000).forEach(function (a) {
        out.products.push([name, a[0], a[1], a[2], a[3], a[4], money(a[5]), a[6].toFixed(2), a[7].toFixed(2)]);
      });
  } catch (e) { notes.push('Products not read: ' + e); }

  try {
    // Google keeps 30 days of change events and needs a LIMIT.
    var chFrom = ymd(new Date(end.getTime() - 28 * 86400000), tz);
    rows('SELECT change_event.change_date_time, change_event.user_email, change_event.change_resource_type, ' +
      'change_event.resource_change_operation, change_event.changed_fields, change_event.old_resource, ' +
      'change_event.new_resource, campaign.name FROM change_event ' +
      "WHERE change_event.change_date_time >= '" + chFrom + "' AND change_event.change_date_time <= '" + ymd(new Date(), tz) +
      " 23:59:59' ORDER BY change_event.change_date_time DESC LIMIT 1000").forEach(function (r) {
      var ce = r.changeEvent;
      out.change_history.push([name, ce.changeDateTime, ce.userEmail || '', r.campaign ? r.campaign.name : '',
        describeChange(ce, acct.getCurrencyCode())]);
    });
  } catch (e) { notes.push('Change history not read: ' + e); }

  out.about.push([name, acct.getCustomerId(), acct.getCurrencyCode(), from, to,
    Utilities.formatDate(new Date(), 'UTC', "yyyy-MM-dd'T'HH:mm:ss'Z'"), notes.join(' | ')]);
}

// "UPDATE CAMPAIGN_BUDGET: amount $75.00 to $55.00". Same text as describe_change_event in
// google_ads_sync.py. A new keyword or negative ends with its text, so the checks can read it.
var SIGN = { USD: '$', GBP: '\u00a3', EUR: '\u20ac', AUD: 'A$', CAD: 'C$', NZD: 'NZ$' };
function ceLookup(res, path) {
  for (var k in (res || {})) {
    var cur = res[k], parts = path.split('.');
    for (var i = 0; i < parts.length && cur !== undefined && cur !== null; i++) {
      cur = (typeof cur === 'object' && parts[i] in cur) ? cur[parts[i]] : undefined;
    }
    if (cur !== undefined && cur !== null) return cur;
  }
  return null;
}
function ceValue(v, key, sign) {
  if (v === null || v === undefined || v === '') return 'none';
  if (/Micros$/.test(key)) {
    var n = Number(v) / 1000000;
    if (!isNaN(n)) return sign + n.toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }
  if (Array.isArray(v)) v = v.slice(0, 5).join(', ') + (v.length > 5 ? ' ...' : '');
  else if (typeof v === 'object') v = JSON.stringify(v);
  v = String(v);
  return v.length <= 60 ? v : v.slice(0, 57) + '...';
}
function ceLabel(path) {
  var last = path.split('.').pop().replace(/Micros$/, '');
  return last.replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase();
}
function describeChange(ce, currency) {
  var sign = SIGN[currency] !== undefined ? SIGN[currency] : (currency ? currency + ' ' : '');
  var op = ce.resourceChangeOperation || '', old = ce.oldResource || {}, neu = ce.newResource || {};
  var fields = String(ce.changedFields || '').split(',').map(function (f) { return f.trim(); })
    .filter(function (f) { return f; });
  var parts = [];
  fields.forEach(function (f) {
    if (/resourceName$/.test(f) || f === 'keyword.text' || f === 'keyword.matchType' || f === 'negative') return;
    var a = ceLookup(old, f), b = ceLookup(neu, f);
    if (op === 'UPDATE' && a !== null && JSON.stringify(a) === JSON.stringify(b)) return;
    if (op === 'UPDATE' && (a !== null || b !== null)) parts.push(ceLabel(f) + ' ' + ceValue(a, f, sign) + ' to ' + ceValue(b, f, sign));
    else if (b !== null && op === 'CREATE') return;
    else parts.push(ceLabel(f));
  });
  var text = op + ' ' + (ce.changeResourceType || '') + ': ' + parts.slice(0, 6).join('; ');
  var kw = ceLookup(neu, 'keyword') || ceLookup(old, 'keyword');
  if (kw && kw.text) {
    var neg = ceLookup(neu, 'negative') || ceLookup(old, 'negative');
    var mt = String(kw.matchType || '').toLowerCase();
    text = text.replace(/[: ;]+$/, '') + '; ' + (mt ? mt + ' ' : '') + (neg ? 'negative keyword' : 'keyword') + ': "' + kw.text + '"';
  }
  return text.replace(/[: ]+$/, '');
}

function writeTab(ss, name, headers, data) {
  var sh = ss.getSheetByName(name) || ss.insertSheet(name);
  sh.clearContents();
  sh.getRange(1, 1, 1, headers.length).setValues([headers]);
  if (data.length) sh.getRange(2, 1, data.length, headers.length).setValues(data);
  var first = ss.getSheetByName('Sheet1');
  if (first && ss.getSheets().length > 1 && first.getLastRow() === 0) ss.deleteSheet(first);
}
