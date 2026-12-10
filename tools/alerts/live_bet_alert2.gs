// Live Brad Checks, second file (Alerts2.gs). This is the version running now.
// It lives next to the original Code.gs in the same Apps Script project, so every name ends in 2.
// Live bets alert 11 AM-2 AM ET; every other new bet alerts 7:00-9:59 PM ET.
// To install: + next to Files -> Script, paste, set TO, Save, pick setup2 in the function list, Run.
// setup2 removes the old checkLive schedule and starts checkLive2 every minute.
// Alert log: every alert is also written, silently, to a spreadsheet the script owns ("Brad alert log"),
// so the ledger can see the line a bet had when you were alerted even if Brad edits it later.
// To start it: Run setupLog2 once (it asks for Drive access), then copy the Log ID it prints into the chat.
// TO is left blank here because this repository is public: fill in the address alerts go to.
const CONFIG2 = {
  SHEET_ID: '1iSoCt8jYVcC0mye6pOQ57NVsxYzOBeKNEKRsnvgmGYk',
  GIDS: ['1337232798', '0'],
  NTFY_TOPIC: '',
  TO: '',
  MATCH: /\blive\b/i,
  ROWS: 200,
  HOURS: { from: 11, to: 2, tz: 'America/New_York' },
  ALL: { from: 19, to: 22 },
  LOG_NAME: 'Brad alert log',
};

// Creates the log spreadsheet once, shares it view-only by link (so the ledger can read it), prints its ID.
function setupLog2() {
  const id = logId2_();
  DriveApp.getFileById(id).setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  Logger.log('Log ID: ' + id);
  Logger.log('https://docs.google.com/spreadsheets/d/' + id);
}

function logId2_() {
  const props = PropertiesService.getScriptProperties();
  let id = props.getProperty('logId');
  if (!id) {
    const ss = SpreadsheetApp.create(CONFIG2.LOG_NAME);
    ss.getSheets()[0].appendRow(['time_utc', 'kind', 'gid', 'desc', 'odds', 'units']);
    id = ss.getId();
    props.setProperty('logId', id);
  }
  return id;
}

// Appends one row per alert; never sends anything. A logging failure never blocks an alert.
function log2_(items) {
  try {
    const props = PropertiesService.getScriptProperties();
    if (!props.getProperty('logId')) return;
    const sh = SpreadsheetApp.openById(logId2_()).getSheets()[0];
    const now = new Date().toISOString();
    items.forEach(function (f) {
      sh.appendRow([now, f.live ? 'live' : 'new', f.gid, String(f.row[0] || '').trim(),
        String(f.row[1] || '').trim(), String(f.row[2] || '').trim()]);
    });
  } catch (e) { }
}

function setup2() {
  stop2();
  checkLive2(true);
  ScriptApp.newTrigger('checkLive2').timeBased().everyMinutes(1).create();
}

function stop2() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    const f = t.getHandlerFunction();
    if (f === 'checkLive' || f === 'checkLive2') ScriptApp.deleteTrigger(t);
  });
}

function testAlert2() {
  push2_('Test alert', 'Live-bet alerts are working.');
}

function inWindow2_(w) {
  const h = Number(Utilities.formatDate(new Date(), CONFIG2.HOURS.tz, 'H'));
  return w.from <= w.to ? (h >= w.from && h < w.to) : (h >= w.from || h < w.to);
}

function inHours2_() {
  return inWindow2_(CONFIG2.HOURS);
}

function checkLive2(silent) {
  if (silent !== true && !inHours2_()) return;
  const props = PropertiesService.getScriptProperties();
  const seen = new Set(JSON.parse(props.getProperty('seen') || '[]'));
  const prevRaw = props.getProperty('rows');
  const prev = new Set(JSON.parse(prevRaw || '[]'));
  const allOn = silent !== true && prevRaw !== null && inWindow2_(CONFIG2.ALL);
  const current = [], fresh = [];
  CONFIG2.GIDS.forEach(function (gid) {
    readRows2_(gid).forEach(function (row) {
      const desc = String(row[0] || '').trim(), odds = String(row[1] || '').trim();
      if (!desc) return;
      const key = keyOf2_(gid + '|' + desc + '|' + odds);
      const isBet = odds && odds !== 'Juice';
      const isNew = isBet && !prev.has(key.slice(0, 10));
      if (isBet) current.push(key.slice(0, 10));
      if (CONFIG2.MATCH.test(desc)) {
        if (seen.has(key)) return;
        seen.add(key);
        fresh.push({ row: row, live: true, gid: gid });
      } else if (isNew && allOn) {
        fresh.push({ row: row, live: false, gid: gid });
      }
    });
  });
  if (silent !== true) fresh.forEach(function (f) {
    const odds = String(f.row[1] || '').trim(), units = String(f.row[2] || '').trim();
    push2_((f.live ? 'Live bet: ' : 'New bet: ') + f.row[0],
      [odds && 'Odds ' + odds, units && units + 'u'].filter(String).join('  ·  ') ||
      (f.live ? 'New live bet on the sheet' : 'New bet on the sheet'));
  });
  if (silent !== true && fresh.length) log2_(fresh);
  props.setProperty('seen', JSON.stringify(Array.from(seen).slice(-400)));
  props.setProperty('rows', JSON.stringify(current));
}

function readRows2_(gid) {
  try {
    const ss = SpreadsheetApp.openById(CONFIG2.SHEET_ID);
    const sheet = ss.getSheets().filter(function (s) { return String(s.getSheetId()) === String(gid); })[0];
    if (sheet) return sheet.getRange(1, 1, Math.min(CONFIG2.ROWS, sheet.getMaxRows()), 3).getDisplayValues();
  } catch (e) { }
  const url = 'https://docs.google.com/spreadsheets/d/' + CONFIG2.SHEET_ID + '/export?format=csv&gid=' + gid;
  const res = UrlFetchApp.fetch(url, { muteHttpExceptions: true, headers: { Authorization: 'Bearer ' + ScriptApp.getOAuthToken() } });
  if (res.getResponseCode() !== 200) throw new Error('Cannot read the sheet (HTTP ' + res.getResponseCode() + ').');
  return Utilities.parseCsv(res.getContentText());
}

function keyOf2_(s) {
  return Utilities.base64EncodeWebSafe(Utilities.computeDigest(Utilities.DigestAlgorithm.MD5, s)).slice(0, 16);
}

function push2_(title, body) {
  MailApp.sendEmail(CONFIG2.TO || Session.getEffectiveUser().getEmail(), title, body);
}
