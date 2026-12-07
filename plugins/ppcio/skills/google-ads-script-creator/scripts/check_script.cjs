#!/usr/bin/env node
// Check a Google Ads Script before it is handed over.
// 1. Syntax: compiles the file the way Google's JavaScript engine would.
// 2. Lint: deprecated calls, GAQL fields and tables that do not exist,
//    row-by-row sheet writes, writes to the account with no DRY_RUN switch,
//    loops with no time guard.
// 3. Dry run: runs main() against a fake AdsApp with no data and, if given,
//    with sample rows. Any change to the account made while DRY_RUN is true
//    is a failure. A crash on an empty account is a failure.
//
// Usage: node check_script.cjs script.js [--rows rows.json]
// rows.json maps a GAQL table to camelCase rows, as AdsApp.search returns them:
//   {"search_term_view": [{"campaign": {"id": "1", "name": "Search"},
//     "searchTermView": {"searchTerm": "drain unblock"},
//     "metrics": {"costMicros": "52000000", "conversions": 0, "clicks": 9}}]}
// Exit 0 = clean, 1 = faults found.
'use strict';
const fs = require('fs');
const vm = require('vm');

const file = process.argv[2];
if (!file) { console.error('usage: node check_script.cjs script.js [--rows rows.json]'); process.exit(2); }
const ri = process.argv.indexOf('--rows');
const fixture = ri > 0 ? JSON.parse(fs.readFileSync(process.argv[ri + 1], 'utf8')) : {};
const src = fs.readFileSync(file, 'utf8');
const faults = [];
const notes = [];

// ---------- 1. syntax ----------
try { new vm.Script(src, { filename: file }); }
catch (e) { console.log('FAIL syntax: ' + e.message); process.exit(1); }

// ---------- 2. lint ----------
// Fields that models invent or that Google removed. Each one fails at run time.
const WRONG_FIELDS = {
  'ad_group_ad.ad.strength': 'use ad_group_ad.ad_strength',
  'auction_insight.': 'there is no auction_insight table. Auction insights are not available to Google Ads Scripts; export the Auction insights report from the UI instead',
  'metrics.auction_impression_share': 'not a field. Auction insights are not available to Google Ads Scripts',
  'metrics.cost ': 'use metrics.cost_micros and divide by 1000000',
  'metrics.cost,': 'use metrics.cost_micros and divide by 1000000',
  'metrics.average_position': 'removed by Google in 2019; use metrics.search_top_impression_share',
  'ad_group_criterion.quality_score': 'use ad_group_criterion.quality_info.quality_score',
  'search_term_view.query': 'use search_term_view.search_term',
  'campaign.budget': 'select campaign_budget.amount_micros',
  'metrics.conversion_rate': 'use metrics.conversions_from_interactions_rate',
};
const TABLES = new Set(('campaign ad_group ad_group_ad ad_group_criterion campaign_criterion keyword_view ' +
  'search_term_view customer customer_client campaign_budget conversion_action asset asset_group ' +
  'asset_group_asset asset_group_listing_group_filter asset_group_signal ad_group_ad_asset_view ' +
  'campaign_asset ad_group_asset customer_asset shopping_performance_view landing_page_view ' +
  'expanded_landing_page_view geographic_view user_location_view location_view gender_view ' +
  'age_range_view ad_schedule_view shared_set shared_criterion campaign_shared_set label ' +
  'campaign_label ad_group_label change_event change_status bidding_strategy recommendation ' +
  'campaign_search_term_insight customer_search_term_insight performance_max_placement_view ' +
  'detail_placement_view group_placement_view display_keyword_view topic_view dynamic_search_ads_search_term_view ' +
  'paid_organic_search_term_view click_view distance_view product_group_view asset_field_type_view ' +
  'campaign_audience_view ad_group_audience_view video smart_campaign_search_term_view keyword_plan_idea').split(/\s+/));

const code = src.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '');
if (/\bAdWordsApp\b/.test(code)) faults.push('AdWordsApp is the old name. Use AdsApp.');
if (/\b(AdsApp|AdWordsApp)\.report\(\s*['"]\s*SELECT[^'"]*\bFROM\s+[A-Z_]+_REPORT/i.test(code)) faults.push('AWQL report names (..._REPORT) are retired. Use GAQL tables.');
for (const [bad, fix] of Object.entries(WRONG_FIELDS)) {
  if (code.indexOf(bad) !== -1) faults.push('Field "' + bad.trim() + '": ' + fix + '.');
}
for (const m of code.matchAll(/\bFROM\s+([a-z_]+)/g)) {
  if (!TABLES.has(m[1])) faults.push('GAQL table "' + m[1] + '" is not a Google Ads table. Check the name.');
}
if (/appendRow\s*\(/.test(code)) notes.push('appendRow is slow; inside a loop it can hit the 30-minute limit. Build an array and write once with setValues.');
const MUTATORS = /\.(createNegativeKeyword|addNegativeKeyword|pause|enable|remove|setAmount|setCpc|bidding\(\)\.set\w+|setBidModifier|applyLabel|removeLabel|addCampaign|addKeyword|newKeywordBuilder|newAd|setFinalUrl|urls\(\)\.set\w+)\s*\(/;
const writes = MUTATORS.test(code);
if (writes && !/DRY_RUN\s*:\s*true/.test(src)) faults.push('The script changes the account but CONFIG has no DRY_RUN: true default.');
if (/while\s*\([^)]*hasNext\(\)/.test(code) && !/executeInParallel/.test(code) && !/(new Date\(\)\s*-|getRemainingTime\(\))/.test(code))
  faults.push('Loops over rows with no time check. Stop cleanly before 30 minutes (check every 500 rows).');
if (/executeInParallel/.test(code) && /withLimit\(\s*(\d+)/.test(code) && Number(code.match(/withLimit\(\s*(\d+)/)[1]) > 50)
  faults.push('executeInParallel takes at most 50 accounts per run.');
if (/FROM\s+search_term_view/.test(code) && /metrics\.cost_micros\s*[>]=?/.test(code))
  notes.push('A cost filter in the WHERE clause of search_term_view applies to each ad group row, not to the search term in total. A term that spends $30 in two ad groups slips under a $40 bar. Add the rows up in code, then filter.');

// ---------- 3. dry run against a fake AdsApp ----------
const mutations = [];
const sheets = new Set();
function iter(rows) { let i = 0; return { hasNext: () => i < rows.length, next: () => rows[i++], totalNumEntities: () => rows.length }; }
function tableOf(q) { const m = String(q).match(/\bFROM\s+([a-z_]+)/i); return m ? m[1] : ''; }
// A stub where every property is a function that returns another stub, so
// selector chains like campaigns().withCondition().get() work. Mutator names are recorded.
function stub(path) {
  const fn = function () {};
  return new Proxy(fn, {
    get(_, k) {
      if (k === 'hasNext') return () => false;
      if (k === 'next') return () => stub(path + '.next');
      if (k === 'totalNumEntities') return () => 0;
      if (k === 'getId') return () => 1;
      if (k === 'getName') return () => 'Demo';
      if (k === 'getCurrencyCode') return () => 'USD';
      if (k === 'getTimeZone') return () => 'America/New_York';
      if (k === 'getCustomerId') return () => '123-456-7890';
      if (k === 'getUrl') return () => 'https://docs.google.com/spreadsheets/d/demo';
      if (k === 'getLastRow' || k === 'getLastColumn' || k === 'getMaxRows') return () => 0;
      if (k === 'getValues') return () => [];
      if (k === 'getValue') return () => '';
      if (k === Symbol.toPrimitive) return () => 0;
      if (typeof k === 'symbol') return undefined;
      return stub(path + '.' + k);
    },
    apply(_, __, args) {
      const name = path.split('.').pop();
      if (MUTATORS.test('.' + name + '(')) mutations.push(path + '(' + args.map(a => JSON.stringify(a)).join(', ') + ')');
      if (/(insertSheet|setName)$/.test(path)) sheets.add(String(args[0]));
      if (/getSheetByName$/.test(path) && !sheets.has(String(args[0]))) return null;
      return stub(path + '()');
    },
  });
}
function sandbox(rowsByTable) {
  const AdsApp = stub('AdsApp');
  const ctx = {
    console, JSON, Math, Date, Number, String, Object, Array, Error, parseInt, parseFloat, isNaN, isFinite, RegExp, Utilities: undefined,
    Logger: { log: () => {} },
    MailApp: { sendEmail: () => {}, getRemainingDailyQuota: () => 100 },
    UrlFetchApp: { fetch: () => ({ getResponseCode: () => 200, getContentText: () => '{}' }) },
    SpreadsheetApp: stub('SpreadsheetApp'),
    PropertiesService: { getScriptProperties: () => ({ getProperty: () => null, setProperty: () => {}, deleteProperty: () => {} }) },
    AdsManagerApp: stub('AdsManagerApp'),
  };
  ctx.Utilities = { formatDate: (d) => new Date(d).toISOString().slice(0, 10), sleep: () => {}, DigestAlgorithm: {}, computeDigest: () => [] };
  ctx.AdsApp = new Proxy(AdsApp, { get(t, k) {
    if (k === 'search') return (q) => iter(rowsByTable[tableOf(q)] || []);
    if (k === 'report') return (q) => ({ rows: () => iter([]), exportToSheet: () => {} });
    if (k === 'currentAccount') return () => stub('account');
    return t[k];
  } });
  return vm.createContext(ctx);
}
function run(label, rowsByTable) {
  mutations.length = 0;
  sheets.clear();
  const ctx = sandbox(rowsByTable);
  try {
    vm.runInContext(src, ctx, { filename: file, timeout: 10000 });
    if (typeof ctx.main !== 'function') { faults.push('No main() function. Google Ads runs main().'); return; }
    vm.runInContext('main()', ctx, { timeout: 10000 });
  } catch (e) {
    if (/CONFIG/.test(e.message)) { notes.push(label + ': main() stops until CONFIG is filled in ("' + e.message + '"). Fill it and run the check again.'); return; }
    faults.push(label + ': main() threw "' + e.message + '". Guard the empty or missing case.');
    return;
  }
  const dry = /DRY_RUN\s*:\s*true/.test(src);
  if (dry && mutations.length) faults.push(label + ': changed the account while DRY_RUN is true: ' + mutations.slice(0, 3).join('; '));
  notes.push(label + ': main() finished, ' + mutations.length + ' account change(s) attempted.');
}
run('Empty account', {});
if (Object.keys(fixture).length) run('Sample rows', fixture);

for (const n of notes) console.log('NOTE ' + n);
for (const f of faults) console.log('FAIL ' + f);
console.log(faults.length ? faults.length + ' fault(s).' : 'Clean: syntax, fields, safety and dry run all pass.');
process.exit(faults.length ? 1 : 0);
