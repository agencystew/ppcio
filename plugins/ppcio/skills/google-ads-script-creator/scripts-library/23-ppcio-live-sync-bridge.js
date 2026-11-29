/**
 * PPC.io 60-Second Live Sync Bridge (Single Account OR MCC)
 *
 * Paste into Google Ads -> Tools & Settings -> Bulk Actions -> Scripts,
 * schedule Daily at 5:00 AM, and drop your Google Sheet URL into CONFIG.
 * Works immediately with zero Google Ads API developer token wait!
 */
var CONFIG = {
  SPREADSHEET_URL: 'PASTE_YOUR_GOOGLE_SHEET_URL_HERE',
  LOOKBACK_DAYS: 90,
  ACCOUNT_LABEL_FILTER: '' // Optional for MCCs, e.g. 'Active'
};

function main() {
  if (!CONFIG.SPREADSHEET_URL || CONFIG.SPREADSHEET_URL.indexOf('PASTE_') === 0) {
    throw new Error('Paste a blank Google Sheet URL into CONFIG.SPREADSHEET_URL first.');
  }
  var ss = SpreadsheetApp.openByUrl(CONFIG.SPREADSHEET_URL);
  var campSheet = getOrCreateSheet(ss, 'campaigns_daily', [
    'Account', 'Day', 'Campaign', 'Status', 'Channel', 'Budget',
    'Impressions', 'Clicks', 'Cost', 'Conversions', 'Conv. value',
    'Search lost IS (budget)', 'Search lost IS (rank)'
  ]);
  var stSheet = getOrCreateSheet(ss, 'search_terms', [
    'Account', 'Campaign', 'Ad group', 'Search term',
    'Impressions', 'Clicks', 'Cost', 'Conversions', 'Conv. value'
  ]);
  var lpSheet = getOrCreateSheet(ss, 'landing_pages', [
    'Account', 'Campaign', 'Landing page', 'Clicks', 'Cost', 'Conversions', 'Conv. value'
  ]);

  var campOut = [];
  var stOut = [];
  var lpOut = [];

  if (typeof AdsManagerApp !== 'undefined') {
    var selector = AdsManagerApp.accounts();
    if (CONFIG.ACCOUNT_LABEL_FILTER) {
      selector = selector.withCondition("LabelNames CONTAINS '" + CONFIG.ACCOUNT_LABEL_FILTER + "'");
    }
    var it = selector.get();
    while (it.hasNext()) {
      var acct = it.next();
      AdsManagerApp.select(acct);
      collectAccount(acct.getName(), campOut, stOut, lpOut);
    }
  } else {
    collectAccount(AdsApp.currentAccount().getName(), campOut, stOut, lpOut);
  }

  writeRows(campSheet, campOut);
  writeRows(stSheet, stOut);
  writeRows(lpSheet, lpOut);
  Logger.log('PPC.io live sync complete: ' + campOut.length + ' campaign-days, ' + stOut.length + ' search terms, ' + lpOut.length + ' landing pages.');
}

function dateRangeClause(days) {
  var end = new Date();
  var start = new Date(end.getTime() - days * 86400000);
  var fmt = function (d) { return Utilities.formatDate(d, 'UTC', 'yyyy-MM-dd'); };
  return "segments.date BETWEEN '" + fmt(start) + "' AND '" + fmt(end) + "'";
}

function collectAccount(acctName, campOut, stOut, lpOut) {
  var dr = dateRangeClause(CONFIG.LOOKBACK_DAYS);

  var qCamp = 'SELECT segments.date, campaign.name, campaign.status, campaign.advertising_channel_type, ' +
    'campaign_budget.amount_micros, metrics.impressions, metrics.clicks, metrics.cost_micros, ' +
    'metrics.conversions, metrics.conversions_value, metrics.search_budget_lost_impression_share, ' +
    'metrics.search_rank_lost_impression_share FROM campaign WHERE ' + dr + " AND campaign.status != 'REMOVED'";
  var rCamp = AdsApp.search(qCamp);
  while (rCamp.hasNext()) {
    var row = rCamp.next();
    campOut.push([
      acctName,
      row.segments.date,
      row.campaign.name,
      row.campaign.status,
      row.campaign.advertisingChannelType,
      Number((row.campaignBudget.amountMicros || 0) / 1000000).toFixed(2),
      Number(row.metrics.impressions || 0),
      Number(row.metrics.clicks || 0),
      Number((row.metrics.costMicros || 0) / 1000000).toFixed(2),
      Number(row.metrics.conversions || 0).toFixed(2),
      Number(row.metrics.conversionsValue || 0).toFixed(2),
      Number((row.metrics.searchBudgetLostImpressionShare || 0) * 100).toFixed(1),
      Number((row.metrics.searchRankLostImpressionShare || 0) * 100).toFixed(1)
    ]);
  }

  var qSt = 'SELECT campaign.name, ad_group.name, search_term_view.search_term, metrics.impressions, ' +
    'metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.conversions_value ' +
    'FROM search_term_view WHERE ' + dr + ' AND metrics.cost_micros > 0 ORDER BY metrics.cost_micros DESC LIMIT 1000';
  var rSt = AdsApp.search(qSt);
  while (rSt.hasNext()) {
    var rs = rSt.next();
    stOut.push([
      acctName,
      rs.campaign.name,
      rs.adGroup.name,
      rs.searchTermView.searchTerm,
      Number(rs.metrics.impressions || 0),
      Number(rs.metrics.clicks || 0),
      Number((rs.metrics.costMicros || 0) / 1000000).toFixed(2),
      Number(rs.metrics.conversions || 0).toFixed(2),
      Number(rs.metrics.conversionsValue || 0).toFixed(2)
    ]);
  }

  var qLp = 'SELECT campaign.name, landing_page_view.unexpanded_final_url, metrics.clicks, ' +
    'metrics.cost_micros, metrics.conversions, metrics.conversions_value ' +
    'FROM landing_page_view WHERE ' + dr + ' AND metrics.cost_micros > 0 ORDER BY metrics.cost_micros DESC LIMIT 300';
  var rLp = AdsApp.search(qLp);
  while (rLp.hasNext()) {
    var rl = rLp.next();
    lpOut.push([
      acctName,
      rl.campaign.name,
      rl.landingPageView.unexpandedFinalUrl,
      Number(rl.metrics.clicks || 0),
      Number((rl.metrics.costMicros || 0) / 1000000).toFixed(2),
      Number(rl.metrics.conversions || 0).toFixed(2),
      Number(rl.metrics.conversionsValue || 0).toFixed(2)
    ]);
  }
}

function getOrCreateSheet(ss, name, headers) {
  var sh = ss.getSheetByName(name) || ss.insertSheet(name);
  sh.clearContents();
  sh.appendRow(headers);
  return sh;
}

function writeRows(sheet, rows) {
  if (!rows.length) return;
  sheet.getRange(2, 1, rows.length, rows[0].length).setValues(rows);
}
