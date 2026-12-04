// The homepage artist feed, on phones and computers. One artist per
// screen, edge to edge: scroll up / down between this week's artists, and
// sideways from an artist's first screen (photo, numbers, Full profile) into
// their top 5 reels. The artist's name stays pinned at the top of their
// screen (in their font, linking to their profile) while you scroll
// sideways. Phones: each reel fills the screen and settles gently into
// place (a fast swipe can pass several). Computers: reels sit side by side
// as tall cards after the photo and scroll freely (stop anywhere), with
// arrows too.
//
// A reel starts playing on its own (muted) when it's on screen. One tap or
// click turns the sound on, and it stays on as you scroll: the reel in the
// middle of the screen is the one you hear. Tap a reel you're hearing to
// turn the sound off again. Reels stop when they leave the screen. Reels
// play from the saved video file; if that link has expired, Instagram's
// player is used instead. Nothing loads until it's on screen. Reels come
// from /api/artist/<slug>/top-reels (saved Instagram data; no API calls).
//
//   QDFeed.mount(el, artists, { intro: (artist, index, count) => "<html>" })
(function () {
  const CSS = `
@media (max-width: 699px) { html.fd-snap { scroll-snap-type: y proximity; } }
.fd { width: 100vw; margin: 18px calc(50% - 50vw) 0; }
.fd-artist { position: relative; height: calc(100svh - var(--fd-top, 96px)); min-height: 520px; scroll-snap-align: start; background: #0E0E0E; border-bottom: 2px solid #EFEFEF; overflow: hidden; }
.fd-head { position: absolute; top: 0; left: 0; right: 0; z-index: 4; display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; padding: 14px 16px 40px; background: linear-gradient(180deg, rgba(0,0,0,0.62) 0%, rgba(0,0,0,0) 100%); pointer-events: none; }
.fd-name { pointer-events: auto; margin: 0; line-height: 0.98; color: #FFFFFF; font-family: 'Vintage2', 'Archivo Black', sans-serif; text-decoration: none; overflow-wrap: break-word; min-width: 0; text-shadow: 0 2px 12px rgba(0,0,0,0.35); }
.fd-count { flex: 0 0 auto; font-size: 12px; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; color: #FFFFFF; background: rgba(0,0,0,0.45); padding: 6px 10px; border-radius: 999px; }
.fd-track { display: flex; height: 100%; overflow-x: auto; overflow-y: hidden; scroll-snap-type: x proximity; overscroll-behavior-x: contain; scrollbar-width: none; }
.fd-track::-webkit-scrollbar { display: none; }
.fd-slide { position: relative; flex: 0 0 100%; height: 100%; scroll-snap-align: start; overflow: hidden; }
.fd-bg { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.fd-shade { position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,0) 40%, rgba(0,0,0,0.88) 100%); pointer-events: none; }
.fd-info { position: absolute; left: 0; right: 0; bottom: 0; z-index: 2; padding: 0 20px 44px; color: #FFFFFF; display: flex; flex-direction: column; gap: 10px; }
.fd-info a, .fd-info .genre-label { color: #FFFFFF; }
.fd-eyebrow { font-size: 12px; font-weight: 800; letter-spacing: 0.1em; text-transform: uppercase; color: #7BE36F; }
.fd-hot { align-self: flex-start; font-size: 13px; font-weight: 800; color: #FFFFFF; background: linear-gradient(90deg, #E2531B, #F29A1E); padding: 6px 12px; border-radius: 999px; box-shadow: 0 6px 18px rgba(226,83,27,0.35); }
.fd-info .card-stats { display: flex; flex-wrap: wrap; gap: 6px 18px; text-decoration: none; color: #FFFFFF; }
.fd-info .card-stat b { font-size: 18px; color: #FFFFFF; }
.fd-info .card-stat small { font-size: 11px; color: rgba(255,255,255,0.75); }
.fd-info .card-stat.up b { color: #7BE36F; }
.fd-info .see-data { flex-basis: 100%; font-size: 14px; font-weight: 700; color: #FFFFFF; text-decoration: underline; text-underline-offset: 4px; }
.fd-actions { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-top: 4px; }
.fd-actions .profile-btn { color: #111111; background: #FFFFFF; text-decoration: none; padding: 12px 18px; border-radius: 999px; font-size: 15px; }
.fd-reels-btn { font: inherit; font-size: 15px; font-weight: 700; color: #FFFFFF; background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.4); padding: 11px 16px; border-radius: 999px; cursor: pointer; }
.fd-hint { font-size: 12px; color: rgba(255,255,255,0.7); margin: 2px 0 0; }
.fd-reel { background: #000000; display: flex; align-items: center; justify-content: center; }
.fd-reel video { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; background: #000000; }
.fd-sound { position: absolute; bottom: 14px; right: 12px; z-index: 3; pointer-events: none; font-size: 12px; font-weight: 800; color: #FFFFFF; background: rgba(0,0,0,0.6); padding: 7px 11px; border-radius: 999px; }
.fd-reel:not(.muted) .fd-sound { display: none; }
.fd-reel.audible .fd-sound { display: block; }
.fd-reel iframe { width: 100%; max-width: 540px; height: 100%; border: 0; display: block; background: #FFFFFF; }
.fd-cover { position: absolute; inset: 0; z-index: 2; background: transparent; border: 0; padding: 0; cursor: pointer; }
.fd-reel.playing .fd-cover { display: none; }
.fd-rank { position: absolute; bottom: 14px; left: 12px; z-index: 3; pointer-events: none; font-size: 12px; font-weight: 800; color: #FFFFFF; background: rgba(0,0,0,0.7); padding: 6px 10px; border-radius: 999px; }
.fd-dots { position: absolute; left: 0; right: 0; bottom: 18px; z-index: 3; display: flex; justify-content: center; gap: 6px; pointer-events: none; }
.fd-dots i { width: 6px; height: 6px; border-radius: 50%; background: rgba(255,255,255,0.4); }
.fd-dots i.on { background: #FFFFFF; }
.fd-artist.on-reel .fd-dots { bottom: 52px; }
.fd-arrow { display: none; }

/* Computers: the photo screen, then the reels side by side as tall cards,
   scrolling freely (no snapping). */
@media (min-width: 700px) {
  .fd-head { padding: 22px 32px 60px; }
  .fd-info { padding: 0 32px 40px; max-width: 640px; }
  .fd-track { scroll-snap-type: none; scroll-behavior: smooth; }
  .fd-slide.fd-intro { flex: 0 0 max(480px, 50%); }
  .fd-slide.fd-reel { flex: 0 0 auto; aspect-ratio: 9 / 16; height: 100%; border-left: 2px solid #0E0E0E; }
  .fd-dots { display: none; }
  .fd-arrow { display: flex; position: absolute; top: 50%; z-index: 5; width: 48px; height: 48px; margin-top: -24px; border-radius: 50%; border: 0; background: rgba(255,255,255,0.92); color: #111111; font-size: 24px; font-weight: 800; align-items: center; justify-content: center; cursor: pointer; box-shadow: 0 6px 20px rgba(0,0,0,0.3); }
  .fd-arrow.prev { left: 16px; }
  .fd-arrow.next { right: 16px; }
  .fd-arrow[hidden] { display: none; }
}`;

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const short = (n) => n >= 1e6 ? (n / 1e6).toFixed(1).replace(/\.0$/, "") + "M"
    : n >= 1e3 ? (n / 1e3).toFixed(n >= 1e5 ? 0 : 1).replace(/\.0$/, "") + "K" : String(n);
  const WIDE = () => window.innerWidth >= 700;

  // The pinned name: as big as fits. Phones break a two-word name onto two
  // lines (sized to the longest word); computers keep it on one line.
  function nameSize(name) {
    const s = String(name);
    if (WIDE()) {
      const room = Math.max(480, window.innerWidth / 2) - 80;
      return Math.max(36, Math.min(76, Math.floor(room / (s.length * 0.92))));
    }
    const len = s.length >= 11 ? s.length : Math.max(...s.split(/\s+/).map((w) => w.length), 1);
    return Math.max(26, Math.min(46, Math.floor((window.innerWidth - 110) / (len * 0.92))));
  }

  // Sound: once turned on, it stays on while you scroll; the reel nearest the
  // middle of the screen is the one you hear (one at a time). Instagram's
  // player (the fallback) can't be paused from outside, so it's stopped by
  // reloading it.
  let soundOn = false;
  let playing = null;  // the reel you can hear
  function stop(slide) {
    if (!slide) return;
    slide.classList.remove("playing", "audible");
    const v = slide.querySelector("video");
    if (v) { v.muted = true; slide.classList.add("muted"); setChip(slide); }
    const f = slide.querySelector("iframe");
    if (f) f.src = f.src;
    if (playing === slide) playing = null;
  }
  function setChip(slide) {
    const c = slide.querySelector(".fd-sound");
    if (c) c.textContent = slide.classList.contains("audible") ? "🔊 Sound on · tap to mute" : "🔊 Tap for sound";
  }
  // Give the sound to this reel (a saved video), muting whichever had it.
  function hear(slide) {
    if (playing && playing !== slide) stop(playing);
    const v = video(slide);
    v.muted = false;
    slide.classList.remove("muted");
    slide.classList.add("audible");
    setChip(slide);
    playing = slide;
    v.play().catch(() => {
      // The browser wants a tap first: keep it playing muted, ask for a tap.
      v.muted = true;
      slide.classList.add("muted");
      slide.classList.remove("audible");
      setChip(slide);
      v.play().catch(() => {});
      if (playing === slide) playing = null;
    });
    window.dispatchEvent(new CustomEvent("qd:sound-start", { detail: { from: "feed" } }));
  }
  // With the sound on, the reel nearest the middle of the screen gets it.
  function follow() {
    if (!soundOn) return;
    let best = null, bestD = Infinity;
    const mx = window.innerWidth / 2, my = window.innerHeight / 2;
    document.querySelectorAll(".fd-reel[data-video]").forEach((s) => {
      const b = s.getBoundingClientRect();
      if (b.right <= 0 || b.left >= window.innerWidth || b.bottom <= 0 || b.top >= window.innerHeight) return;
      const d = Math.hypot(b.left + b.width / 2 - mx, b.top + b.height / 2 - my);
      if (d < bestD) { bestD = d; best = s; }
    });
    if (best && best !== playing) hear(best);
    if (!best && playing) stop(playing);
  }
  let followT = 0;
  const followSoon = () => { clearTimeout(followT); followT = setTimeout(follow, 160); };
  window.addEventListener("scroll", followSoon, { passive: true });

  // Instagram's player says how tall its content is; size it to that.
  window.addEventListener("message", (e) => {
    let host = "";
    try { host = new URL(e.origin).hostname; } catch (err) { return; }
    if (!/instagram\.com$/.test(host)) return;
    let d = e.data;
    try { if (typeof d === "string") d = JSON.parse(d); } catch (err) { return; }
    const h = d && d.type === "MEASURE" && d.details && d.details.height;
    if (!h) return;
    document.querySelectorAll(".fd-reel iframe").forEach((f) => {
      if (f.contentWindow === e.source) f.style.height = Math.min(h, f.parentElement.clientHeight) + "px";
    });
  });

  // Saved video: muted autoplay on screen, a tap for sound.
  function video(slide) {
    let v = slide.querySelector("video");
    if (v) return v;
    v = document.createElement("video");
    v.muted = true; v.loop = true; v.playsInline = true; v.preload = "auto";
    v.setAttribute("playsinline", "");
    if (slide.dataset.poster) v.poster = slide.dataset.poster;
    v.src = slide.dataset.video;
    v.addEventListener("error", () => {  // expired link: Instagram's player
      v.remove();
      delete slide.dataset.video;
      slide.classList.remove("muted");
      const c = slide.querySelector(".fd-sound");
      if (c) c.remove();
      load(slide);
    });
    slide.insertBefore(v, slide.firstChild);
    return v;
  }
  function load(slide) {
    if (!slide.dataset.src || slide.dataset.video || slide.querySelector("iframe")) return;
    const f = document.createElement("iframe");
    f.src = slide.dataset.src;
    f.title = slide.getAttribute("aria-label") || "Reel";
    f.setAttribute("scrolling", "no");
    f.setAttribute("allowtransparency", "true");
    f.allow = "autoplay; encrypted-media; picture-in-picture; web-share";
    slide.insertBefore(f, slide.firstChild);
  }
  function onScreen(slide) {
    if (slide.dataset.video) { video(slide).play().catch(() => {}); followSoon(); }
    else load(slide);
  }
  function offScreen(slide) {
    const v = slide.querySelector("video");
    if (v) v.pause();
    if (slide === playing) stop(slide);
  }
  const seen = "IntersectionObserver" in window ? new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) onScreen(e.target); else offScreen(e.target);
  }), { threshold: 0.6 }) : null;

  function artist(sec, a, intro, reels, i, n) {
    sec.innerHTML = `
      <div class="fd-head">
        <a class="fd-name" href="${esc(a.profile_href || "#")}" style="font-size:${nameSize(a.name)}px;" title="${esc(a.name)}'s full profile">${esc(a.name)}</a>
        <span class="fd-count">${i + 1} of ${n}</span>
      </div>
      <div class="fd-track">
        <div class="fd-slide fd-intro">${intro}</div>
        ${reels.map((r) => `
          <div class="fd-slide fd-reel${r.video ? " muted" : ""}" data-src="${esc(r.embed)}"${r.video ? ` data-video="${esc(r.video)}" data-poster="${esc(r.thumb || "")}"` : ""} aria-label="${esc(a.name)} reel #${r.rank}">
            <span class="fd-rank">#${r.rank} · ${short(r.views)} views</span>
            ${r.video ? `<span class="fd-sound">🔊 Tap for sound</span>` : ""}
            <button class="fd-cover" type="button" aria-label="Play ${esc(a.name)} reel #${r.rank}"></button>
          </div>`).join("")}
      </div>
      ${reels.length ? `
        <button type="button" class="fd-arrow prev" aria-label="Back" hidden>‹</button>
        <button type="button" class="fd-arrow next" aria-label="More reels">›</button>
        <div class="fd-dots" aria-hidden="true">${[0, ...reels].map((_, k) => `<i${k ? "" : ' class="on"'}></i>`).join("")}</div>` : ""}`;
    const track = sec.querySelector(".fd-track");
    const slides = [...sec.querySelectorAll(".fd-slide")];
    const dots = [...sec.querySelectorAll(".fd-dots i")];
    const prev = sec.querySelector(".fd-arrow.prev"), next = sec.querySelector(".fd-arrow.next");
    const step = () => (WIDE() ? Math.max(320, track.clientWidth * 0.6) : track.clientWidth);
    const go = (dx) => track.scrollBy({ left: dx, behavior: "smooth" });
    const btn = sec.querySelector(".fd-reels-btn");
    if (btn) {
      if (!reels.length) btn.remove();
      else btn.addEventListener("click", () => go(slides[0].clientWidth));
    }
    const hint = sec.querySelector(".fd-hint");
    if (hint && !reels.length) hint.remove();
    if (prev) prev.addEventListener("click", () => go(-step()));
    if (next) next.addEventListener("click", () => go(step()));
    track.addEventListener("scroll", () => {
      const x = track.scrollLeft;
      let k = 0;
      slides.forEach((s, j) => { if (s.offsetLeft - track.clientWidth / 2 <= x) k = j; });
      dots.forEach((d, j) => d.classList.toggle("on", j === k));
      sec.classList.toggle("on-reel", x > 4);
      if (prev) prev.hidden = x <= 4;
      if (next) next.hidden = x + track.clientWidth >= track.scrollWidth - 4;
      followSoon();
    }, { passive: true });
    sec.querySelectorAll(".fd-cover").forEach((c) => c.addEventListener("click", () => {
      const s = c.closest(".fd-reel");
      if (s.dataset.video) {
        // Tap the reel you're hearing: sound off (for every reel). Tap any
        // other reel: sound on, here and on the reels you scroll to next.
        if (soundOn && playing === s) { soundOn = false; stop(s); return; }
        soundOn = true;
        hear(s);
        return;
      }
      load(s);
      if (playing && playing !== s) stop(playing);
      s.classList.add("playing");  // taps now reach Instagram's player
      playing = s;
      window.dispatchEvent(new CustomEvent("qd:sound-start", { detail: { from: "feed" } }));
    }));
    if (seen) sec.querySelectorAll(".fd-reel").forEach((s) => seen.observe(s));
  }

  function mount(el, artists, opts) {
    if (!document.getElementById("fd-css")) {
      const st = document.createElement("style");
      st.id = "fd-css";
      st.textContent = CSS;
      document.head.appendChild(st);
    }
    // Screens fit under the sticky menu bar.
    const nav = document.querySelector(".nav");
    const top = () => document.documentElement.style.setProperty("--fd-top", ((nav && nav.offsetHeight) || 0) + "px");
    top();
    window.addEventListener("resize", top);
    document.documentElement.classList.add("fd-snap");
    document.documentElement.style.scrollPaddingTop = "var(--fd-top)";

    el.classList.add("fd");
    el.innerHTML = artists.map((a) => `<section class="fd-artist" data-slug="${esc(a.slug)}"></section>`).join("");
    const secs = [...el.querySelectorAll(".fd-artist")];
    artists.forEach((a, i) => {
      const intro = opts.intro(a, i, artists.length);
      artist(secs[i], a, intro, [], i, artists.length);  // the first screen right away
      fetch(`/api/artist/${encodeURIComponent(a.slug)}/top-reels`)
        .then((r) => (r.ok ? r.json() : { reels: [] }))
        .then((d) => { if ((d.reels || []).length) artist(secs[i], a, intro, d.reels, i, artists.length); })
        .catch(() => {});
    });
    // Another sound on the page stops a playing reel.
    window.addEventListener("qd:sound-start", (e) => { if (!e.detail || e.detail.from !== "feed") { soundOn = false; stop(playing); } });
  }

  window.QDFeed = { mount };
})();
