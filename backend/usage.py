"""Guards that protect the live site's free API allowances.

The live site (Render) and any local copy use the SAME Spotify / YouTube /
Instagram keys, so every call made while working locally comes out of the
live site's allowance. Overuse has already gotten Spotify blocked for about
a day. So:

- Live API calls happen only on the host (Render sets RENDER), or locally
  when you opt in with LIVE_APIS=1. Otherwise everything is served from the
  saved copies in the database's api_cache table, and fetches raise
  OfflineError instead of calling out.
- When a service rate-limits us, the "blocked until" time is saved in the
  database (not just in memory), so a restart or a second server waits it
  out instead of retrying and making the block longer.
- NOTHING a visitor does can make a live call. Live calls are allowed only
  inside `scheduled()`, which wraps the stats refresh started by the
  server's own 4-hour timer (app._refresh_timer), the admin-token POST
  /api/refresh, or `python -m backend.refresh`. Every page and API a visitor
  can reach serves the saved copies, however old, so spamming the site can't
  spend any API allowance.
"""

import contextlib
import os
import threading
import time
from datetime import datetime, timedelta, timezone


class OfflineError(RuntimeError):
    """Raised instead of making a live API call when live calls are off."""


_local = threading.local()


@contextlib.contextmanager
def scheduled():
    """Allow live API calls for the code inside (the scheduled refresh only)."""
    _local.on = True
    try:
        yield
    finally:
        _local.on = False


def on_host():
    return bool(os.environ.get("RENDER"))


def live_apis():
    allowed_here = on_host() or os.environ.get("LIVE_APIS", "").strip() == "1"
    return allowed_here and getattr(_local, "on", False)


def require_live(service):
    if not live_apis():
        raise OfflineError(
            f"Live {service} calls are off on this machine (saved data only). "
            "Set LIVE_APIS=1 to allow them."
        )


def blocked_until(service):
    """Epoch seconds until which the service asked us to stop (0 if not)."""
    from . import db

    row = db.cache_get(f"blocked:{service}")
    return float(row.get("until", 0)) if row else 0.0


def is_blocked(service):
    return time.time() < blocked_until(service)


def block(service, seconds):
    from . import db

    db.cache_put(f"blocked:{service}", {"until": time.time() + seconds})
    alert(f"blocked:{service}:{int(time.time() // 3600)}",
          f"{service} blocked us for about {int(seconds // 60)} minutes",
          f"{service} rate-limited the site, so live {service} calls are paused until "
          f"{datetime.fromtimestamp(time.time() + seconds, timezone.utc):%Y-%m-%d %H:%M} UTC. "
          "Visitors still see the saved copies. Nothing to do unless it keeps happening.")


# ------------------------------------------------------------ usage meter ----
# Counts the calls the site makes to the services that have real quotas, warns
# by email at WARN_AT of the quota and stops that service (until the window
# ends) at STOP_AT, so a runaway can never burn the whole allowance. Visitors
# are never affected: they only ever see saved copies.
#   YouTube Data API: 10,000 units a day (resets midnight Pacific). A normal
#   channel/video lookup costs 1 unit, a search costs 100.
#   Instagram Graph API: about 200 calls an hour for the app.
# Spotify publishes no number; its 429 blocks are saved and emailed above.
LIMITS = {
    "youtube": {"limit": int(os.environ.get("YOUTUBE_DAILY_UNITS", "10000")), "window": "day"},
    "instagram": {"limit": int(os.environ.get("INSTAGRAM_HOURLY_CALLS", "200")), "window": "hour"},
}
WARN_AT = 0.70
STOP_AT = 0.90


def _window(service):
    """(bucket id, seconds until this window ends)."""
    now = datetime.now(timezone.utc)
    if LIMITS[service]["window"] == "hour":
        return now.strftime("%Y%m%d%H"), 3600 - (now.minute * 60 + now.second)
    try:
        from zoneinfo import ZoneInfo
        local = now.astimezone(ZoneInfo("America/Los_Angeles"))
    except Exception:  # noqa: BLE001
        local = now - timedelta(hours=8)
    end = (local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return local.strftime("%Y%m%d"), max(60, int((end - local).total_seconds()))


def used(service):
    from . import db

    bucket, _ = _window(service)
    row = db.cache_get(f"usage:{service}:{bucket}")
    return int(row.get("n", 0)) if row else 0


def note(service, units=1):
    """Count `units` of calls to a metered service; warn / stop at the
    thresholds. Call right before making the live call."""
    from . import db

    if service not in LIMITS:
        return
    bucket, left = _window(service)
    n = used(service) + units
    db.cache_put(f"usage:{service}:{bucket}", {"n": n})
    lim = LIMITS[service]["limit"]
    pct = n / lim
    name = service.capitalize()
    per = "today" if LIMITS[service]["window"] == "day" else "this hour"
    if pct >= STOP_AT:
        db.cache_put(f"blocked:{service}", {"until": time.time() + left})
        alert(f"stop:{service}:{bucket}", f"{name} is at {int(pct * 100)}% of its quota, so I stopped live {name} calls {per}",
              f"The site has used {n} of {lim} {name} {'units' if service == 'youtube' else 'calls'} {per}. "
              f"Live {name} calls are paused until the window resets (about {left // 60} minutes). "
              "Visitors still see saved data. Find out what is spending it before it resets.")
    elif pct >= WARN_AT:
        alert(f"warn:{service}:{bucket}", f"{name} is at {int(pct * 100)}% of its quota {per}",
              f"The site has used {n} of {lim} {name} {'units' if service == 'youtube' else 'calls'} {per}. "
              f"At {int(STOP_AT * 100)}% it will stop making {name} calls until the window resets.")


def alert(key, subject, body):
    """Email the owner once per key (Resend, NOTIFY_EMAIL), and log it."""
    from . import db

    print(f"[usage] {subject}")
    if db.cache_get(f"alerted:{key}"):
        return
    db.cache_put(f"alerted:{key}", {"at": time.time()})
    try:
        from . import newsletter

        newsletter.send_alert(f"Quigley Discovery: {subject}", body)
    except Exception as e:  # noqa: BLE001
        print(f"[usage] couldn't send the alert email: {e}")


def status():
    """Where each metered service stands right now (for /api/usage and the CLI)."""
    out = {}
    for svc, cfg in LIMITS.items():
        n = used(svc)
        out[svc] = {"used": n, "limit": cfg["limit"], "window": cfg["window"],
                    "percent": round(n / cfg["limit"] * 100, 1),
                    "paused_until": blocked_until(svc) or None}
    out["spotify"] = {"paused_until": blocked_until("spotify") or None}
    return out


if __name__ == "__main__":
    # python -m backend.usage   (USE_LIVE_DB=1 to read the live site's counts)
    from dotenv import load_dotenv

    load_dotenv()
    from . import db

    db.init_db()
    for svc, v in status().items():
        if "used" in v:
            print(f"{svc:<10} {v['used']:>6} of {v['limit']} per {v['window']}  ({v['percent']}%)"
                  + ("  PAUSED" if v["paused_until"] and v["paused_until"] > time.time() else ""))
        else:
            print(f"{svc:<10} " + ("PAUSED (rate-limited)" if v["paused_until"] and v["paused_until"] > time.time() else "ok"))
