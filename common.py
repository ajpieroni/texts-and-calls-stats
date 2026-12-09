"""Shared helpers: read an imessage-exporter HTML export and the macOS call history database.

Only the Python standard library is used. Nothing is sent anywhere; everything runs on your Mac.
"""
import os
import re
import sqlite3
from collections import Counter
from datetime import datetime, timezone

DEFAULT_EXPORT = os.path.expanduser("~/Desktop/imessage_export")
DEFAULT_CALLS = os.path.expanduser("~/Desktop/callhistory/CallHistory.storedata")

# One message in the exported HTML looks like:
#   <div class="sent iMessage"> ... <a title="Reveal in Messages app" ...>May 15, 2022  5:23:59 PM</a> ... <span class="sender">Me</span>
#   <div class="received"> ...                                                                    <span class="sender">Jane Doe</span>
_MSG = re.compile(
    r'<div class="(sent|received)[^"]*">.*?'
    r'<a title="Reveal in Messages app"[^>]*>([^<]+)</a>.*?'
    r'<span class="sender">([^<]*)</span>',
    re.S,
)
_TS_FORMAT = "%b %d, %Y %I:%M:%S %p"


def parse_time(text):
    try:
        return datetime.strptime(" ".join(text.split()), _TS_FORMAT)
    except ValueError:
        return None


def is_group_chat(filename):
    # Group chats are named "Chat Name - 123.html" or "+1555..., +1555....html"
    return "," in filename or " - " in filename


def iter_chats(export_dir=DEFAULT_EXPORT, include_groups=False):
    """Yield (chat_id, messages) for each exported chat.

    chat_id is the file name without .html (a phone number, email or group name).
    messages is a list of (direction, datetime, sender) with direction "sent" or "received".
    """
    for name in sorted(os.listdir(export_dir)):
        if not name.endswith(".html") or name == "orphaned.html":
            continue
        if not include_groups and is_group_chat(name):
            continue
        path = os.path.join(export_dir, name)
        with open(path, encoding="utf-8", errors="ignore") as fh:
            text = fh.read()
        messages = []
        for direction, ts, sender in _MSG.findall(text):
            dt = parse_time(ts)
            if dt:
                messages.append((direction, dt, sender.strip()))
        if messages:
            yield name[:-5], messages


def chat_name(chat_id, messages):
    """Best display name for a 1:1 chat: the most common sender name on received messages."""
    names = Counter(s for d, _, s in messages if d == "received" and s)
    return names.most_common(1)[0][0] if names else chat_id


def phone_to_name(export_dir=DEFAULT_EXPORT):
    """Map phone numbers/emails to contact names using the 1:1 chat files."""
    mapping = {}
    for chat_id, messages in iter_chats(export_dir):
        name = chat_name(chat_id, messages)
        if not name.startswith("+"):
            mapping[chat_id] = name
    return mapping


def normalize_number(addr):
    digits = re.sub(r"[^\d+]", "", addr or "")
    if digits and not digits.startswith("+"):
        digits = "+1" + digits if len(digits) == 10 else "+" + digits
    return digits


def load_calls(db_path=DEFAULT_CALLS, names=None):
    """Return a list of calls: dict(who, number, when, seconds, you_called).

    who is the contact name when it can be matched, else the number.
    Times are converted to your Mac's local time zone.
    """
    names = names or {}
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    calls = []
    query = "SELECT ZADDRESS, ZNAME, ZDURATION, ZDATE, ZORIGINATED FROM ZCALLRECORD"
    for addr, label, seconds, stamp, originated in db.execute(query):
        if isinstance(addr, bytes):
            addr = addr.decode(errors="ignore")
        number = normalize_number(addr)
        who = names.get(number) or (label or "").strip() or number or "Unknown"
        # ZDATE counts seconds from Jan 1, 2001 (Apple's epoch); 978307200 converts it to Unix time.
        when = datetime.fromtimestamp(stamp + 978307200, timezone.utc).astimezone()
        calls.append(dict(who=who, number=number, when=when,
                          seconds=int(seconds or 0), you_called=bool(originated)))
    return calls
