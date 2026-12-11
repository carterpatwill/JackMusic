"""Seed data for the current week's drop.

Ported from the original design mockup. This is the real artist roster;
the weekly stats (followers, popularity, subs) are NOT stored here — those
are fetched live by refresh.py and written to the `snapshots` table.

To publish a new week: set CURRENT_WEEK (the drop's Tuesday, e.g.
"2026-12-15"; weeks up to 2026-12-07 are keyed by their Monday and shown as
the Tuesday) / CURRENT_WEEK_LABEL, replace ARTISTS
with the new week's five (new slugs), then run `python -m backend.db --publish`
and click Refresh in the UI. Earlier weeks stay in the database and show up in
the archive (/archive.html). (`--reseed` wipes every week; avoid it once there
is history you want to keep.)
"""

CURRENT_WEEK = "2026-12-07"
CURRENT_WEEK_LABEL = "Week of Dec 8, 2026"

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
        "slug": 'gerald-wicks',
        "name": 'Gerald Wicks',
        "tag": 'Indie R&B',
        "tag_color": "#2F7A1A",
        "tag_bg": "rgba(79,145,48,0.16)",
        "bio": "Based in NYC, Gerald just released his debut project “in progress” an absolute master class. Modern R&B is a difficult space to break into but with a mix of high-quality and unique music and visuals, Gerald is able to build his world",
        "spotify_id": "5DaV77n1eRat9PwktoVnPQ",
        "youtube_url": "https://www.youtube.com/watch?v=oQpRYj7plio",
        "instagram_url": "https://www.instagram.com/gerald_wicks/",
        "card_photo": "54a54174f2ca5ef6ecf27f4060a357af.jpg",
        "title_font": _FONTS["sorean"],
        "profile_href": "/artist-geraldwicks.html",
        "invest_href": "/invest.html?artist=gerald-wicks",
        "is_featured": 1,
        "sort_order": 0,
    },
    {
        "slug": 'icxn',
        "name": 'ICXN',
        "tag": 'Hip-Hop/R&B',
        "tag_color": "#1F4024",
        "tag_bg": "rgba(31,64,36,0.14)",
        "bio": "London based artist ICXN is going to be a global superstar. His most recent album Tenki exploded the title track  The title Track Tenki samples a a traditional Sierra Leonean Krio melody, his mother used to sing. ICXN’s sierra leonean roots have made him a star in the country recently traveling to preform a sold out show there, and adding other sierra leonean british artist and movie star Idris elba",
        "spotify_id": "4sSWCS9Anbnw2MCtWW9LOj",
        "youtube_url": "https://www.youtube.com/watch?v=oNcLj9DoPzQ",
        "instagram_url": "https://www.instagram.com/icxn/",
        "card_photo": "95ea79b9559e24ddc5266f409f1d8895.jpg",
        "title_font": _FONTS["sorean"],
        "profile_href": "/artist-icxn.html",
        "invest_href": "/invest.html?artist=icxn",
        "is_featured": 0,
        "sort_order": 1,
    },
    {
        "slug": 'mynameisntjmack',
        "name": 'Mynameisntjmack',
        "tag": 'Hip Hop/Rap',
        "tag_color": "#5C7A4A",
        "tag_bg": "rgba(140,168,110,0.18)",
        "bio": "Mynameisntjmack is not new to this. He's been releasing great music for the better part of 7 years, and he's got a smooth flow. Now in a new era since cutting his hair to show off his face, he's coming out into who he is as an artist.",
        "spotify_id": "7HY1ISUuRotG01FVu0PKWh",
        "youtube_url": "https://www.youtube.com/channel/UCKtKddK9zy2BiYhcq5Pb0IQ",  # @mynameisntjmack
        "instagram_url": "https://www.instagram.com/mynameisntjmack/",
        "card_photo": "82f817fc4fbcc257635756a97d7b3555.jpg",
        "title_font": _FONTS["sorean"],
        "profile_href": "/artist-mynameisntjmack.html",
        "invest_href": "/invest.html?artist=mynameisntjmack",
        "is_featured": 0,
        "sort_order": 4,
    },
    {
        "slug": 'drizzz',
        "name": 'Drizzz',
        "tag": 'UK Drill',
        "tag_color": "#2F7A1A",
        "tag_bg": "rgba(79,145,48,0.16)",
        "bio": "Drizzz was born in London, spent two years in Nigeria and now lives in Sydney. He first blew up off “Who's Dat,” released at 16 in 2025, and won Unearthed High, the Australian competition for the most talented high school artist. His age really stands out in the quality of his discography and the confidence in his vision. He brings the UK drill sound to a place where nobody's making that on his level.",
        "spotify_id": "1cr4aKJ1SFmSVZBbmukJB0",
        "youtube_url": "https://www.youtube.com/channel/UCl8R1yBAVuQQmNLFjNi7P3Q",  # @drizzzfr (an @handle link never resolved, so no stats)
        "instagram_url": "https://www.instagram.com/drizzzfr/",
        "card_photo": "1bf070a91fb10c348207435b81a8a6ee.jpg",
        "title_font": _FONTS["adventure"],
        "profile_href": "/artist-drizzz.html",
        "invest_href": "/invest.html?artist=drizzz",
        "is_featured": 0,
        "sort_order": 2,
    },
    {
        "slug": 'elm-jack',
        "name": 'Elm Jack',
        "tag": 'Indie',
        "tag_color": "#2F7A1A",
        "tag_bg": "rgba(79,145,48,0.16)",
        "bio": "Elm Jack is an indie group of two sons who had the idea to make music together, with their dads as the face of the operation. It's a super unique mix of R&B and indie, all really high quality and eye-catching, and that's why they're going to blow up.",
        "spotify_id": "6cqD9al5Ez8vsr8eFDor7c",
        "youtube_url": "https://www.youtube.com/channel/UCUuKwUlKZ4kXeiskchEulgQ",
        "instagram_url": "https://www.instagram.com/elmjackelmjack/",
        "card_photo": "458aab6ce26a26d0a1ea69d6d5a5feba.jpg",
        "title_font": _FONTS["vintage2"],
        "profile_href": "/artist-elmjack.html",
        "invest_href": "/invest.html?artist=elm-jack",
        "is_featured": 0,
        "sort_order": 3,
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
    "gerald-wicks": ["DdhHESspMsb", "DgQN_6DPpMh", "DehLGdgN4ZK", "DdtwaJRx33I", "Ddmeu9DOFG1", "DggZwKZxeC1"],
    "icxn": ["DgTO1g7NQKg", "DgRJFMttCjI", "De7S61_Na-w", "DfuAbYctnT-", "DfP44DENEZz"],
    "drizzz": ["DgKGw98RMOW", "Dgar21NxsXr", "DgPTBrRRvcJ", "Dge0KFsxcWF"],
    "elm-jack": ["De-F1S_MHDY", "DgA3-kJMEBz", "Dgfnju2RJd0", "DgiLNaux1pK", "DfvGKcnsNEi"],
    "mynameisntjmack": ["Df-SVeEyrQV", "DfYEHLLBnKj", "Dgf1z83yg9x", "DgE6WUQBWow", "Dfh-Lw0Bpf4"],
}

# A reel to show first in the homepage feed, ahead of the most-viewed order.
# Only reels that play on other sites: check instagram.com/reel/<code>/embed
# first (Lost Coop's 'in the hills' reel, Dde2e1iuqP_, only shows "Watch on
# Instagram", so it's left out).
FIRST_REELS = {"gerald-wicks": "DggZwKZxeC1", "mynameisntjmack": "Df-SVeEyrQV", "elm-jack": "De-F1S_MHDY", "drizzz": "DgKGw98RMOW"}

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
    "gerald-wicks": {"add": ["CHOOSE YOU", "Here we go again", "No Better", "Something2u", "Radio Silence", "Talk Nice", "I get it, i get it"]},
    "icxn": {"add": ["Tenki", "Mummy's Prayer", "Pic more"]},
    "drizzz": {"add": ["SMOKE", "Who's Dat!"]},
    "elm-jack": {"add": ["walk u home", "2010 SOUR DIESEL"]},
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
    "gerald-wicks": ["oQpRYj7plio"],
    "icxn": ["oNcLj9DoPzQ"],
    "drizzz": ["Q3c6uBkuckY"],                       # SMOKE
    "elm-jack": ["drk_GyOBRDo"],                     # walk u home
}

# Each artist's Apple Music artist id (music.apple.com/us/artist/<name>/<id>),
# so the record player gets their full catalog. Checked by matching their Apple
# releases to their Spotify ones (several share a name with other acts). Keep
# earlier weeks' entries; add the new week's artists.
APPLE_MUSIC_IDS = {
    "kid-apollo": 1296091045, "lost-coop": 1483788180, "kadockartel": 1709670203,
    "scotty-apex": 1094752333, "heartbleeder": 1862162501, "arze": 1811294417,
    "doov": 1356315240, "ian-bolen": 1502953579, "themba": 1645549963, "tomb": 1508561866,
    "gerald-wicks": 1238738941, "icxn": 1773203676, "elm-jack": 1790049425, "drizzz": 1809611049,
}

# Q Dollars market tickers (the short symbol on the market board and in
# portfolios). Keep earlier weeks' entries; an artist missing here gets the
# first letters of their name.
# Hand-checked merch / ticket links, from each artist's own link page. Add or
# update after checking (every artist, any week). Missing = "Coming soon".
# Last checked 2026-12-09: only these three had anything real.
LINKS = {
    "icxn": {"tickets_url": "https://dice.fm/event/8v3ddw-icxn-16th-feb-colours-hoxton-london-tickets"},  # Colours Hoxton, London, 2027-02-16
    "elm-jack": {"merch_url": "https://www.elmjackelmjack.com/shop"},
    "mynameisntjmack": {"merch_url": "https://www.urbanoutfitters.com/shop/hybrid/mynameisntjmack-mynameisnt-limited-lp?color=050"},
}

TICKERS = {
    "kid-apollo": "APLO", "lost-coop": "COOP", "kadockartel": "KADO",
    "scotty-apex": "APEX", "heartbleeder": "HBLD", "arze": "ARZE",
    "doov": "DOOV", "ian-bolen": "BOLN", "themba": "THMB", "tomb": "TOMB",
    "gerald-wicks": "GRLD", "icxn": "ICXN", "elm-jack": "ELMJ", "drizzz": "DRZZ",
}
