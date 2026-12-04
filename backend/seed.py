"""Seed data for the current week's drop.

Ported from the original design mockup. This is the real artist roster;
the weekly stats (followers, popularity, subs) are NOT stored here — those
are fetched live by refresh.py and written to the `snapshots` table.

To publish a new week: set CURRENT_WEEK / CURRENT_WEEK_LABEL, replace ARTISTS
with the new week's five (new slugs), then run `python -m backend.db --publish`
and click Refresh in the UI. Earlier weeks stay in the database and show up in
the archive (/archive.html). (`--reseed` wipes every week; avoid it once there
is history you want to keep.)
"""

CURRENT_WEEK = "2026-11-30"
CURRENT_WEEK_LABEL = "Week of Nov 30, 2026"

# Site-level brand images (not tied to one artist)
HERO_IMAGE = "4f12d7bf223e102db5eb1f722bebd02e.jpg"
BRAND_PHOTO = "d4e881bc38b26d497b3aafd9849b9d15.jpg"

# Font stacks used for each artist's name (fonts live in /assets)
_FONTS = {
    "armyrust": "'ArmyRust', 'Archivo Black', sans-serif",
    "papernotes": "'Papernotes', 'Archivo Black', sans-serif",
    "adventure": "'Adventure', 'Archivo Black', sans-serif",
    "vintage2": "'Vintage2', 'Archivo Black', sans-serif",
    "sorean": "'Sorean', 'Archivo Black', sans-serif",
}

ARTISTS = [
    {
        "slug": 'kid-apollo',
        "name": 'Kid Apollo',
        "tag": 'Experimental R&B',
        "tag_color": "#2F7A1A",
        "tag_bg": "rgba(79,145,48,0.16)",
        "bio": "Experimental R&B with really unique songwriting. Kid Apollo's album rollout for “I Let the Sun Back In” has been incredible, and the visuals are the standout. He's this week's featured pick, and worth your investment!",
        "spotify_id": "13aNIXsYtPJ8kUmv9VgU7u",
        "youtube_url": "https://www.youtube.com/channel/UCF1pT37_mDwA7d76KKyY3sg",
        "instagram_url": "https://www.instagram.com/kidapollo/",
        "card_photo": "c089a0c683ab9245d0d1bd0abfae77b0.jpg",
        "title_font": _FONTS["vintage2"],
        "profile_href": "/artist-kidapollo.html",
        "invest_href": "/invest.html?artist=kid-apollo",
        "is_featured": 1,
        "sort_order": 0,
    },
    {
        "slug": 'lost-coop',
        "name": 'Lost Coop',
        "tag": 'Indie',
        "tag_color": "#1F4024",
        "tag_bg": "rgba(31,64,36,0.14)",
        "bio": "Lost Coop is an indie artist and producer. His music speaks for itself and is the standout. His DIY content meshes really well with his alternative sound. His unique sound caught my attention, and I'm fully invested in Lost Coop.",
        "spotify_id": "1nOfF92GHnAwizqtGPO7pl",
        "youtube_url": "https://www.youtube.com/channel/UCXmQSo_dPl1sPPycoDrWzJw",
        "instagram_url": "https://www.instagram.com/lostcoop/",
        "card_photo": "9bbdc404bc94ff3d3a5c4a4c5d1b4fdf.jpg",
        "title_font": _FONTS["armyrust"],
        "profile_href": "/artist-lostcoop.html",
        "invest_href": "/invest.html?artist=lost-coop",
        "is_featured": 0,
        "sort_order": 1,
    },
    {
        "slug": 'kadockartel',
        "name": 'KadoCKartel',
        "tag": 'Hyper Pop',
        "tag_color": "#5C7A4A",
        "tag_bg": "rgba(140,168,110,0.18)",
        "bio": 'Toronto underground scene, very much inspired by the 2hollis hyperpop internet wave and doing it well. Great visuals and increasingly good quality. I’m invested all the way up to step three with KadoCKartel.',
        "spotify_id": "5gLrfTLOBDwaGWwkfG9JOv",
        "youtube_url": "https://youtu.be/VQWRP6Prse0",
        "instagram_url": "https://www.instagram.com/kadockartel/",
        "tiktok_url": "https://www.tiktok.com/@thankgodigotswag",
        "card_photo": "f849f205c87674af6af3254e8af34b25.jpg",
        "title_font": _FONTS["papernotes"],
        "profile_href": "/artist-kadockartel.html",
        "invest_href": "/invest.html?artist=kadockartel",
        "is_featured": 0,
        "sort_order": 2,
    },
    {
        "slug": 'scotty-apex',
        "name": 'Scotty Apex',
        "tag": 'Alternative Rap',
        "tag_color": "#2F7A1A",
        "tag_bg": "rgba(79,145,48,0.16)",
        "bio": 'Scotty hails from the Midwest and is the second Indiana-based artist I’ve covered. Something’s in the air. Scotty’s got catchy melodies, great hooks and a well put together visual identity. Scotty looks clean, polished and label backed as an independent artist. That’s why I am investing in him.',
        "spotify_id": "55etRB3o03gVbdxxfWMsLs",
        "youtube_url": "https://youtu.be/f-XYpu7gYuw",
        "instagram_url": "https://www.instagram.com/scotty.apex/",
        "card_photo": "8220d286c5af0b0eb942320ae2f26f1b.jpg",
        "title_font": _FONTS["sorean"],
        "profile_href": "/artist-scottyapex.html",
        "invest_href": "/invest.html?artist=scotty-apex",
        "is_featured": 0,
        "sort_order": 3,
    },
    {
        "slug": 'heartbleeder',
        "name": 'heartbleeder',
        "tag": 'Alternative UK Rap',
        "tag_color": "#1F4024",
        "tag_bg": "rgba(31,64,36,0.14)",
        "bio": 'British alternative rap/pop duo with a fun UK sound that’s trendy right now. Her high melodies and chorus vocals mesh well with his rap flows. Unique creative direction and an overall really fun vibe.',
        "spotify_id": "50ILRM1ASU9bh0NxSCiLih",
        "youtube_url": "https://youtu.be/syJbCNgYo_E",
        "instagram_url": "https://www.instagram.com/heartbleeder/",
        "card_photo": "cad02cf3ba98530b593c687123a0b0fe.jpg",
        "title_font": _FONTS["adventure"],
        "profile_href": "/artist-heartbleeder.html",
        "invest_href": "/invest.html?artist=heartbleeder",
        "is_featured": 0,
        "sort_order": 4,
    },
]

# The 5 Instagram reels in each artist's phone on the homepage (post codes,
# from instagram.com/reel/<code>/). Hand-picked: about the music (releases,
# music videos, live), different songs where possible, and checked to play on
# other sites (Instagram blocks embedding reels that use licensed music; those
# show only "Watch on Instagram"; and some wide videos get Instagram's "View
# more on Instagram" band drawn across the video, so look at each one at
# instagram.com/reel/<code>/embed in a ~326px-wide frame). Keep earlier weeks' entries; add the new
# week's artists. An artist missing here gets their top 5 reels by views.
MUSIC_REELS = {
    "kid-apollo": ["DDHzM2QM1-a", "DYzvB2nI3ZX", "DGyUWg3sSdp", "DWPCZ97CP5P", "DeZracvotyx"],
    "lost-coop": ["DXkUEfXESco", "DXrM1dyEShK", "DVqtdlPke4h", "DaLwscGOpis", "DWOjl1fRiAA"],
    "kadockartel": ["DfjJZ6EA_7L", "DgVsK52A_OP", "DeNEJFHA6Fa", "DdUbb7-gchX", "DdmcUSHAbo9"],
    "scotty-apex": ["DaViB-bB9e4", "DYoHH_rMkHy", "DSsIUu3kZF1", "DfKp7pyh2oa", "DW4IEEMGBGq"],
    "heartbleeder": ["DerNrWiiqFO", "DeZ3073iE9X", "Dc6pUxcCVTC", "DdhRiX6KPEN", "DdI9UiviPe4"],
}

# A reel to show first in the homepage feed, ahead of the most-viewed order.
# Only reels that play on other sites: check instagram.com/reel/<code>/embed
# first (Lost Coop's 'in the hills' reel, Dde2e1iuqP_, only shows "Watch on
# Instagram", so it's left out).
FIRST_REELS = {}

# Songs on each artist's record player (profile pages), on top of what the site
# picks on its own (their most-viewed songs on YouTube, then newest): "add"
# titles go first, "drop" titles come off. Titles as Apple spells them; case,
# punctuation and "(feat. ...)" ignored. Takes effect at the next scheduled
# refresh (drops at once).
SONG_PICKS = {
    "kid-apollo": {"add": ["river", "i let the sun back in"]},
    "lost-coop": {"add": ["in the hills"], "drop": ["save me"]},
    "kadockartel": {"add": ["Kiss N Tell"]},
    "scotty-apex": {"add": ["ESCAPE THE FATE Pt. 2"]},
    "heartbleeder": {"add": ["piss off"]},
}

# YouTube music videos behind the profile top and other pages' sections
# (bg-video.js), by video id (youtube.com/watch?v=<id>). The first plays on
# the artist's profile; other pages pick from all of them. An artist missing
# here gets their most-viewed uploads titled as a music video from the last
# 18 months (older ones are left out). Keep earlier weeks' entries.
BG_VIDEOS = {
    "kid-apollo": ["mJQ9tx_WJA4", "P09joY1-Zb8"],   # i let the sun back in, river
    "heartbleeder": ["syJbCNgYo_E"],                 # piss off (feat. N4T)
    "kadockartel": ["VQWRP6Prse0"],                  # Kiss N Tell
    "scotty-apex": ["kKzkEpIrgyA"],                  # ESCAPE THE FATE PT. 2
}

# Each artist's Apple Music artist id (music.apple.com/us/artist/<name>/<id>),
# so the record player gets their full catalog. Checked by matching their Apple
# releases to their Spotify ones (several share a name with other acts). Keep
# earlier weeks' entries; add the new week's artists.
APPLE_MUSIC_IDS = {
    "kid-apollo": 1296091045, "lost-coop": 1483788180, "kadockartel": 1709670203,
    "scotty-apex": 1094752333, "heartbleeder": 1862162501, "arze": 1811294417,
    "doov": 1356315240, "ian-bolen": 1502953579, "themba": 1645549963, "tomb": 1508561866,
}

# Q Dollars market tickers (the short symbol on the market board and in
# portfolios). Keep earlier weeks' entries; an artist missing here gets the
# first letters of their name.
TICKERS = {
    "kid-apollo": "APLO", "lost-coop": "COOP", "kadockartel": "KADO",
    "scotty-apex": "APEX", "heartbleeder": "HBLD", "arze": "ARZE",
    "doov": "DOOV", "ian-bolen": "BOLN", "themba": "THMB", "tomb": "TOMB",
}
