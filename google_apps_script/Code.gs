// FeastOn data bridge: paste this into your Google Sheet via Extensions -> Apps Script.
// Deploy -> New deployment -> Web app, Execute as: Me, Who has access: Anyone.
// Put the same secret below and in Vercel as GOOGLE_SCRIPT_TOKEN.
const SECRET = 'uVp-2e7PeDdo8tqZxB6ywywYz_AUa3dXVk3QZe3K8dw';
const TABLES = ['products', 'room_photos', 'bookings', 'shop_orders'];
const IMAGE_ROOT_FOLDER = 'FeastOn Images';
const IMAGE_FOLDERS = ['rooms', 'products'];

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
  if (req.action === 'upload_image') {
    return reply(uploadImage(req));
  }
  if (req.action === 'delete_file') {
    return reply(deleteFile(req));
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

    if (req.action === 'update_cell') {
      // Update a single cell by row index (0-based data row) and column name.
      if (!sheet) return reply({ ok: false, error: 'sheet not found' });
      const headers = sheet.getRange(1, 1, 1, sheet.getLastColumn()).getDisplayValues()[0];
      const colIndex = headers.indexOf(req.col);
      if (colIndex === -1) {
        // Column doesn't exist yet — add it
        const newColIndex = headers.length + 1;
        sheet.getRange(1, newColIndex).setNumberFormat('@').setValue(req.col);
        sheet.getRange(req.row + 2, newColIndex).setNumberFormat('@').setValue(String(req.value));
      } else {
        sheet.getRange(req.row + 2, colIndex + 1).setNumberFormat('@').setValue(String(req.value));
      }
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

    if (req.action === 'delete_row') {
      // Delete a single row by matching column + value (e.g. id=room-abc123)
      if (!sheet) return reply({ ok: false, error: 'sheet not found' });
      const headers = sheet.getRange(1, 1, 1, sheet.getLastColumn()).getDisplayValues()[0];
      const colIndex = headers.indexOf(req.col);
      if (colIndex === -1) return reply({ ok: false, error: 'column not found' });
      const lastRow = sheet.getLastRow();
      for (let i = 2; i <= lastRow; i++) {
        const cell = sheet.getRange(i, colIndex + 1).getDisplayValue();
        if (cell === req.value) {
          sheet.deleteRow(i);
          return reply({ ok: true });
        }
      }
      return reply({ ok: false, error: 'row not found' });
    }

    return reply({ ok: false, error: 'unknown action' });
  } finally {
    lock.releaseLock();
  }
}

// Saves an image into My Drive / FeastOn Images / <rooms|products>, viewable by anyone with the link.
function uploadImage(req) {
  if (IMAGE_FOLDERS.indexOf(req.folder) === -1) return { ok: false, error: 'unknown folder' };
  const bytes = Utilities.base64Decode(req.data);
  const blob = Utilities.newBlob(bytes, req.mime_type || 'image/jpeg', req.filename);
  const file = childFolder(childFolder(DriveApp.getRootFolder(), IMAGE_ROOT_FOLDER), req.folder).createFile(blob);
  file.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  const id = file.getId();
  return { ok: true, id: id, url: 'https://lh3.googleusercontent.com/d/' + id };
}

// Deletes a file from Google Drive by its file ID.
function deleteFile(req) {
  if (!req.file_id) return { ok: false, error: 'missing file_id' };
  try {
    DriveApp.getFileById(req.file_id).setTrashed(true);
    return { ok: true };
  } catch (err) {
    return { ok: false, error: String(err) };
  }
}

function childFolder(parent, name) {
  const found = parent.getFoldersByName(name);
  return found.hasNext() ? found.next() : parent.createFolder(name);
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
