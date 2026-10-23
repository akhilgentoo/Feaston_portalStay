// FeastOn data bridge: paste this into your Google Sheet via Extensions -> Apps Script.
// Deploy -> New deployment -> Web app, Execute as: Me, Who has access: Anyone.
// Put the same secret below and in Vercel as GOOGLE_SCRIPT_TOKEN.
const SECRET = 'CHANGE_ME_TO_A_LONG_RANDOM_SECRET';
const TABLES = ['products', 'room_photos', 'bookings', 'shop_orders'];

function doPost(e) {
  let req;
  try {
    req = JSON.parse(e.postData.contents);
  } catch (err) {
    return reply({ ok: false, error: 'invalid json' });
  }
  if (SECRET === 'CHANGE_ME_TO_A_LONG_RANDOM_SECRET' || req.token !== SECRET) {
    return reply({ ok: false, error: 'unauthorized' });
  }
  if (TABLES.indexOf(req.table) === -1) {
    return reply({ ok: false, error: 'unknown table' });
  }

  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    let sheet = ss.getSheetByName(req.table);

    if (req.action === 'read') {
      if (!sheet) return reply({ ok: true, rows: [], missing: true });
      const values = sheet.getDataRange().getDisplayValues();
      const headers = values.shift() || [];
      const rows = values
        .filter(function (r) { return r.some(function (c) { return c !== ''; }); })
        .map(function (r) {
          const row = {};
          headers.forEach(function (h, i) { if (h) row[h] = r[i]; });
          return row;
        });
      return reply({ ok: true, rows: rows });
    }

    if (!sheet) sheet = ss.insertSheet(req.table);

    if (req.action === 'write') {
      sheet.clearContents();
      const data = [req.headers].concat(req.rows.map(function (r) { return toRow(req.headers, r); }));
      setText(sheet, 1, data);
      return reply({ ok: true });
    }

    if (req.action === 'append') {
      let headers = sheet.getLastRow() > 0
        ? sheet.getRange(1, 1, 1, sheet.getLastColumn()).getDisplayValues()[0]
        : [];
      if (headers.join('') === '') {
        headers = req.headers;
        setText(sheet, 1, [headers]);
      }
      setText(sheet, sheet.getLastRow() + 1, [toRow(headers, req.row)]);
      return reply({ ok: true });
    }

    return reply({ ok: false, error: 'unknown action' });
  } finally {
    lock.releaseLock();
  }
}

function toRow(headers, record) {
  return headers.map(function (h) {
    const v = record[h];
    if (v === null || v === undefined) return '';
    return typeof v === 'object' ? JSON.stringify(v) : String(v);
  });
}

// Store everything as plain text so IDs like Aadhaar numbers keep leading zeros.
function setText(sheet, startRow, data) {
  if (!data.length) return;
  const range = sheet.getRange(startRow, 1, data.length, data[0].length);
  range.setNumberFormat('@').setValues(data);
}

function reply(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
