/**
 * Backup.js — Automated backup of all filed documents.
 *
 * Creates a ZIP-like backup folder with copies of all documents,
 * plus a manifest spreadsheet. Runs weekly via time-based trigger.
 */

/**
 * Create a full backup of all documents in a timestamped backup folder.
 * Called by the weekly trigger.
 */
function createBackup() {
  var config = getConfig();
  var rootFolder = getOrCreateFolder_(null, config.rootFolderName);
  var backupRoot = getOrCreateFolder_(rootFolder, "_Backups");

  var timestamp = Utilities.formatDate(new Date(), Session.getScriptTimeZone(), "yyyy-MM-dd_HHmmss");
  var backupFolder = backupRoot.createFolder("backup_" + timestamp);

  var totalFiles = 0;
  var manifest = [];

  var categories = rootFolder.getFolders();
  while (categories.hasNext()) {
    var catFolder = categories.next();
    var catName = catFolder.getName();

    // Skip internal folders
    if (catName.startsWith("_")) continue;

    var catBackup = backupFolder.createFolder(catName);
    var files = catFolder.getFiles();

    while (files.hasNext()) {
      var file = files.next();
      file.makeCopy(file.getName(), catBackup);
      totalFiles++;

      manifest.push({
        filename: file.getName(),
        category: catName,
        size: file.getSize(),
        created: file.getDateCreated().toISOString(),
        id: file.getId()
      });
    }
  }

  // Create manifest file in the backup folder
  var manifestContent = JSON.stringify(manifest, null, 2);
  backupFolder.createFile("manifest.json", manifestContent, MimeType.PLAIN_TEXT);

  // Log to the audit sheet
  var sheet = getOrCreateLogSheet_();
  sheet.appendRow([
    new Date(),
    "BACKUP",
    "backup_" + timestamp,
    totalFiles + " files",
    "Completed",
    backupFolder.getUrl()
  ]);

  // Clean up old backups (keep last N)
  cleanupOldBackups_(backupRoot, config.maxBackups || 4);

  // Notify
  notifyBackupCreated("backup_" + timestamp, totalFiles);

  Logger.log("Backup complete: " + totalFiles + " files → " + backupFolder.getUrl());
}

/**
 * Delete old backup folders, keeping only the most recent N.
 */
function cleanupOldBackups_(backupRoot, keepCount) {
  var folders = backupRoot.getFolders();
  var allBackups = [];

  while (folders.hasNext()) {
    var folder = folders.next();
    allBackups.push({
      folder: folder,
      date: folder.getDateCreated()
    });
  }

  allBackups.sort(function(a, b) {
    return b.date.getTime() - a.date.getTime();
  });

  for (var i = keepCount; i < allBackups.length; i++) {
    Logger.log("Removing old backup: " + allBackups[i].folder.getName());
    allBackups[i].folder.setTrashed(true);
  }
}

/**
 * Verify integrity of all filed documents.
 * Checks that every entry in the log sheet still exists in Drive.
 */
function verifyIntegrity() {
  var sheet = getOrCreateLogSheet_();
  var data = sheet.getDataRange().getValues();
  var missing = [];

  for (var i = 1; i < data.length; i++) {
    var row = data[i];
    if (row[1] !== "FILED") continue;

    var fileId = row[5]; // URL contains file ID
    if (!fileId) continue;

    // Extract file ID from Drive URL
    var match = String(fileId).match(/[-\w]{25,}/);
    if (!match) continue;

    try {
      DriveApp.getFileById(match[0]);
    } catch (e) {
      missing.push(row[2]); // filename
    }
  }

  if (missing.length > 0) {
    sendTelegram(
      "*DocScanner* — Integrity check\n\n" +
      "*Missing files:* " + missing.length + "\n" +
      missing.slice(0, 10).map(function(f) { return "• `" + f + "`"; }).join("\n")
    );
  } else {
    Logger.log("Integrity check passed — all files present");
  }

  return missing;
}
