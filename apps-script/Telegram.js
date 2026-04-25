/**
 * Telegram.js — Send notifications via Telegram Bot API.
 */

/**
 * Send a Telegram message.
 * @param {string} message - Markdown-formatted message text.
 * @returns {boolean} True if sent successfully.
 */
function sendTelegram(message) {
  var props = PropertiesService.getScriptProperties();
  var botToken = props.getProperty("TELEGRAM_BOT_TOKEN");
  var chatId = props.getProperty("TELEGRAM_CHAT_ID");

  if (!botToken || !chatId) {
    Logger.log("Telegram not configured — skipping notification");
    return false;
  }

  var url = "https://api.telegram.org/bot" + botToken + "/sendMessage";
  var payload = {
    chat_id: chatId,
    text: message,
    parse_mode: "Markdown",
    disable_web_page_preview: true
  };

  try {
    var response = UrlFetchApp.fetch(url, {
      method: "post",
      contentType: "application/json",
      payload: JSON.stringify(payload),
      muteHttpExceptions: true
    });

    if (response.getResponseCode() === 200) {
      return true;
    }
    Logger.log("Telegram API error: " + response.getContentText());
    return false;
  } catch (e) {
    Logger.log("Telegram send failed: " + e.message);
    return false;
  }
}

/**
 * Notify that a document was scanned and filed.
 */
function notifyDocumentFiled(filename, category, folderUrl) {
  var msg = "*DocScanner* — Document filed\n\n" +
    "*File:* `" + filename + "`\n" +
    "*Category:* " + category + "\n" +
    "*Folder:* [Open in Drive](" + folderUrl + ")";
  sendTelegram(msg);
}

/**
 * Notify that a document couldn't be classified.
 */
function notifyClassificationFailed(filename) {
  var msg = "*DocScanner* — Needs review\n\n" +
    "*File:* `" + filename + "`\n" +
    "Could not auto-classify. Filed under *other* — " +
    "move it manually if needed.";
  sendTelegram(msg);
}

/**
 * Notify that a backup was created.
 */
function notifyBackupCreated(backupName, fileCount) {
  var msg = "*DocScanner* — Backup created\n\n" +
    "*Archive:* `" + backupName + "`\n" +
    "*Documents:* " + fileCount + " files backed up";
  sendTelegram(msg);
}

/**
 * Notify a daily summary.
 */
function notifyDailySummary(stats) {
  var msg = "*DocScanner* — Daily Summary\n\n" +
    "*Total documents:* " + stats.total + "\n" +
    "*Filed today:* " + stats.today + "\n" +
    "*By category:*\n";

  for (var cat in stats.byCategory) {
    msg += "  " + cat + ": " + stats.byCategory[cat] + "\n";
  }

  sendTelegram(msg);
}
