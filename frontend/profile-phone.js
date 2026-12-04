// Profiles on phones only: the Instagram reel moves out of the dark top
// section into the photo grid, as a fourth tile next to the three photos
// (a 2 x 2 grid), so the top section ends at the record player. The tile
// plays the reel on its own, muted, while it's on screen; one tap opens it
// full screen with sound, and closing it stops it. It plays the saved video
// file of the profile's reel (/api/artist/<slug>/hero-reel), or if that one
// has none, their top reel that has one (/top-reels); no API calls. Without
// any, the tile shows a play button and opens Instagram's player.
// Computers keep the reel beside the top section.
(function () {
  if (!window.matchMedia || !matchMedia("(max-width: 699px)").matches) return;
  const hero = document.querySelector("[data-hero]");
  const reelBox = document.querySelector("[data-profile-reel]");
  const grid = hero && hero.nextElementSibling;
  let src = hero && hero.dataset.reelSrc;
  if (!hero || !reelBox || !grid || !src || !grid.querySelector("img")) return;

  const CSS = `
.pp-grid { grid-template-columns: 1fr 1fr !important; gap: 10px !important; }
.pp-reel { position: relative; aspect-ratio: 1; border-radius: 16px; overflow: hidden; background: #111111; border: 0; padding: 0; cursor: pointer; display: block; width: 100%; }
.pp-reel img, .pp-reel video { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; display: block; }
.pp-reel.has-video .pp-play { display: none; }
.pp-over video { width: 100%; max-width: 420px; height: 100%; max-height: 760px; object-fit: contain; background: #000000; border-radius: 12px; }
.pp-reel .pp-play { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; }
.pp-reel .pp-play i { width: 52px; height: 52px; border-radius: 50%; background: rgba(0,0,0,0.55); border: 2px solid rgba(255,255,255,0.85); display: flex; align-items: center; justify-content: center; color: #FFFFFF; font-style: normal; font-size: 20px; padding-left: 4px; box-sizing: border-box; }
.pp-reel .pp-label { position: absolute; left: 10px; bottom: 10px; font-size: 12px; font-weight: 800; color: #FFFFFF; background: rgba(0,0,0,0.55); padding: 4px 9px; border-radius: 999px; }
.pp-over { position: fixed; inset: 0; z-index: 100; background: rgba(0,0,0,0.92); display: flex; align-items: center; justify-content: center; padding: 56px 12px 20px; }
.pp-over[hidden] { display: none; }
.pp-over iframe { width: 100%; max-width: 420px; height: 100%; max-height: 760px; border: 0; border-radius: 12px; background: #FFFFFF; }
.pp-close { position: absolute; top: 10px; right: 12px; width: 44px; height: 44px; border-radius: 50%; border: 0; background: rgba(255,255,255,0.16); color: #FFFFFF; font-size: 24px; line-height: 1; cursor: pointer; }`;
  const st = document.createElement("style");
  st.textContent = CSS;
  document.head.appendChild(st);

  // Take the reel out of the top section (its player isn't loaded until tapped).
  reelBox.remove();
  grid.classList.add("pp-grid");
  const name = (document.querySelector("h1") || {}).textContent || "Their";
  const tile = document.createElement("button");
  tile.type = "button";
  tile.className = "pp-reel";
  tile.setAttribute("aria-label", `Play ${name.trim()}'s reel`);
  tile.innerHTML = `<span class="pp-play"><i>▶</i></span><span class="pp-label">Reel</span>`;
  grid.appendChild(tile);

  let file = null;  // the saved video file, if it plays
  const code = (src.match(/\/(?:p|reel)\/([^/]+)/) || [])[1];
  const slug = encodeURIComponent(hero.dataset.slug);
  fetch(`/api/artist/${slug}/hero-reel${code ? `?code=${encodeURIComponent(code)}` : ""}`)
    .then((r) => (r.ok ? r.json() : {}))
    .then((d) => {
      if (code && (d.url || "").includes(code)) return d;
      // The profile's own reel has no saved video: use their top one that does.
      return fetch(`/api/artist/${slug}/top-reels`)
        .then((r) => (r.ok ? r.json() : {}))
        .then((t) => {
          const r = (t.reels || []).find((x) => x.video);
          if (!r) return {};
          src = r.embed;  // Instagram's player, if the video fails
          return { video: r.video, thumb: r.thumb, url: r.url };
        });
    })
    .then((d) => {
      if (!d || (!d.thumb && !d.video)) return;
      if (d.thumb) {
        const img = document.createElement("img");
        img.src = d.thumb;
        img.alt = "";
        img.loading = "lazy";
        img.onerror = () => img.remove();
        tile.prepend(img);
      }
      if (!d.video) return;
      // Plays muted in the grid while it's on screen.
      const v = document.createElement("video");
      v.muted = true; v.loop = true; v.playsInline = true; v.preload = "none";
      v.setAttribute("playsinline", "");
      v.src = d.video;
      v.addEventListener("error", () => { v.remove(); file = null; tile.classList.remove("has-video"); });
      tile.insertBefore(v, tile.querySelector(".pp-play"));
      file = d.video;
      tile.classList.add("has-video");
      if ("IntersectionObserver" in window) {
        new IntersectionObserver((es) => es.forEach((e) => {
          if (e.isIntersecting && over.hidden) v.play().catch(() => {}); else v.pause();
        }), { threshold: 0.5 }).observe(tile);
      }
    })
    .catch(() => {});

  const over = document.createElement("div");
  over.className = "pp-over";
  over.hidden = true;
  over.innerHTML = `<button type="button" class="pp-close" aria-label="Close">×</button>`;
  document.body.appendChild(over);
  function close() {
    over.hidden = true;
    const f = over.querySelector("iframe, video");
    if (f) { if (f.pause) f.pause(); f.remove(); }  // stops the sound
    document.documentElement.style.overflow = "";
    // Back in the grid: the tile keeps playing (muted) if it's on screen.
    const small = tile.querySelector("video"), b = tile.getBoundingClientRect();
    if (small && b.bottom > 0 && b.top < window.innerHeight) small.play().catch(() => {});
  }
  tile.addEventListener("click", () => {
    window.dispatchEvent(new Event("qd:stop-sounds"));  // the record player, videos, etc.
    const small = tile.querySelector("video");
    if (small) small.pause();
    if (file) {
      // One tap: the reel full screen, with sound, from where the tile was.
      const v = document.createElement("video");
      v.src = file;
      v.playsInline = true; v.setAttribute("playsinline", "");
      v.controls = true; v.loop = true;
      if (small && small.currentTime) v.currentTime = small.currentTime;
      over.appendChild(v);
      over.hidden = false;
      document.documentElement.style.overflow = "hidden";
      v.play().catch(() => {});
      window.dispatchEvent(new CustomEvent("qd:sound-start", { detail: { from: "profile-reel" } }));
      return;
    }
    const f = document.createElement("iframe");
    f.src = src;
    f.title = "Reel on Instagram";
    f.setAttribute("scrolling", "no");
    f.setAttribute("allowtransparency", "true");
    f.allow = "autoplay; encrypted-media; picture-in-picture; web-share";
    over.appendChild(f);
    over.hidden = false;
    document.documentElement.style.overflow = "hidden";
  });
  over.querySelector(".pp-close").addEventListener("click", close);
  over.addEventListener("click", (e) => { if (e.target === over) close(); });
  window.addEventListener("qd:sound-start", (e) => { if (!e.detail || e.detail.from !== "profile-reel") close(); });
})();
