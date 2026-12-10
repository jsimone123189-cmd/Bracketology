// Silent live-bet log (Log3.gs). Sends nothing. Add it as a new file next to Alerts2.gs; it shares
// that file's readRows2_ and inHours2_. Every 5 minutes during alert hours it records each new live
// bet on Brad's sheet (time, kind, tab, bet, odds, units) in a "Brad alert log" spreadsheet, so the
// ledger can see the line a bet had when it was posted even if Brad edits it later.
// To start it: Run setupLog3 once, then copy the Log ID from the Execution log into the chat.
const LOG3 = { MATCH: /\blive\b/i, NAME: 'Brad alert log', GIDS: ['1337232798', '0'] };

function setupLog3() {
  const id = logId3_();
  DriveApp.getFileById(id).setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'logLive3') ScriptApp.deleteTrigger(t);
  });
  logLive3(true);
  ScriptApp.newTrigger('logLive3').timeBased().everyMinutes(5).create();
  Logger.log('Log ID: ' + id);
}

function logId3_() {
  const props = PropertiesService.getScriptProperties();
  let id = props.getProperty('logId');
  if (!id) {
    const ss = SpreadsheetApp.create(LOG3.NAME);
    ss.getSheets()[0].appendRow(['time_utc', 'kind', 'gid', 'desc', 'odds', 'units']);
    id = ss.getId();
    props.setProperty('logId', id);
  }
  return id;
}

function logLive3(first) {
  if (first !== true && !inHours2_()) return;
  const props = PropertiesService.getScriptProperties();
  const seen = new Set(JSON.parse(props.getProperty('seen3') || '[]'));
  const rows = [], now = new Date().toISOString();
  LOG3.GIDS.forEach(function (gid) {
    readRows2_(gid).forEach(function (row) {
      const desc = String(row[0] || '').trim(), odds = String(row[1] || '').trim();
      if (!desc || !odds || odds === 'Juice' || !LOG3.MATCH.test(desc)) return;
      const key = gid + '|' + desc + '|' + odds;
      if (seen.has(key)) return;
      seen.add(key);
      if (first !== true) rows.push([now, 'live', gid, desc, odds, String(row[2] || '').trim()]);
    });
  });
  if (rows.length) {
    const sh = SpreadsheetApp.openById(logId3_()).getSheets()[0];
    rows.forEach(function (r) { sh.appendRow(r); });
  }
  props.setProperty('seen3', JSON.stringify(Array.from(seen).slice(-400)));
}
