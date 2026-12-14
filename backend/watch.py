"""The watch list: upcoming artists the live site tracks before they're
featured, so they launch with real growth history (7 / 30 days) instead of
none. Never shown on the site; kept in the database, not seed.py, because
the code is public. The live server's scheduled refresh snapshots each one
about once a day (YouTube views + subscribers, Instagram followers).

Use the SAME slug the artist will get in seed.py: when they're published,
the homepage scout growth picks up this history automatically.

    USE_LIVE_DB=1 python -m backend.watch list
    USE_LIVE_DB=1 python -m backend.watch add <slug> "<Name>" --instagram <url> [--youtube <url>]
    USE_LIVE_DB=1 python -m backend.watch remove <slug> [--forget]
    USE_LIVE_DB=1 python -m backend.watch show <slug>

(Without USE_LIVE_DB=1 these work on the local data.db, which the live site
never sees.) This command makes no API calls; the live server does the
tracking on its own schedule.
"""

import argparse
import os
import sys

from . import db


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m backend.watch", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="every watched artist and how much history they have")
    a = sub.add_parser("add", help="start tracking an upcoming artist (or update their links)")
    a.add_argument("slug")
    a.add_argument("name")
    a.add_argument("--instagram", help="https://www.instagram.com/<user>/")
    a.add_argument("--youtube", help="their channel URL (youtube.com/channel/UC...) or any of their video URLs")
    r = sub.add_parser("remove", help="stop tracking (keeps the history unless --forget)")
    r.add_argument("slug")
    r.add_argument("--forget", action="store_true", help="also delete the snapshots taken so far")
    s = sub.add_parser("show", help="every snapshot taken for one artist")
    s.add_argument("slug")
    args = ap.parse_args(argv)

    try:  # DATABASE_URL lives in .env; without it USE_LIVE_DB=1 silently used data.db
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    if os.environ.get("USE_LIVE_DB", "").strip() == "1" and not db.using_postgres():
        sys.exit("USE_LIVE_DB=1 but no DATABASE_URL found in .env, so this would only change data.db.")
    db.ensure_schema()  # never init_db(): it would sync a local draft seed.py into the live DB
    if args.cmd == "add":
        if not args.instagram and not args.youtube:
            sys.exit("Give at least --instagram or --youtube, or there's nothing to track.")
        db.watch_add(args.slug, args.name, args.instagram, args.youtube)
        print(f"Watching {args.name} ({args.slug}). The live server takes their first snapshot "
              f"at its next scheduled refresh (within ~4 hours), then about once a day.")
    elif args.cmd == "remove":
        db.watch_remove(args.slug, keep_history=not args.forget)
        print(f"Stopped watching {args.slug}" + (" and deleted their snapshots." if args.forget else " (history kept)."))
    elif args.cmd == "show":
        rows = db.watch_snapshots(args.slug)
        if not rows:
            print("No snapshots yet.")
        for x in rows:
            print(f"{x['captured_at'][:16]}  YouTube views={x['youtube_views']}  subs={x['youtube_subs']}  IG followers={x['instagram_followers']}")
    else:
        items = db.watch_list()
        published = {w["slug"] for w in items if db.get_artist(w["slug"])}
        if not items:
            print("Nobody on the watch list.")
        for w in items:
            rows = db.watch_snapshots(w["slug"])
            span = f"{len(rows)} snapshots" + (f", since {rows[0]['captured_at'][:10]}" if rows else "")
            live = " (published: regular snapshots now)" if w["slug"] in published else ""
            print(f"{w['slug']:<18} {w['name']:<18} {span}{live}")
            print(f"{'':<18} IG {w['instagram_url'] or '-'}  YT {w['youtube_url'] or '-'}")


if __name__ == "__main__":
    main()
