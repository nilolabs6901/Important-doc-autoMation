/**
 * Main.js — Core automation: watches inbox, OCRs, classifies, files, and logs.
 *
 * How it works:
 * 1. You scan/photo a document using Google Drive's built-in scanner (or drop a file)
 *    into the "Scan Inbox" folder
 * 2. This script runs every 5 minutes via a time-based trigger
 * 3. It picks up new files, extracts text via OCR, classifies them,
 *    moves them to the right category folder, and logs everything
 * 4. You get a Telegram notification for each filed document
 */

/**
 * Process all files in the Scan Inbox folder.
 * This is the main function called by the time-based trigger.
 */
function processInbox() {
  var config = getConfig();
  var rootFolder = getOrCreateFolder_(null, config.rootFolderName);
  var inboxFolder = getOrCreateFolder_(rootFolder, config.inboxFolderName);

  // Ensure all category folders exist
  for (var i = 0; i < config.categories.length; i++) {
    getOrCreateFolder_(rootFolder, config.categories[i]);
  }

  var files = inboxFolder.getFiles();
  var processed = 0;

  while (files.hasNext()) {
    var file = files.next();

    try {
      processFile_(file, rootFolder, config);
      processed++;
    } catch (e) {
      Logger.log("Error processing " + file.getName() + ": " + e.message);

      // Log the error
      var sheet = getOrCreateLogSheet_();
      sheet.appendRow([
        new Date(),
        "ERROR",
        file.getName(),
        "",
        e.message,
        file.getUrl()
      ]);
    }
  }

  if (processed > 0) {
    Logger.log("Processed " + processed + " document(s) from inbox");
  }
}

/**
 * Process a single file: OCR → classify → move → log → notify.
 */
function processFile_(file, rootFolder, config) {
  var filename = file.getName();
  Logger.log("Processing: " + filename);

  // Step 1: Extract text via OCR
  var text = extractText_(file);
  Logger.log("Extracted " + text.length + " characters from " + filename);

  // Step 2: Classify
  var result = classifyDocument(text);
  var category = result.category;
  var confidence = result.confidence;
  Logger.log("Classified as '" + category + "' (confidence: " + confidence.toFixed(2) + ")");

  // Step 3: Move to category folder
  var categoryFolder = getOrCreateFolder_(rootFolder, category);
  file.moveTo(categoryFolder);

  // Step 4: Add OCR text and metadata as a description on the file
  var description = "Category: " + category +
    " | Confidence: " + (confidence * 100).toFixed(0) + "%" +
    " | Filed: " + new Date().toISOString();
  if (text.length > 0) {
    description += "\n\n--- OCR Text ---\n" + text.substring(0, 5000);
  }
  file.setDescription(description);

  // Step 5: Log to spreadsheet
  var sheet = getOrCreateLogSheet_();
  sheet.appendRow([
    new Date(),
    "FILED",
    filename,
    category + " (" + (confidence * 100).toFixed(0) + "%)",
    "OK",
    file.getUrl()
  ]);

  // Step 6: Telegram notification
  if (category === "other" && confidence < 0.1) {
    notifyClassificationFailed(filename);
  } else {
    notifyDocumentFiled(filename, category, categoryFolder.getUrl());
  }
}

/**
 * Manual function: reprocess a file by ID (useful for reclassification).
 * @param {string} fileId - Google Drive file ID.
 * @param {string} overrideCategory - Force this category instead of auto-classifying.
 */
function reprocessFile(fileId, overrideCategory) {
  var config = getConfig();
  var rootFolder = getOrCreateFolder_(null, config.rootFolderName);
  var file = DriveApp.getFileById(fileId);

  if (overrideCategory) {
    var categoryFolder = getOrCreateFolder_(rootFolder, overrideCategory);
    file.moveTo(categoryFolder);

    var sheet = getOrCreateLogSheet_();
    sheet.appendRow([
      new Date(),
      "RECLASSIFIED",
      file.getName(),
      overrideCategory,
      "Manual override",
      file.getUrl()
    ]);

    Logger.log("Moved " + file.getName() + " to " + overrideCategory);
  } else {
    processFile_(file, rootFolder, config);
  }
}

// ===== SETUP & TRIGGERS =====

/**
 * Run this once to set up everything:
 * - Creates folder structure in Google Drive
 * - Creates the audit log spreadsheet
 * - Sets up the time-based trigger to process inbox every 5 minutes
 * - Sets up the weekly backup trigger
 */
function setup() {
  var config = getConfig();

  // Create folder structure
  var rootFolder = getOrCreateFolder_(null, config.rootFolderName);
  Logger.log("Root folder: " + rootFolder.getUrl());

  var inboxFolder = getOrCreateFolder_(rootFolder, config.inboxFolderName);
  Logger.log("Inbox folder: " + inboxFolder.getUrl());

  for (var i = 0; i < config.categories.length; i++) {
    var catFolder = getOrCreateFolder_(rootFolder, config.categories[i]);
    Logger.log("Category folder: " + config.categories[i] + " → " + catFolder.getUrl());
  }

  // Create audit log
  var sheet = getOrCreateLogSheet_();
  Logger.log("Log spreadsheet ready");

  // Remove existing triggers to avoid duplicates
  var triggers = ScriptApp.getProjectTriggers();
  for (var t = 0; t < triggers.length; t++) {
    ScriptApp.deleteTrigger(triggers[t]);
  }

  // Create inbox processing trigger (every 5 minutes)
  ScriptApp.newTrigger("processInbox")
    .timeBased()
    .everyMinutes(config.processIntervalMinutes)
    .create();
  Logger.log("Inbox trigger set: every " + config.processIntervalMinutes + " minutes");

  // Create weekly backup trigger (Sundays at 2 AM)
  ScriptApp.newTrigger("createBackup")
    .timeBased()
    .onWeekDay(ScriptApp.WeekDay.SUNDAY)
    .atHour(2)
    .create();
  Logger.log("Backup trigger set: every Sunday at 2 AM");

  // Create daily integrity check (every day at 6 AM)
  ScriptApp.newTrigger("verifyIntegrity")
    .timeBased()
    .everyDays(1)
    .atHour(6)
    .create();
  Logger.log("Integrity check trigger set: daily at 6 AM");

  // Send a test notification
  sendTelegram("*DocScanner* — Setup complete!\n\n" +
    "Drop documents into your *Scan Inbox* folder and they'll be automatically filed.\n\n" +
    "*Inbox:* " + inboxFolder.getUrl());

  Logger.log("\n✅ Setup complete! Drop files into: " + inboxFolder.getUrl());
}

/**
 * Generate a daily summary of all documents.
 */
function dailySummary() {
  var config = getConfig();
  var rootFolder = getOrCreateFolder_(null, config.rootFolderName);
  var stats = { total: 0, today: 0, byCategory: {} };
  var today = new Date();
  today.setHours(0, 0, 0, 0);

  for (var i = 0; i < config.categories.length; i++) {
    var cat = config.categories[i];
    try {
      var folder = getOrCreateFolder_(rootFolder, cat);
      var files = folder.getFiles();
      var count = 0;
      var todayCount = 0;

      while (files.hasNext()) {
        var file = files.next();
        count++;
        if (file.getDateCreated() >= today) {
          todayCount++;
        }
      }

      if (count > 0) {
        stats.byCategory[cat] = count;
      }
      stats.total += count;
      stats.today += todayCount;
    } catch (e) {
      // folder might not exist yet
    }
  }

  notifyDailySummary(stats);
}
