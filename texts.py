"""Text-message stats from an imessage-exporter HTML export.

Examples:
  python3 texts.py top                 # top 50 people by messages you sent, all time
  python3 texts.py top --year 2026     # top 50 for one year
  python3 texts.py top -n 100          # top 100
  python3 texts.py unreplied           # chats where they texted last and you never answered
  python3 texts.py unreplied --days 30 # only the last 30 days
"""
import argparse
from datetime import datetime, timedelta

from common import DEFAULT_EXPORT, chat_name, iter_chats


def top(args):
    rows = []
    for chat_id, msgs in iter_chats(args.export):
        if args.year:
            msgs = [m for m in msgs if m[1].year == args.year]
        sent = [m for m in msgs if m[0] == "sent"]
        if not sent:
            continue
        received = len(msgs) - len(sent)
        rows.append((len(sent), received, chat_name(chat_id, msgs), max(m[1] for m in sent)))
    rows.sort(reverse=True)
    print(f"{'#':>3}  {'Person':<32} {'Sent':>7} {'Received':>9}  Last texted")
    for i, (sent, received, name, last) in enumerate(rows[: args.n], 1):
        print(f"{i:>3}  {name[:32]:<32} {sent:>7,} {received:>9,}  {last:%b %d, %Y}")


def unreplied(args):
    cutoff = datetime.now() - timedelta(days=args.days) if args.days else None
    rows = []
    for chat_id, msgs in iter_chats(args.export):
        direction, when, _ = msgs[-1]
        if direction != "received":
            continue
        if cutoff and when < cutoff:
            continue
        # Skip chats you've never written in: usually codes, alerts and spam.
        if not any(m[0] == "sent" for m in msgs):
            continue
        rows.append((when, chat_name(chat_id, msgs)))
    rows.sort(reverse=True)
    print(f"{'Last message':<14} Person  (they texted last, you haven't replied)")
    for when, name in rows:
        print(f"{when:%b %d, %Y}  {name}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--export", default=DEFAULT_EXPORT, help="imessage-exporter output folder")
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("top", help="people you text the most")
    t.add_argument("-n", type=int, default=50)
    t.add_argument("--year", type=int)
    t.set_defaults(func=top)
    u = sub.add_parser("unreplied", help="chats waiting on your reply")
    u.add_argument("--days", type=int, help="only chats active in the last N days")
    u.set_defaults(func=unreplied)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
