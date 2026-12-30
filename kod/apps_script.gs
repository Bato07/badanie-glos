// Zapis odpowiedzi uczestników do Arkusza Google i przydział list A–D.

const SHEET_DATA = 'odpowiedzi';
const SHEET_ASSIGN = 'przydzial';
const RAW_FOLDER = 'badanie_raw';

function sheet_(name) {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  return ss.getSheetByName(name) || ss.insertSheet(name);
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

/** Zapis odpowiedzi uczestnika. */
function doPost(e) {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    const body = JSON.parse(e.postData.contents);
    const sh = sheet_(SHEET_DATA);
    const cols = body.columns;
    if (sh.getLastRow() === 0) {
      sh.appendRow(['zapisano'].concat(cols));
      sh.setFrozenRows(1);
    }
    const now = new Date();
    const values = body.rows.map(r => [now].concat(cols.map(c => (r[c] === undefined || r[c] === null) ? '' : r[c])));
    if (values.length) {
      sh.getRange(sh.getLastRow() + 1, 1, values.length, values[0].length).setValues(values);
    }
    if (body.raw) {
      const it = DriveApp.getFoldersByName(RAW_FOLDER);
      const folder = it.hasNext() ? it.next() : DriveApp.createFolder(RAW_FOLDER);
      folder.createFile(body.filename + '_raw.csv', body.raw, MimeType.CSV);
    }
    return json_({ ok: true });
  } catch (err) {
    return json_({ ok: false, error: String(err) });
  } finally {
    lock.releaseLock();
  }
}

/** Przydział listy A–D: ta z najmniejszą liczbą ukończonych badań (remis – po kolei wg liczby rozpoczęć). */
const LISTS = ['A', 'B', 'C', 'D'];

function doGet(e) {
  if (!e || !e.parameter || e.parameter.action !== 'lista') return json_({ ok: true, info: 'odbiornik danych badania działa' });
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    const done = {};
    LISTS.forEach(l => { done[l] = new Set(); });
    const sh = sheet_(SHEET_DATA);
    if (sh.getLastRow() > 1) {
      const header = sh.getRange(1, 1, 1, sh.getLastColumn()).getValues()[0];
      const iP = header.indexOf('uczestnik'), iL = header.indexOf('lista'), iF = header.indexOf('faza');
      const data = sh.getRange(2, 1, sh.getLastRow() - 1, sh.getLastColumn()).getValues();
      data.forEach(r => { if (r[iF] === 'glowna' && done[r[iL]]) done[r[iL]].add(r[iP]); });
    }
    const as = sheet_(SHEET_ASSIGN);
    if (as.getLastRow() === 0) as.appendRow(['czas', 'lista', 'ukonczone_A', 'ukonczone_B', 'ukonczone_C', 'ukonczone_D']);
    const starts = Math.max(0, as.getLastRow() - 1);
    const counts = LISTS.map(l => done[l].size);
    const min = Math.min.apply(null, counts);
    const candidates = LISTS.filter((l, i) => counts[i] === min);
    const lista = candidates[starts % candidates.length];
    as.appendRow([new Date(), lista].concat(counts));
    return json_({ ok: true, lista: lista });
  } finally {
    lock.releaseLock();
  }
}
