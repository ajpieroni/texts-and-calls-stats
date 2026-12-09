"""Phone-call stats from a copy of the macOS call history database.

Examples:
  python3 calls.py                # everything your Mac has
  python3 calls.py --year 2026    # one year
  python3 calls.py --top 20       # longer people lists

Names are matched from your iMessage export (each 1:1 chat file is named by phone number).
Without an export, people show up as phone numbers.
"""
import argparse
import os
from collections import Counter, defaultdict
from datetime import timedelta

from common import DEFAULT_CALLS, DEFAULT_EXPORT, load_calls, phone_to_name


def hours(seconds):
    return f"{seconds / 3600:.1f}h"


def time_of_day(hour):
    if 6 <= hour < 12:
        return "Morning (6am-12pm)"
    if 12 <= hour < 17:
        return "Afternoon (12-5pm)"
    if 17 <= hour < 21:
        return "Evening (5-9pm)"
    return "Night (9pm-6am)"


def section(title):
    print(f"\n== {title}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", default=DEFAULT_CALLS, help="copied CallHistory.storedata")
    p.add_argument("--export", default=DEFAULT_EXPORT, help="imessage-exporter folder, for names")
    p.add_argument("--year", type=int)
    p.add_argument("--top", type=int, default=10)
    args = p.parse_args()

    names = phone_to_name(args.export) if os.path.isdir(args.export) else {}
    calls = load_calls(args.db, names)
    if not calls:
        raise SystemExit("No calls found in that database.")
    print(f"Call history on this Mac runs {min(c['when'] for c in calls):%b %d, %Y} "
          f"to {max(c['when'] for c in calls):%b %d, %Y}.")
    if args.year:
        calls = [c for c in calls if c["when"].year == args.year]
    connected = [c for c in calls if c["seconds"] > 0]
    n = args.top

    section("Overview")
    print(f"{len(calls)} calls, {len(connected)} connected, {hours(sum(c['seconds'] for c in calls))} talk time")
    print(f"You placed {sum(c['you_called'] for c in calls)}; "
          f"average connected call {sum(c['seconds'] for c in connected) / max(1, len(connected)) / 60:.0f} min")

    per = defaultdict(lambda: dict(calls=0, connected=0, seconds=0, placed=0))
    for c in calls:
        s = per[c["who"]]
        s["calls"] += 1
        s["seconds"] += c["seconds"]
        s["placed"] += c["you_called"]
        s["connected"] += c["seconds"] > 0

    section("Most talk time")
    print(f"{'Person':<28} {'Calls':>5} {'Talk':>6} {'Avg':>6} {'You placed':>10}")
    for who, s in sorted(per.items(), key=lambda kv: -kv[1]["seconds"])[:n]:
        avg = s["seconds"] / max(1, s["connected"]) / 60
        print(f"{who[:28]:<28} {s['calls']:>5} {hours(s['seconds']):>6} {avg:>5.0f}m {s['placed']:>10}")

    section("Most calls")
    for who, s in sorted(per.items(), key=lambda kv: -kv[1]["calls"])[:n]:
        print(f"{who[:28]:<28} {s['calls']:>5}")

    section("Longest calls")
    for c in sorted(connected, key=lambda c: -c["seconds"])[:5]:
        mins = c["seconds"] // 60
        print(f"{c['who'][:28]:<28} {mins // 60}h {mins % 60:02d}m  {c['when']:%a %b %d, %I:%M%p}  "
              f"{'you called' if c['you_called'] else 'they called'}")

    section("Talk time by time of day")
    tod = Counter()
    for c in connected:
        tod[time_of_day(c["when"].hour)] += c["seconds"]
    for k, v in tod.most_common():
        print(f"{k:<20} {hours(v)}")
    peak = Counter(c["when"].hour for c in connected).most_common(1)
    if peak:
        h = peak[0][0]
        print(f"Busiest hour: {h % 12 or 12}{'am' if h < 12 else 'pm'} ({peak[0][1]} connected calls)")

    section("Talk time by weekday")
    wd = Counter()
    for c in connected:
        wd[c["when"].strftime("%A")] += c["seconds"]
    for k, v in wd.most_common():
        print(f"{k:<10} {hours(v)}")

    section("Talk time by month")
    mo = Counter()
    for c in connected:
        mo[c["when"].strftime("%Y-%m")] += c["seconds"]
    for k in sorted(mo):
        print(f"{k}  {hours(mo[k])}")

    by_person = defaultdict(list)
    for c in connected:
        by_person[c["who"]].append(c["when"])

    section("Most calls with one person in any 7-day window")
    windows = []
    for who, times in by_person.items():
        times.sort()
        best, start, j = 0, None, 0
        for i, t in enumerate(times):
            while t - times[j] > timedelta(days=7):
                j += 1
            if i - j + 1 > best:
                best, start = i - j + 1, times[j]
        windows.append((best, who, start))
    for best, who, start in sorted(windows, key=lambda w: -w[0])[:n]:
        if best > 1:
            print(f"{who[:28]:<28} {best} calls, week of {start:%b %d, %Y}")

    section("Weeks in a row with a connected call")
    streaks = []
    for who, times in by_person.items():
        weeks = sorted({(t - timedelta(days=t.weekday())).date() for t in times})
        best = cur = 1
        for a, b in zip(weeks, weeks[1:]):
            cur = cur + 1 if (b - a).days == 7 else 1
            best = max(best, cur)
        streaks.append((best, len(weeks), who))
    for best, total, who in sorted(streaks, reverse=True)[:n]:
        if best > 1:
            print(f"{who[:28]:<28} {best}-week streak ({total} weeks with a call)")

    days = Counter(c["when"].date() for c in connected)
    if days:
        d, k = days.most_common(1)[0]
        print(f"\nBusiest call day: {d:%b %d, %Y} ({k} connected calls)")

    section("Missed calls")
    # A call that never connected (0 seconds). This can't tell "missed" from "declined".
    out_tot, out_miss, in_tot, in_miss = Counter(), Counter(), Counter(), Counter()
    for c in calls:
        if c["you_called"]:
            out_tot[c["who"]] += 1
            out_miss[c["who"]] += c["seconds"] == 0
        else:
            in_tot[c["who"]] += 1
            in_miss[c["who"]] += c["seconds"] == 0
    print(f"Your calls that went unanswered: {sum(out_miss.values())} of {sum(out_tot.values())}")
    print(f"Their calls you didn't pick up:  {sum(in_miss.values())} of {sum(in_tot.values())}")
    print("\nWho most often doesn't pick up when you call:")
    for who, k in out_miss.most_common(n):
        if k:
            print(f"  {who[:28]:<28} {k} of {out_tot[who]}")
    print("\nWhose calls you most often don't pick up:")
    for who, k in in_miss.most_common(n):
        if k:
            print(f"  {who[:28]:<28} {k} of {in_tot[who]}")


if __name__ == "__main__":
    main()
