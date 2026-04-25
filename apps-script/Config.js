/**
 * Config.js — Central configuration and shared utilities.
 */

/**
 * Get the app configuration. Edit these values to customize.
 */
function getConfig() {
  return {
    // Name of the root folder in your Google Drive
    rootFolderName: "ImportantDocs",

    // Name of the inbox folder where you drop/scan documents
    inboxFolderName: "Scan Inbox",

    // Name of the Google Sheet used for audit logging
    logSheetName: "DocScanner Log",

    // Document categories (must match Classifier.js)
    categories: [
      "tax", "medical", "legal", "financial", "insurance",
      "identity", "property", "employment", "education", "other"
    ],

    // How many weekly backups to keep
    maxBackups: 4,

    // How often processInbox runs (in minutes) — set via trigger
    processIntervalMinutes: 5
  };
}

/**
 * Find or create a folder by name.
 * @param {Folder|null} parent - Parent folder, or null for root.
 * @param {string} name - Folder name.
 * @returns {Folder}
 */
function getOrCreateFolder_(parent, name) {
  var search;
  if (parent) {
    search = parent.getFoldersByName(name);
  } else {
    search = DriveApp.getFoldersByName(name);
  }

  if (search.hasNext()) {
    return search.next();
  }

  if (parent) {
    return parent.createFolder(name);
  }
  return DriveApp.createFolder(name);
}

/**
 * Get or create the audit log spreadsheet.
 * @returns {Sheet}
 */
function getOrCreateLogSheet_() {
  var config = getConfig();
  var rootFolder = getOrCreateFolder_(null, config.rootFolderName);
  var files = rootFolder.getFilesByName(config.logSheetName);

  var spreadsheet;
  if (files.hasNext()) {
    spreadsheet = SpreadsheetApp.open(files.next());
  } else {
    spreadsheet = SpreadsheetApp.create(config.logSheetName);
    // Move to root folder
    var file = DriveApp.getFileById(spreadsheet.getId());
    rootFolder.addFile(file);
    DriveApp.getRootFolder().removeFile(file);

    // Set up header row
    var sheet = spreadsheet.getActiveSheet();
    sheet.appendRow(["Timestamp", "Action", "Filename", "Category", "Status", "Link"]);
    sheet.setFrozenRows(1);
    sheet.getRange("1:1").setFontWeight("bold");
  }

  return spreadsheet.getActiveSheet();
}

/**
 * Extract text from a Google Drive file using OCR.
 * Google Drive auto-OCRs images and PDFs — we convert to a Google Doc
 * temporarily to extract the text, then delete the temp doc.
 * @param {File} file - The Drive file.
 * @returns {string} Extracted text.
 */
function extractText_(file) {
  var mimeType = file.getMimeType();

  // For Google Docs, just get the text directly
  if (mimeType === MimeType.GOOGLE_DOCS) {
    var doc = DocumentApp.openById(file.getId());
    return doc.getBody().getText();
  }

  // For images and PDFs, use Drive API OCR conversion
  try {
    var blob = file.getBlob();
    var resource = {
      title: "temp_ocr_" + file.getName(),
      mimeType: MimeType.GOOGLE_DOCS
    };

    // Use Drive API to insert with OCR
    var tempFile = Drive.Files.insert(resource, blob, {
      ocr: true,
      ocrLanguage: "en"
    });

    // Read the text from the created Google Doc
    var tempDoc = DocumentApp.openById(tempFile.id);
    var text = tempDoc.getBody().getText();

    // Clean up the temp doc
    DriveApp.getFileById(tempFile.id).setTrashed(true);

    return text || "";
  } catch (e) {
    Logger.log("OCR failed for " + file.getName() + ": " + e.message);
    return "";
  }
}
