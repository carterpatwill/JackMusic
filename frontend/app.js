// Quigley Discovery front-end: fetches artists + real stats from the API
// and renders the featured pick and the grid. No framework, no build step.

// "Week of December 8th": the drop's Tuesday. Weeks up to 2026-12-07 are
// stored under their Monday, so this shows the Tuesday on or after the key
// (same as db.drop_date).
function weekLabel(weekOf) {
  const [y, m, day] = String(weekOf).split("-").map(Number);
  if (!y || !m || !day) return "";
  const t = new Date(Date.UTC(y, m - 1, day));
  t.setUTCDate(t.getUTCDate() + ((9 - t.getUTCDay()) % 7));
  const d = t.getUTCDate();
  const month = t.toLocaleString("en-US", { month: "long", timeZone: "UTC" });
  const th = d % 100 >= 11 && d % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[d % 10] || "th");
  return `Week of ${month} ${d}${th}`;
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

// Headline trend = week-over-week YouTube view growth (the liveliest signal
// for emerging artists). Spotify's API no longer shares stats on this tier.
function trendBadge(stats) {
  if (!stats.has_youtube_data) return "";  // e.g. Tomb (no YouTube)
  const pct = stats.views_trend_pct;
  // No badge until there's a snapshot ~a week older than the latest one,
  // so the number shown is always a real week-over-week change.
  if (pct === null || pct === undefined) return "";
  const dir = pct > 0 ? "up" : pct < 0 ? "down" : "flat";
  const arrow = `<svg class="${dir}" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="19" x2="12" y2="5"></line><polyline points="5 12 12 5 19 12"></polyline></svg>`;
  const sign = pct > 0 ? "+" : "";
  return `<span class="trend ${dir}" title="Week-over-week YouTube view change">${arrow}${sign}${pct}% views this week</span>`;
}

function fmt(n) {
  if (n === null || n === undefined) return "—";
  const v = Number(n);
  if (v >= 1_000_000) return (v / 1_000_000).toFixed(1).replace(/\.0$/, "") + "M";
  if (v >= 1_000) return (v / 1_000).toFixed(1).replace(/\.0$/, "") + "K";
  return v.toLocaleString();
}

function secondaryStats(stats) {
  const bits = [];
  if (stats.youtube_views != null) bits.push(`${fmt(stats.youtube_views)} YouTube views`);
  if (stats.youtube_subs != null && stats.youtube_subs > 0) bits.push(`${fmt(stats.youtube_subs)} subscribers`);
  if (!bits.length) return "";
  return `<div class="secondary-stats">${bits.map((b) => `<span>${esc(b)}</span>`).join("")}</div>`;
}

function socials(a) {
  const disco = a.spotify_url
    ? `<a href="#" class="disco" data-slug="${esc(a.slug)}" data-name="${esc(a.name)}">Discography →</a>`
    : "";
  const yt = a.has_youtube
    ? `<a href="${esc(a.youtube_url)}" target="_blank" rel="noopener">YouTube →</a>`
    : "";
  const ig = a.instagram_url
    ? `<a href="${esc(a.instagram_url)}" target="_blank" rel="noopener">Instagram →</a>`
    : "";
  return `<div class="socials">${disco}${yt}${ig}</div>`;
}

function actions(a) {
  const spotify = a.spotify_url
    ? `<a class="listen" href="${esc(a.spotify_url)}" target="_blank" rel="noopener"><svg width="10" height="10" viewBox="0 0 24 24" fill="#FFFFFF"><path d="M8 5v14l11-7z"></path></svg>Listen Now</a>`
    : "";
  const invest = a.invest_href
    ? `<a class="invest" href="${esc(a.invest_href)}">Invest →</a>`
    : "";
  return `<div class="actions">${trendBadge(a.stats)}${spotify}${invest}</div>`;
}

// ---- Reel-first cards (experiment) ----------------------------------------
// Each card leads with the artist's short-form video, the same Instagram
// reels/posts used on the full profiles. Artists without one get a Spotify
// player instead, so every card has something to press play on.
// TODO if this design sticks: move these into seed.py (a reel_url per artist).
const REELS = {
  arze: "https://www.instagram.com/reel/DdkZcuIPJ9C/embed",
  doov: "https://www.instagram.com/reel/DZvQyjfJ3kz/embed",
  themba: "https://www.instagram.com/p/DaTKS-GJCSZ/embed",
  tomb: "https://www.instagram.com/p/DeuiFUdOnul/embed",
  kadockartel: "https://www.instagram.com/reel/DYpubw5AWF8/embed",
  "lost-coop": "https://www.instagram.com/p/DdaQPxsRY90/embed",
  "kid-apollo": "https://www.instagram.com/p/DeZracvotyx/embed",
  heartbleeder: "https://www.instagram.com/reel/DerNrWiiqFO/embed",
  "scotty-apex": "https://www.instagram.com/reel/DfKp7pyh2oa/embed",
  "gerald-wicks": "https://www.instagram.com/reel/DggZwKZxeC1/embed",
  icxn: "https://www.instagram.com/reel/DgTO1g7NQKg/embed",
  mynameisntjmack: "https://www.instagram.com/reel/Df-SVeEyrQV/embed",
  "elm-jack": "https://www.instagram.com/reel/De-F1S_MHDY/embed",
  drizzz: "https://www.instagram.com/reel/DgKGw98RMOW/embed",
};

// Not usable here: Instagram blocks these from playing on other sites (it
// shows only a "Watch on Instagram" button): scotty-apex reel/DAbkYRcSH3Y and
// reel/Df74ZsevAfV; heartbleeder reel/Der16ZPiXvN and reel/DdvvFWTKKF_.
// Test a new link's /embed/ page before using it.

// Some reels render taller inside Instagram's player; give them their full
// height so Instagram's own sound on/off button isn't cropped off.
const REEL_HEIGHTS = { doov: 640 };

function reel(a) {
  const ig = REELS[a.slug];
  if (ig) {
    const h = REEL_HEIGHTS[a.slug];
    return `<div class="reel-window"${h ? ` style="height:${h}px;"` : ""}><iframe src="${esc(ig)}" title="${esc(a.name)} on Instagram" loading="lazy" scrolling="no" allowtransparency="true" allow="autoplay; encrypted-media; picture-in-picture; web-share"></iframe></div>`;
  }
  if (a.spotify_url) {
    const src = a.spotify_url.replace("open.spotify.com/artist/", "open.spotify.com/embed/artist/") + "?theme=0";
    return `<div class="reel-window spotify"><iframe src="${esc(src)}" title="${esc(a.name)} on Spotify" loading="lazy" allow="autoplay; clipboard-write; encrypted-media; fullscreen; picture-in-picture"></iframe></div>`;
  }
  return "";
}

// Plain-text labels (not pills) so they don't read as buttons.
function genreLabel(a) {
  return `<span class="genre-label"><i style="background:${esc(a.tag_color)};"></i>${esc(a.tag)}</span>`;
}

function trendText(stats) {
  const pct = stats && stats.views_trend_pct;
  if (!stats || !stats.has_youtube_data || pct === null || pct === undefined) return "";
  const dir = pct > 0 ? "up" : pct < 0 ? "down" : "flat";
  const arrow = pct > 0 ? "↑" : pct < 0 ? "↓" : "→";
  return `<span class="trend-text ${dir}" title="Week-over-week YouTube view change">${arrow} ${pct > 0 ? "+" : ""}${pct}% views this week</span>`;
}

// The artist's name is itself a link to their full profile (so is the
// big "Full profile" button next to it).
function nameLink(a) {
  return a.profile_href
    ? `<a class="name-link" href="${esc(a.profile_href)}" title="${esc(a.name)}'s full profile">${esc(a.name)}</a>`
    : esc(a.name);
}

// The big "Full profile" button next to each name: getting people to the
// full profiles is the main goal of the homepage cards.
function profileButton(a) {
  return a.profile_href
    ? `<a class="profile-btn" href="${esc(a.profile_href)}">Full profile <span aria-hidden="true">→</span></a>`
    : "";
}

// A few real numbers on each card, linking to the profile's charts.
// Plain type, no pills: big number, small label. Nothing shows until the
// artist has a saved snapshot.
function statsRow(a) {
  const s = a.stats || {};
  const items = [];
  if (s.youtube_views != null) items.push([fmt(s.youtube_views), "YouTube views"]);
  if (s.instagram_followers != null) items.push([fmt(s.instagram_followers), "IG followers"]);
  const pct = s.views_trend_pct;
  if (s.has_youtube_data && pct != null) {
    items.push([`${pct > 0 ? "↑ +" : pct < 0 ? "↓ " : ""}${pct}%`, "this week", pct > 0 ? "up" : ""]);
  } else if (s.ig_followers_trend_pct != null) {
    const p = s.ig_followers_trend_pct;
    items.push([`${p > 0 ? "↑ +" : p < 0 ? "↓ " : ""}${p}%`, "followers this week", p > 0 ? "up" : ""]);
  }
  if (!items.length) return "";
  const cells = items.map(([v, k, cls]) => `<span class="card-stat${cls ? " " + cls : ""}"><b>${esc(v)}</b><small>${esc(k)}</small></span>`).join("");
  const href = a.profile_href ? `${a.profile_href}#explore-data` : "";
  return href
    ? `<a class="card-stats" href="${esc(href)}">${cells}<span class="see-data">See the data →</span></a>`
    : `<div class="card-stats">${cells}</div>`;
}

// A little fanned stack of the artist's 3 profile photos next to their name.
// Every few seconds the top photo slides to the back (shufflePhotoStacks).
function photoStack(a) {
  const imgs = [1, 2, 3].map((n, i) =>
    `<img src="/assets/profile-photos/${esc(a.slug)}-${n}.jpg" alt="" loading="lazy" data-pos="${i}" onerror="this.remove()">`).join("");
  const href = a.profile_href || "#";
  return `<a class="photo-stack" href="${esc(href)}" aria-label="${esc(a.name)} photos, full profile">${imgs}</a>`;
}

function shufflePhotoStacks() {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  setInterval(() => {
    document.querySelectorAll(".photo-stack:not(:hover)").forEach((st) => {
      const imgs = [...st.querySelectorAll("img")];
      if (imgs.length < 2) return;
      imgs.forEach((img) => { img.dataset.pos = String((Number(img.dataset.pos) + imgs.length - 1) % imgs.length); });
    });
  }, 2600);
}

// The first screen inside each artist's phone: who they are (featured tag or
// genre, name, two photos), their numbers with "See the data", and the full
// profile link. Scrolling down from it goes into their reels.
function phoneIntro(a, featured) {
  const photos = [1, 2].map((n) =>
    `<img src="/assets/profile-photos/${esc(a.slug)}-${n}.jpg" alt="" loading="lazy" onerror="this.remove()">`).join("");
  return `
    ${featured ? `<span class="qi-eyebrow">★ Featured Pick</span>` : genreLabel(a)}
    <h3 class="qi-name" style="font-family:'Vintage2', 'Archivo Black', sans-serif; font-size:${nameSize(a.name)}px;">${nameLink(a)}</h3>
    <a class="qi-photos" href="${esc(a.profile_href || "#")}" aria-label="${esc(a.name)}'s full profile">${photos}</a>
    ${featured ? genreLabel(a) : ""}
    ${statsRow(a)}
    ${profileButton(a)}`;
}

// Phones: the first screen of each artist in the full-screen feed (feed.js):
// their photo edge to edge, then featured tag or genre, name, numbers, Full
// profile, and a button into their reels.
// The scout summary (GET /api/scout, backend/scout.py): the numbers a label
// or A&R person checks first. Growth (Instagram followers, YouTube views)
// over the last 30 days (7, or fewer, while history builds up; the label
// says how many), engagement rate, releases in the last 90 days, a breakout
// flag (a Reel far above their usual views and their follower count), and
// their best Reel. Saved data only.
const pctText = (p) => `${p > 0 ? "+" : p < 0 ? "\u2212" : ""}${Math.abs(p)}%`;
const dayText = (iso) => new Date(iso + "T12:00:00Z").toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
function scoutBlock(sc) {
  if (!sc) return "";
  const cells = [];
  const growth = (g, what) => {
    if (!g) return;
    cells.push([pctText(g.pct), `${what} · ${g.days} day${g.days === 1 ? "" : "s"}`, g.pct > 0 ? "up" : g.pct < 0 ? "down" : ""]);
  };
  growth(sc.ig_growth, "IG followers");
  growth(sc.yt_growth, "YouTube views");
  if (sc.engagement != null) cells.push([`${sc.engagement}%`, "engagement"]);
  if (sc.releases_90d) cells.push([String(sc.releases_90d), `release${sc.releases_90d === 1 ? "" : "s"} · 90 days`]);
  else if (sc.latest_release) cells.push([dayText(sc.latest_release), "latest release"]);
  const b = sc.best_reel;
  return `
      ${cells.length ? `<div class="fd-scout">${cells.map(([v, k, cls]) =>
        `<span class="fd-stat${cls ? " " + cls : ""}"><b>${esc(v)}</b><small>${esc(k)}</small></span>`).join("")}</div>` : ""}
      ${b && b.url ? `<a class="fd-best" href="${esc(b.url)}" target="_blank" rel="noopener">Best reel: ${esc(fmt(b.views))} views · ${esc(dayText(b.date))} <span aria-hidden="true">\u2197</span></a>` : ""}`;
}
function breakoutPill(sc) {
  const b = sc && sc.breakout;
  return b && b.url
    ? `<a class="fd-break" href="${esc(b.url)}" target="_blank" rel="noopener">\u26a1 Breakout · a Reel hit ${esc(b.x)}x their usual views</a>`
    : "";
}

function feedIntro(a, featured, i, n, hot, sc) {
  // (The name is pinned at the top of the screen by feed.js.)
  const wide = window.innerWidth >= 700;
  const hint = wide
    ? "Scroll sideways for their reels"
    : `Swipe left for reels${i + 1 < n ? " · swipe up for the next artist" : ""}`;
  return `
    <img class="fd-bg" src="/assets/profile-photos/${esc(a.slug)}-1.jpg" alt="" loading="${i ? "lazy" : "eager"}" onerror="this.remove()">
    <div class="fd-shade"></div>
    <div class="fd-info">
      ${featured ? `<span class="fd-eyebrow">★ Featured Pick</span>` : ""}
      ${hot ? `<span class="fd-hot">🔥 Hot pick · up ${esc(hot)}% this week</span>` : ""}
      ${breakoutPill(sc)}
      ${genreLabel(a)}
      ${scoutBlock(sc)}
      <div class="fd-actions">${profileButton(a)}</div>
      <p class="fd-hint">${hint}</p>
    </div>`;
}

// Names fill the phone's width without breaking a word: long one-word
// names ("KadoCKartel", "heartbleeder") get a smaller size.
// Longer names (11+ letters, like "Scotty Apex") go on one line.
function nameSize(name) {
  const n = String(name);
  const fit = (len) => Math.floor(214 / (len * 0.92));
  if (n.length >= 11) return Math.max(18, Math.min(34, fit(n.length)));
  const longest = Math.max(...n.split(/\s+/).map((w) => w.length), 1);
  return Math.max(18, Math.min(34, fit(longest)));
}

function featuredCard(a) {
  return `<div class="phone-card phone-feat"><div class="phone-mount" data-slug="${esc(a.slug)}" data-featured="1"></div></div>`;
}

function gridCard(a) {
  return `<div class="phone-card"><div class="phone-mount" data-slug="${esc(a.slug)}"></div></div>`;
}

async function loadArtists() {
  const featuredEl = document.getElementById("featured");
  const gridEl = document.getElementById("artist-grid");
  featuredEl.innerHTML = `<p class="loading">Loading artists…</p>`;
  try {
    const res = await fetch("/api/artists");
    const data = await res.json();
    document.getElementById("week-date").textContent =
      weekLabel(data.week_of);

    const artists = data.artists || [];
    const featured = artists.find((a) => a.is_featured) || artists[0];
    const others = artists.filter((a) => a !== featured);

    // The full-screen artist feed (feed.js), on phones and computers. The
    // week's biggest gainer on the Q Dollars market gets a "hot pick" badge.
    const feedEl = document.getElementById("feed");
    if (feedEl && window.QDFeed) {
      document.body.classList.add("feed-on");
      const order = featured ? [featured, ...others] : others;
      let hot = {}, scout = {};
      const [m, sc] = await Promise.all([
        fetch("/api/market").then((r) => (r.ok ? r.json() : {})).catch(() => ({})),
        fetch("/api/scout").then((r) => (r.ok ? r.json() : {})).catch(() => ({})),
      ]);
      (m.artists || []).forEach((x) => { if (x.hot) hot[x.slug] = (Math.round(x.week_pct * 10) / 10).toString(); });
      scout = sc.artists || {};
      QDFeed.mount(feedEl, order, { intro: (a, i, n) => feedIntro(a, a === featured, i, n, hot[a.slug], scout[a.slug]) });
      featuredEl.innerHTML = "";
      return;
    }

    featuredEl.innerHTML = featured ? featuredCard(featured) : "";
    gridEl.innerHTML = others.map(gridCard).join("");
    // Each card's phone: the artist's top 5 reels (reels-phone.js). An artist
    // with no saved reels keeps the single reel / Spotify player instead.
    const bySlug = Object.fromEntries(artists.map((a) => [a.slug, a]));
    document.querySelectorAll(".phone-mount").forEach((el) => {
      const a = bySlug[el.dataset.slug];
      if (!a) return;
      if (window.QDPhone) QDPhone.mount(el, a.slug, { intro: phoneIntro(a, el.dataset.featured === "1"), fallback: reel(a) });
      else el.innerHTML = reel(a);
    });
  } catch (e) {
    featuredEl.innerHTML = `<p class="loading">Couldn't load artists. Is the server running?</p>`;
  }
}

async function subscribe() {
  const input = document.getElementById("signup-email");
  const msg = document.getElementById("signup-msg");
  const email = (input.value || "").trim();
  if (!email) { msg.textContent = "Enter an email first."; return; }
  msg.textContent = "Signing up…";
  try {
    const res = await fetch("/api/subscribe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Signup failed");
    msg.textContent = "You're on the list! Watch your inbox for the next drop.";
    input.value = "";
  } catch (e) {
    msg.textContent = String(e.message || e);
  }
}

// ---- Discography modal (Spotify artist image + album list) ----------------
function ensureModal() {
  let root = document.getElementById("disco-modal");
  if (root) return root;
  root = document.createElement("div");
  root.id = "disco-modal";
  root.className = "modal-backdrop hidden";
  root.innerHTML = `
    <div class="modal" role="dialog" aria-modal="true">
      <button class="modal-close" aria-label="Close">×</button>
      <div class="modal-head"></div>
      <div class="modal-body"></div>
    </div>`;
  document.body.appendChild(root);
  root.addEventListener("click", (e) => {
    if (e.target === root || e.target.classList.contains("modal-close")) closeModal();
  });
  return root;
}

function closeModal() {
  const root = document.getElementById("disco-modal");
  if (root) root.classList.add("hidden");
}

function albumCard(al) {
  const art = al.image
    ? `<img src="${esc(al.image)}" alt="" loading="lazy">`
    : `<div class="album-art-fallback">♪</div>`;
  const year = (al.release_date || "").slice(0, 10);
  const type = al.type ? al.type[0].toUpperCase() + al.type.slice(1) : "";
  const tracks = al.total_tracks ? ` · ${al.total_tracks} track${al.total_tracks > 1 ? "s" : ""}` : "";
  const inner = `
    <div class="album-art">${art}</div>
    <div class="album-name">${esc(al.name)}</div>
    <div class="album-meta">${esc(year)}${type ? " · " + esc(type) : ""}${tracks}</div>`;
  return al.url
    ? `<a class="album-card" href="${esc(al.url)}" target="_blank" rel="noopener">${inner}</a>`
    : `<div class="album-card">${inner}</div>`;
}

async function openDiscography(slug, name) {
  const root = ensureModal();
  const head = root.querySelector(".modal-head");
  const body = root.querySelector(".modal-body");
  head.innerHTML = `<h3>${esc(name)}</h3>`;
  body.innerHTML = `<p class="loading">Loading discography from Spotify…</p>`;
  root.classList.remove("hidden");

  try {
    const res = await fetch(`/api/artist/${encodeURIComponent(slug)}/spotify`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Couldn't load discography");

    const img = data.image
      ? `<img class="modal-artist-img" src="${esc(data.image)}" alt="">`
      : "";
    const link = data.url
      ? `<a class="modal-open-spotify" href="${esc(data.url)}" target="_blank" rel="noopener">Open on Spotify →</a>`
      : "";
    head.innerHTML = `
      ${img}
      <div>
        <h3>${esc(data.name || name)}</h3>
        <p class="modal-sub">${data.albums.length} release${data.albums.length === 1 ? "" : "s"} on Spotify</p>
        ${link}
      </div>`;

    body.innerHTML = data.albums.length
      ? `<div class="album-grid">${data.albums.map(albumCard).join("")}</div>`
      : `<p class="loading">No releases found on Spotify.</p>`;
  } catch (e) {
    body.innerHTML = `<p class="loading">${esc(String(e.message || e))}</p>`;
  }
}

// ---- One player at a time ---------------------------------------------------
// The reels and Spotify players are third-party iframes, so the page can't
// tell them to pause. What it can see is which iframe has focus: clicking
// inside a player gives that iframe focus (document.activeElement). When a
// different player gets focus, the one used before is reset by reloading it,
// which stops its sound, so two songs never play over each other.
// Focus moving straight from one iframe to another fires no event on this
// page, so we also check activeElement a few times a second.
let activePlayer = null;

function stopPlayer(frame) {
  if (!frame || !frame.isConnected) return;
  // Swap in a brand-new copy of the player. Re-pointing the old iframe's src
  // sometimes left it blank in Chrome; a fresh element always loads cleanly.
  const fresh = frame.cloneNode(false);
  fresh.removeAttribute("loading");
  frame.replaceWith(fresh);
}

function checkActivePlayer() {
  const el = document.activeElement;
  if (!el || el.tagName !== "IFRAME" || !el.closest(".reel-window")) return;
  if (el === activePlayer) return;
  if (activePlayer) stopPlayer(activePlayer);
  activePlayer = el;
}

window.addEventListener("blur", () => setTimeout(checkActivePlayer, 0));
setInterval(checkActivePlayer, 250);

document.addEventListener("DOMContentLoaded", () => {
  loadArtists();
  // Reel rail arrows: scroll by roughly one card.
  document.querySelectorAll(".rail-btn").forEach((b) => b.addEventListener("click", () => {
    const rail = document.getElementById("artist-grid");
    const card = rail.querySelector(".reel-card");
    const stepPx = card ? card.getBoundingClientRect().width + 20 : 360;
    rail.scrollBy({ left: Number(b.dataset.dir) * stepPx, behavior: "smooth" });
  }));
  document.getElementById("signup-btn").addEventListener("click", subscribe);
  document.getElementById("signup-email").addEventListener("keydown", (e) => {
    if (e.key === "Enter") subscribe();
  });

  // Delegated: any "Discography →" link opens the modal.
  document.addEventListener("click", (e) => {
    const link = e.target.closest(".disco");
    if (link) {
      e.preventDefault();
      openDiscography(link.dataset.slug, link.dataset.name);
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeModal();
  });
});
