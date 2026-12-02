"""Song previews for the record player on artist profiles: up to 10 songs per
artist with album art and a 30-second preview clip, from Apple's free iTunes
API (no key; Spotify's API no longer gives previews or top tracks on this
tier, and Deezer's catalog misses most of our artists).

Same rules as the other services (usage.py): fetched only inside the
scheduled refresh, saved in api_cache, visitors get the saved copy.

Which songs: the artist's FULL Apple catalog (seed.APPLE_MUSIC_IDS; Apple's
name search only returns a slice of it), ranked by popularity, which Apple
doesn't give, so we use the YouTube views of the matching video from the
uploads the site already saves (history.py), then newest first. Hand-picks
in seed.SONG_PICKS go on top / come off.

An artist missing from APPLE_MUSIC_IDS is found by name search instead, and
kept only if one of their songs matches a release in their saved Spotify
discography (a same-name act could slip in otherwise).
"""

import re
import time

import requests

from . import db, usage

API = "https://itunes.apple.com/search"
LOOKUP = "https://itunes.apple.com/lookup"
TIMEOUT = 15
HEADERS = {"User-Agent": "QuigleyDiscovery/1.0 (independent music discovery site)"}
MAX_TRACKS = 10
FRESH_FOR = 24 * 3600        # this week's artists: refetch daily
PAST_FRESH_FOR = 14 * 86400  # past weeks' artists: every two weeks
VERSION = 2                  # bump to refetch everyone when the picking rules change


def _key(slug):
    return f"previews:{slug}"


def norm(title):
    """Comparable title: lowercase words, no brackets ("(feat. X)", "[Remix]",
    "(Official Video)") or punctuation. "ESCAPE THE FATE Pt. 2 (ft. X)" ->
    "escape the fate pt 2"."""
    t = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", (title or "").lower())
    return " ".join(re.sub(r"[^\w]+", " ", t).split())


def _picks(slug):
    from . import seed
    p = getattr(seed, "SONG_PICKS", {}).get(slug) or {}
    return [norm(x) for x in p.get("add") or []], {norm(x) for x in p.get("drop") or []}


def _is_pick(title_norm, pick):
    return title_norm == pick or title_norm.startswith(pick + " ")


def saved(slug):
    """The saved song list for an artist ([] if none). Never calls out.
    Songs in seed.SONG_PICKS "drop" are left out right away."""
    data = db.cache_get(_key(slug))
    _, drop = _picks(slug)
    return [t for t in (data or {}).get("tracks") or [] if norm(t["title"]) not in drop]


def _spotify_titles(artist):
    sp = db.cache_get(f"spotify:artist:{artist.get('spotify_id')}") if artist.get("spotify_id") else None
    return {norm(a.get("name")) for a in (sp or {}).get("albums", [])}


def _youtube_views(artist):
    """{normalized video title: views} from the saved uploads (no API call)."""
    ch = artist.get("youtube_channel_id")
    videos = db.cache_get(f"youtube:videos:{ch}") if ch else None
    return [(f" {norm(v.get('title'))} ", v.get("views") or 0) for v in videos or []]


def _views_for(title_norm, videos):
    if len(title_norm) < 3:
        return 0
    needle = f" {title_norm} "
    return max((views for vt, views in videos if needle in vt), default=0)


def _get(url, **params):
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT, params=params)
    r.raise_for_status()
    return r.json().get("results", [])


def fetch(artist):
    """Load the artist's Apple catalog and save their top songs. Live call:
    only from the scheduled refresh (usage.require_live raises otherwise)."""
    usage.require_live("iTunes")
    from . import seed

    name = re.sub(r"[^\w\s&'.-]", "", artist["name"]).strip().lower()  # "Themba!" -> "themba"
    apple_id = getattr(seed, "APPLE_MUSIC_IDS", {}).get(artist["slug"])
    check_spotify = False
    if not apple_id:
        found = [x for x in _get(API, term=name, entity="song", attribute="artistTerm", limit=60, country="US")
                 if (x.get("artistName") or "").lower().startswith(name)]
        if not found:
            db.cache_put(_key(artist["slug"]), {"tracks": [], "v": VERSION})
            return []
        apple_id, check_spotify = found[0]["artistId"], True
    songs = [x for x in _get(LOOKUP, id=apple_id, entity="song", limit=200, country="US")
             if x.get("wrapperType") == "track" and x.get("previewUrl")
             and (x.get("artistName") or "").lower().startswith(name)]  # their own songs, not features

    add, drop = _picks(artist["slug"])
    videos = _youtube_views(artist)

    def pick_rank(t):
        return next((k for k, p in enumerate(add) if _is_pick(t, p)), len(add))

    ranked = []
    for x in songs:
        t = norm(x.get("trackName"))
        ranked.append((pick_rank(t), -_views_for(t, videos), x.get("releaseDate") or "", t, x))
    ranked.sort(key=lambda r: r[2], reverse=True)    # newest first...
    ranked.sort(key=lambda r: (r[0], r[1]))          # ...within picks first, then most viewed
    seen, tracks = set(), []
    for _, _, _, t, x in ranked:
        if not t or t in seen or t in drop:
            continue
        seen.add(t)
        art = (x.get("artworkUrl100") or "").replace("100x100bb", "600x600bb")
        tracks.append({"title": x["trackName"].strip(), "album": x.get("collectionName") or "",
                       "preview": x["previewUrl"], "art": art,
                       "url": x.get("trackViewUrl") or ""})
        if len(tracks) >= MAX_TRACKS:
            break
    if check_spotify:
        known = _spotify_titles(artist)
        if known and not any(norm(t["title"]) in known or norm(t["album"]) in known for t in tracks):
            tracks = []  # probably a different act with the same name
    db.cache_put(_key(artist["slug"]), {"tracks": tracks, "v": VERSION})
    return tracks


def refresh_due(artists, current_week):
    """Refetch any artist whose saved list is stale, from older picking rules,
    or missing a hand-picked song (called from the scheduled refresh).
    Per-artist failures are skipped, not raised."""
    done = 0
    for a in artists:
        max_age = FRESH_FOR if a["week_of"] == current_week else PAST_FRESH_FOR
        data = db.cache_get(_key(a["slug"]), max_age=max_age)
        add, _ = _picks(a["slug"])
        have = [norm(t["title"]) for t in (data or {}).get("tracks") or []]
        if (data is not None and data.get("v") == VERSION
                and all(any(_is_pick(h, p) for h in have) for p in add)):
            continue
        try:
            fetch(a)
            done += 1
            time.sleep(0.5)  # be gentle with Apple's API
        except Exception as e:  # noqa: BLE001
            print(f"Song previews for {a['slug']} skipped: {type(e).__name__}")
    return done
