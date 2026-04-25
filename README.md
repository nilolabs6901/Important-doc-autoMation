# DocScanner — Zero-Infrastructure Document Scanner

Scan important documents from your phone, auto-classify them, file them into organized Google Drive folders, and get Telegram notifications — with automated weekly backups and daily integrity checks.

**No server. No Docker. No VPS. Runs free forever on Google's infrastructure.**

## How It Works

```
Phone camera → Google Drive "Scan Inbox" folder
    ↓
Google Apps Script (runs every 5 min)
    ↓
OCR → Auto-classify → Move to category folder → Log to spreadsheet → Telegram alert
    ↓
Weekly automated backup + Daily integrity check
```

## Setup (One Time, ~10 Minutes)

### Step 1: Create the Apps Script Project

1. Go to [script.google.com](https://script.google.com)
2. Click **New Project**
3. Name it `DocScanner`

### Step 2: Add the Script Files

Delete the default `Code.gs` file. Then create these 5 files (File → New → Script):

| File name | Copy from |
|-----------|-----------|
| `Config` | [apps-script/Config.js](apps-script/Config.js) |
| `Main` | [apps-script/Main.js](apps-script/Main.js) |
| `Classifier` | [apps-script/Classifier.js](apps-script/Classifier.js) |
| `Telegram` | [apps-script/Telegram.js](apps-script/Telegram.js) |
| `Backup` | [apps-script/Backup.js](apps-script/Backup.js) |

Copy-paste the contents of each file from this repo into the corresponding Apps Script file.

### Step 3: Enable the Drive API

1. In the Apps Script editor, click **Services** (+ icon in the left sidebar)
2. Find **Drive API** and click **Add**

### Step 4: Set Up Telegram Notifications (Optional but Recommended)

1. Open Telegram and message [@BotFather](https://t.me/BotFather)
2. Send `/newbot`, pick a name, and copy the **bot token**
3. Send any message to your new bot
4. Open `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` in a browser
5. Find `"chat":{"id":123456789}` — that number is your **chat ID**
6. In Apps Script, go to **Project Settings** (gear icon) → **Script Properties**
7. Add two properties:
   - `TELEGRAM_BOT_TOKEN` = your bot token
   - `TELEGRAM_CHAT_ID` = your chat ID

### Step 5: Run Setup

1. In the Apps Script editor, select `setup` from the function dropdown (top toolbar)
2. Click **Run**
3. Grant permissions when prompted (Google will ask to authorize Drive and Spreadsheet access)
4. Check the **Execution log** — it should show all folders created and triggers set

If Telegram is configured, you'll get a confirmation message with a link to your Scan Inbox folder.

### Step 6: Start Scanning

**On Android:**
1. Open the Google Drive app
2. Tap the **+** button → **Scan**
3. Take a photo of your document
4. Save it to your **ImportantDocs → Scan Inbox** folder

**On iPhone:**
1. Open the Google Drive app
2. Tap the **+** button → **Use Camera**
3. Take a photo of your document
4. Save it to your **ImportantDocs → Scan Inbox** folder

**From any device:**
- Just drop/upload any PDF, photo, or image into the **Scan Inbox** folder

Within 5 minutes, the script will automatically:
- Extract text from the document via OCR
- Classify it into a category
- Move it to the right folder
- Log it to the audit spreadsheet
- Send you a Telegram notification

## Document Categories

| Category | Example Documents |
|----------|------------------|
| Tax | W-2s, 1099s, tax returns, IRS notices |
| Medical | Lab results, prescriptions, health records |
| Legal | Contracts, notarized documents, wills, court papers |
| Financial | Bank statements, invoices, receipts, credit card statements |
| Insurance | Policies, claims, coverage documents |
| Identity | Passports, driver's licenses, birth certificates, SSN cards |
| Property | Deeds, mortgages, leases, rental agreements |
| Employment | Offer letters, pay stubs, termination letters |
| Education | Transcripts, diplomas, certificates, student loans |
| Other | Anything that doesn't match the above |

## Google Drive Folder Structure

```
My Drive/
└── ImportantDocs/
    ├── Scan Inbox/          ← Drop files here
    ├── tax/
    ├── medical/
    ├── legal/
    ├── financial/
    ├── insurance/
    ├── identity/
    ├── property/
    ├── employment/
    ├── education/
    ├── other/
    ├── _Backups/            ← Weekly automated backups
    │   ├── backup_2025-01-05_020000/
    │   └── backup_2025-01-12_020000/
    └── DocScanner Log       ← Audit spreadsheet
```

## Backup Strategy (3 Layers)

1. **Google Drive** — All documents live in Google Drive with Google's own redundancy
2. **Weekly Backup** — Every Sunday at 2 AM, a full copy of all documents is created in the `_Backups` folder with a JSON manifest
3. **Daily Integrity Check** — Every day at 6 AM, the script verifies all logged documents still exist in Drive and alerts via Telegram if anything is missing

Old backups are automatically cleaned up (keeps the last 4 by default).

## Audit Trail

The **DocScanner Log** spreadsheet records every action:

| Timestamp | Action | Filename | Category | Status | Link |
|-----------|--------|----------|----------|--------|------|
| 2025-01-15 10:32 | FILED | w2_2024.pdf | tax (95%) | OK | [link] |
| 2025-01-15 10:33 | FILED | lab_results.jpg | medical (78%) | OK | [link] |
| 2025-01-19 02:00 | BACKUP | backup_2025-01-19 | 47 files | Completed | [link] |

## Customization

### Change Processing Frequency

Edit `processIntervalMinutes` in `Config.js`, then re-run `setup`.

### Add Custom Keywords

Edit the keyword patterns in `Classifier.js`. Each entry is `[/regex/gi, weight]`. Higher weight = stronger signal.

### Change Backup Schedule

Edit the trigger setup in `Main.js` → `setup()` function.

### Manually Reclassify a Document

In the Apps Script editor, run:
```javascript
reprocessFile("DRIVE_FILE_ID", "correct-category")
```

## Troubleshooting

**"Authorization required" error:**
Run the `setup` function again and re-grant permissions.

**Documents not being processed:**
Check the Execution log in Apps Script (Executions tab on the left). Make sure the `processInbox` trigger exists (Triggers tab).

**OCR not working:**
Make sure you enabled the **Drive API** in Services (Step 3). The built-in DriveApp doesn't support OCR — it needs the advanced Drive service.

**Telegram not sending:**
Check Script Properties for typos in the bot token and chat ID. You can test by running `sendTelegram("test")` manually from the editor.
