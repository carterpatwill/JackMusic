"""Go-live check: do this week's reels (and photos) really work on the site?

    .venv/bin/python -m backend.check_live                 # the live site
    .venv/bin/python -m backend.check_live http://localhost:8000

Reads the site's own public pages and API, like a visitor (no API keys, no
database, no YouTube/Instagram/Spotify calls). For each artist of the newest
week it checks:
  - 5 reels in their homepage phone/feed (/api/artist/<slug>/top-reels),
  - every reel has a saved video file and thumbnail, and both open (200),
  - no reel shows twice,
  - their card photo and profile photos load.
Prints every problem and exits 1 if there is one. Run it after every push
of a new week, and again once the first live refresh has run (new artists
have no saved reels until then). The site keeps API answers ~5 minutes, so
re-run after that if a refresh just happened.
"""

import sys

import requests

SITE = "https://www.quigleydiscovery.com"
WANT_REELS = 5
UA = {"User-Agent": "QuigleyDiscovery-check/1.0"}


def _ok(url, video=False):
    """True if the file opens. Videos: only the first bytes."""
    try:
        headers = dict(UA, Range="bytes=0-1023") if video else UA
        r = requests.get(url, headers=headers, timeout=20, stream=True)
        r.close()
        return r.status_code in (200, 206)
    except requests.RequestException:
        return False


def check(site=SITE):
    site = site.rstrip("/")
    problems = []
    data = requests.get(f"{site}/api/artists", headers=UA, timeout=30).json()
    artists = data["artists"] if isinstance(data, dict) else data
    print(f"{site}: {len(artists)} artists this week")
    for a in artists:
        slug, name = a["slug"], a["name"]
        bad = []
        try:
            reels = requests.get(f"{site}/api/artist/{slug}/top-reels", headers=UA, timeout=30).json()["reels"]
        except Exception as e:  # noqa: BLE001 - report it, keep checking the others
            reels, bad = [], [f"top-reels failed: {e}"]
        if len(reels) < WANT_REELS:
            bad.append(f"only {len(reels)} of {WANT_REELS} reels (add picks in seed.py MUSIC_REELS)")
        codes = [r["url"].rstrip("/").split("/")[-1] for r in reels]
        if len(set(codes)) != len(codes):
            bad.append("the same reel shows twice")
        for code, r in zip(codes, reels):
            if not r.get("video"):
                bad.append(f"reel {code}: no saved video (shows Instagram's player instead)")
            elif not _ok(r["video"], video=True):
                bad.append(f"reel {code}: saved video doesn't open (link expired?)")
            if r.get("thumb") and not _ok(r["thumb"]):
                bad.append(f"reel {code}: thumbnail doesn't open")
        card = (a.get("card_photo") or "").lstrip("/")
        card = card if card.startswith("assets/") else f"assets/{card}" if card else None
        photos = [card] + [f"assets/profile-photos/{slug}-{i}.jpg" for i in (1, 2, 3)]
        for p in filter(None, dict.fromkeys(photos)):
            if not _ok(f"{site}/{p}"):
                bad.append(f"photo {p} doesn't load")
        print(f"  {'OK ' if not bad else 'BAD'} {name}: {len(reels)} reels, "
              f"{sum(1 for r in reels if r.get('video'))} with video")
        for b in bad:
            print(f"      - {b}")
        problems += [f"{name}: {b}" for b in bad]
    return problems


def main():
    problems = check(sys.argv[1] if len(sys.argv) > 1 else SITE)
    if problems:
        print(f"\n{len(problems)} problem(s). Fix before calling the week live.")
        sys.exit(1)
    print("\nAll reels and photos work.")


if __name__ == "__main__":
    main()
