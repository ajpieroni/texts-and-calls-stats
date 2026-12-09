# Texts & Calls Stats

See who you text and call the most, who you haven't replied to, who misses your calls (and whose calls you miss), and when you talk, all from your own Mac.

Everything runs locally. Nothing is uploaded anywhere.

**You need:** a Mac signed in to the same Apple ID as your iPhone, with **Messages in iCloud** turned on, plus Python 3 (`python3 --version` in Terminal; if it's missing, macOS offers to install it).

---

## 1. Let Terminal read your messages and calls

macOS blocks apps from reading your Messages and call history until you allow it.

1. Open **System Settings → Privacy & Security → Full Disk Access**.
2. Turn on **Terminal** (click **+** if it's not listed).
3. Quit and reopen Terminal.

## 2. Export your iMessages

Install [imessage-exporter](https://github.com/ReagentX/imessage-exporter), a free, open-source tool. You'll need [Homebrew](https://brew.sh) for this command:

```bash
brew install imessage-exporter
```

Export every chat as HTML. Leaving out photos and videos keeps it small and fast:

```bash
imessage-exporter -f html -c disabled -o ~/Desktop/imessage_export
```

You'll get a folder on your Desktop with one file per chat. Open any of them in a browser to read the conversation.

> **Tip:** if your disk is nearly full, iCloud may offload these files and the scripts will hang. Right-click the folder in Finder and choose **Keep Downloaded**.

## 3. Copy your call history

Your Mac keeps a copy of your iPhone's call history (if **iPhone Cellular Calls** is on in FaceTime settings). Copy it somewhere the scripts can read:

```bash
mkdir -p ~/Desktop/callhistory && cp ~/Library/Application\ Support/CallHistoryDB/CallHistory.storedata* ~/Desktop/callhistory/
```

Your Mac usually only has recent calls (often about a year and a half), not your whole history.

## 4. Get the scripts

```bash
git clone https://github.com/ajpieroni/texts-and-calls-stats.git ~/texts-and-calls-stats
cd ~/texts-and-calls-stats
```

No `git`? Click **Code → Download ZIP** on GitHub instead, unzip it, and `cd` into the folder.

## 5. Run them

### Who you text the most

```bash
python3 texts.py top                # all time, top 50
python3 texts.py top --year 2026    # just this year
python3 texts.py top -n 100         # top 100
```

### Who you haven't replied to

Chats where they texted last and you never answered. Chats you've never written in (verification codes, alerts, spam) are skipped.

```bash
python3 texts.py unreplied --days 60
```

### Your calls

```bash
python3 calls.py               # everything your Mac has
python3 calls.py --year 2026   # one year
```

This prints:
- **Overview:** total calls, how many connected, talk time, how many you placed
- **Most talk time** and **most calls**, per person, with average call length
- **Longest calls**
- **Talk time by time of day, weekday and month**, plus your busiest hour
- **Most calls with one person in any 7-day window**
- **Weeks in a row** you had a call with someone
- **Missed calls both ways:** who doesn't pick up when you call, and whose calls you don't pick up

A "missed" call is any call that never connected, so declined calls count too.

### A spreadsheet of everyone

```bash
python3 last_contact.py -o ~/Desktop/people.csv
```

One row per person: name, number, texts sent and received, **last texted**, **last talked** (last connected call) and number of calls. Import it into Notion, Google Sheets or any personal CRM to keep track of who you haven't talked to in a while.

---

## How it works

**Texts.** `imessage-exporter` writes one HTML file per chat, named by phone number or email (group chats are named after the group). Every message in the file is marked *sent* or *received*, with a timestamp and the sender's name. The scripts count those. A 1:1 chat's name comes from the sender name on the messages you received. Group chats are left out of the people rankings.

**Calls.** `CallHistory.storedata` is a SQLite database. The scripts read the `ZCALLRECORD` table:

| Column | Meaning |
|---|---|
| `ZADDRESS` | Phone number |
| `ZDURATION` | Length in seconds (0 means it never connected) |
| `ZDATE` | When, in seconds since Jan 1, 2001 |
| `ZORIGINATED` | 1 if you placed the call |

Numbers are matched to names using the chat file names from your iMessage export. Try it yourself:

```bash
sqlite3 ~/Desktop/callhistory/CallHistory.storedata "SELECT ZADDRESS, COUNT(*) AS calls, ROUND(SUM(ZDURATION)/3600.0,1) AS hours FROM ZCALLRECORD GROUP BY ZADDRESS ORDER BY hours DESC LIMIT 10;"
```

## Good to know

- **Older messages** may be missing if your Mac never downloaded them from iCloud. Open Messages and let it sync before exporting.
- **Same person, two numbers** (or a number and an email) are counted separately.
- **Your data stays yours.** The export and the CSV contain private conversations and numbers. Don't commit them to a repo or share them.
