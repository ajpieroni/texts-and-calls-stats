"""Write a CSV of everyone you've texted or called: last texted, last talked (connected call), counts.

Handy for importing into Notion, a spreadsheet or any personal CRM.

  python3 last_contact.py                     # writes last_contact.csv
  python3 last_contact.py -o ~/Desktop/people.csv
"""
import argparse
import csv
import os

from common import DEFAULT_CALLS, DEFAULT_EXPORT, chat_name, iter_chats, load_calls


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--export", default=DEFAULT_EXPORT)
    p.add_argument("--db", default=DEFAULT_CALLS)
    p.add_argument("-o", "--out", default="last_contact.csv")
    args = p.parse_args()

    people = {}
    for chat_id, msgs in iter_chats(args.export):
        sent = [m[1] for m in msgs if m[0] == "sent"]
        people[chat_id] = dict(name=chat_name(chat_id, msgs), phone_or_email=chat_id,
                               texts_sent=len(sent), texts_received=len(msgs) - len(sent),
                               last_texted=max(sent).date().isoformat() if sent else "",
                               last_talked="", calls=0)

    if os.path.exists(args.db):
        for c in load_calls(args.db):
            row = people.setdefault(c["number"], dict(name=c["who"], phone_or_email=c["number"], texts_sent=0,
                                                      texts_received=0, last_texted="", last_talked="", calls=0))
            row["calls"] += 1
            if c["seconds"] > 0:
                day = c["when"].date().isoformat()
                row["last_talked"] = max(row["last_talked"], day)

    rows = sorted(people.values(), key=lambda r: -r["texts_sent"])
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} people to {args.out}")


if __name__ == "__main__":
    main()
