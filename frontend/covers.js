// Moving album / single covers. Covers drift slowly (rows go in opposite
// directions); hover pauses the row and lifts the cover with its title;
// click opens it on Spotify (on the homepage wall: the artist's profile). Data is the Spotify info the server already
// saved (/api/covers), so this never calls Spotify.
//
// Homepage:  <div id="covers"></div>  -> two rows, covers from all our artists
// Profile:   <div data-covers data-artist="kid-apollo" data-title="Discography"></div>
//            -> that artist's releases, with a heading
// The styles live here (injected once) so profile pages, which don't load
// styles.css, get them too.
(function () {
  const CSS = `
.covers { display: flex; flex-direction: column; gap: 14px; padding: 8px 0 40px 0; overflow: hidden;
  -webkit-mask-image: linear-gradient(90deg, transparent, #000 6%, #000 94%, transparent);
          mask-image: linear-gradient(90deg, transparent, #000 6%, #000 94%, transparent); }
.covers-track { display: flex; gap: 14px; width: max-content; animation: covers-slide linear infinite; }
.covers-row.reverse .covers-track { animation-direction: reverse; }
.covers-row:hover .covers-track { animation-play-state: paused; }
@keyframes covers-slide { from { transform: translateX(0); } to { transform: translateX(-50%); } }
.cover { position: relative; flex: 0 0 auto; width: clamp(110px, 12vw, 168px); aspect-ratio: 1; border-radius: 12px; overflow: hidden; background: #2B2B2B; transition: transform 0.35s ease, box-shadow 0.35s ease; }
.cover img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.6s ease; }
.cover:hover { transform: translateY(-6px) scale(1.04); box-shadow: 0 14px 30px rgba(20,20,20,0.22); z-index: 1; }
.cover:hover img { transform: scale(1.06); }
.cover-cap { position: absolute; left: 0; right: 0; bottom: 0; padding: 26px 10px 9px; font-size: 12px; line-height: 1.3; color: #FFFFFF; background: linear-gradient(transparent, rgba(0,0,0,0.75)); opacity: 0; transform: translateY(6px); transition: opacity 0.3s ease, transform 0.3s ease; }
.cover-cap b { display: block; font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cover:hover .cover-cap, .cover:focus-visible .cover-cap { opacity: 1; transform: none; }
.covers.small { gap: 8px; padding: 6px 0; }
.covers.small .covers-track { gap: 8px; }
.covers.small .cover { width: 56px; border-radius: 8px; }
.covers.small .cover:hover { transform: translateY(-3px) scale(1.18); box-shadow: 0 8px 18px rgba(20,20,20,0.25); }
.covers.small .cover-cap { display: none; }
.hero-wall { position: absolute; inset: -30px 0; display: flex; flex-direction: column; justify-content: center; gap: 12px; overflow: hidden; opacity: 0; transition: opacity 1.2s ease; }
.hero-wall.on { opacity: 1; }
.hero-wall .covers-track { gap: 12px; will-change: transform; }
.hero-wall.paused .covers-track { animation-play-state: paused; }
/* Dimmed with a dark layer on each cover (cheap to animate), not a
   brightness filter (redrawn on every moving cover, every frame). */
.hero-wall .cover { width: clamp(84px, 10vw, 148px); border-radius: 10px; transition: transform 0.35s ease, box-shadow 0.35s ease; }
.hero-wall .cover::after { content: ""; position: absolute; inset: 0; background: rgba(0,0,0,0.6); transition: opacity 0.35s ease; pointer-events: none; }
.hero-wall .cover .cover-cap { z-index: 1; }
.hero-wall .cover:hover::after { opacity: 0; }
.hero-wall .cover:hover { transform: scale(1.12); box-shadow: 0 16px 36px rgba(0,0,0,0.55); z-index: 2; }
.covers-title { font-family: 'Archivo Black', sans-serif; font-size: 22px; margin: 0 0 12px 0; color: #2F5D3A; }
@media (prefers-reduced-motion: reduce) {
  .covers-track { animation: none; }
  .covers-row { overflow-x: auto; }
}`;
  const roots = [...document.querySelectorAll("#covers, [data-covers], [data-cover-wall]")];
  if (!roots.length) return;
  if (!document.getElementById("covers-css")) {
    const st = document.createElement("style");
    st.id = "covers-css";
    st.textContent = CSS;
    document.head.appendChild(st);
  }

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // Homepage wall (toProfile): a cover opens the artist's full profile, where
  // their Spotify is. Profile strips: a cover opens that release on Spotify.
  function tile(c, toProfile) {
    const link = toProfile && c.profile_href
      ? `href="${esc(c.profile_href)}"`
      : `href="${esc(c.url)}" target="_blank" rel="noopener"`;
    return `<a class="cover" ${link} title="${esc(c.name)} · ${esc(c.artist)}">
      <img src="${esc(c.image)}" alt="${esc(c.name)} by ${esc(c.artist)}" loading="lazy" decoding="async">
      <span class="cover-cap"><b>${esc(c.name)}</b>${esc(c.artist)}</span>
    </a>`;
  }

  function row(list, reverse, small) {
    // Repeat short lists so the row is always wider than the screen, then
    // twice more so the loop is seamless (the track slides by half).
    let base = list.slice();
    while (base.length < (small ? 24 : 10)) base = base.concat(list);
    const secs = Math.max(40, base.length * (small ? 2.5 : 4));  // slow drift
    const tiles = base.map((c) => tile(c, false)).join("");
    return `<div class="covers-row${reverse ? " reverse" : ""}">
      <div class="covers-track" style="animation-duration:${secs}s">${tiles}${tiles}</div>
    </div>`;
  }

  // The homepage's cover wall behind "Quigley Discovery": the server's pick
  // of ~70 covers (record-player songs first, then newest), dealt out across
  // enough rows to fill the screen, rows drifting in alternating directions.
  // Each row repeats only as much as it takes to cover the screen (twice
  // over, for a seamless loop), and the drift pauses once the wall is
  // scrolled off screen. Covers are dimmed; the one you hover lights up.
  function wall(root) {
    fetch("/api/covers?all=1")
      .then((r) => (r.ok ? r.json() : { covers: [] }))
      .then((d) => {
        let all = d.covers || [];
        if (all.length < 20) return;  // keep the photo until there's enough
        // Phones: fewer covers, so the wall doesn't eat their data.
        if (window.innerWidth < 700) all = all.slice(0, 48);
        const tileW = Math.min(148, Math.max(84, window.innerWidth * 0.10));
        // Enough rows for the whole screen, even if the page first opened in a
        // short window (extra rows are just cut off).
        const tall = Math.max(window.innerHeight, (window.screen && screen.height) || 0, 900);
        const rowsN = Math.max(3, Math.ceil((tall + 60) / (tileW + 12)));
        const rows = Array.from({ length: rowsN }, () => []);
        all.forEach((c, i) => rows[i % rowsN].push(c));
        root.innerHTML = rows.map((list, i) => {
          let base = list.slice();
          const need = Math.ceil(window.innerWidth / (tileW + 12)) + 1;
          while (base.length < need) base = base.concat(list);
          const secs = base.length * (3 + (i % 3) * 0.6);  // slightly different speeds
          const tiles = base.map((c) => tile(c, true)).join("");
          return `<div class="covers-row${i % 2 ? " reverse" : ""}"><div class="covers-track" style="animation-duration:${secs}s">${tiles}${tiles}</div></div>`;
        }).join("");
        const hero = root.closest(".hero");
        if (hero) hero.classList.add("has-wall");
        requestAnimationFrame(() => root.classList.add("on"));
        if ("IntersectionObserver" in window) {
          new IntersectionObserver(([e]) => root.classList.toggle("paused", !e.isIntersecting)).observe(root);
        }
      })
      .catch(() => {});
  }

  roots.forEach((root) => {
    if (root.hasAttribute("data-cover-wall")) { wall(root); return; }
    const artist = root.dataset.artist;
    fetch(artist ? `/api/covers?artist=${encodeURIComponent(artist)}` : "/api/covers")
      .then((r) => (r.ok ? r.json() : { covers: [] }))
      .then((d) => {
        const all = d.covers || [];
        if (all.length < (artist ? 1 : 8)) return;  // nothing worth showing yet
        const small = root.dataset.size === "small";  // slim strip of small tiles, one row
        let rows;
        if (small || (artist && all.length < 16)) rows = row(all, false, small);  // one row
        else rows = row(all.filter((_, i) => i % 2 === 0), false) + row(all.filter((_, i) => i % 2 === 1), true);
        const title = root.dataset.title ? `<h2 class="covers-title">${esc(root.dataset.title)}</h2>` : "";
        root.innerHTML = `${title}<div class="covers${small ? " small" : ""}">${rows}</div>`;
        root.hidden = false;
      })
      .catch(() => {});
  });
})();
