// The reels phone: a phone frame you scroll through, showing an artist's 5
// most-viewed Instagram Reels in order (#1 = most viewed). Used on the
// homepage artist cards. Data: /api/artist/<slug>/top-reels (saved
// Instagram data; no API calls).
//
// Embedded Instagram players swallow scrolling, so each reel has a
// see-through cover: scroll over it to move through the phone like a feed.
// Reels play from the saved video file when there is one: the reel on
// screen plays on its own (muted) and one click turns the sound on. Without
// one (or once the link expires), tapping the cover hands taps to
// Instagram's player. Only ONE reel on the whole page is live (loaded and
// playing): the current reel of the phone you last scrolled to or touched.
// Every other reel is a still picture, and a reel that stops being current
// is stopped and unloaded, so a page with several phones stays light.
//
// An optional first screen (opts.intro: HTML) introduces the artist (name,
// photos, numbers, links); scroll down from it into the reels.
//
//   QDPhone.mount(el, slug, { intro: "<first screen>", fallback: "<html if no reels and no intro>" })
(function () {
  const CSS = `
.qp { display: flex; flex-direction: column; align-items: center; gap: 10px; }
.qp-phone { position: relative; width: 280px; max-width: 100%; height: 560px; border-radius: 42px; background: #0E0E0E; padding: 11px; box-shadow: 0 20px 50px rgba(0,0,0,0.3), inset 0 0 0 2px #2A2A2A; }
.qp-notch { position: absolute; top: 11px; left: 50%; transform: translateX(-50%); width: 90px; height: 22px; background: #0E0E0E; border-radius: 0 0 13px 13px; z-index: 3; }
.qp-screen { width: 100%; height: 100%; border-radius: 32px; overflow-y: auto; scroll-snap-type: y proximity; background: #FFFFFF; scrollbar-width: none; scroll-behavior: smooth; }
.qp-screen::-webkit-scrollbar { display: none; }
.qp-slide { position: relative; height: 100%; scroll-snap-align: start; overflow: hidden; background: #FFFFFF; }
.qp-slide iframe { width: 100%; height: 100%; border: 0; display: block; }
.qp-thumb { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.qp-slide iframe { position: relative; z-index: 1; }
.qp-slide video { position: absolute; inset: 0; z-index: 1; width: 100%; height: 100%; object-fit: cover; background: #000000; }
.qp-sound { position: absolute; bottom: 12px; left: 50%; transform: translateX(-50%); z-index: 3; pointer-events: none; font-size: 12px; font-weight: 800; color: #FFFFFF; background: rgba(0,0,0,0.6); padding: 6px 10px; border-radius: 999px; white-space: nowrap; }
.qp-slide:not(.muted) .qp-sound { display: none; }
.qp-cover { position: absolute; inset: 0; z-index: 2; cursor: pointer; background: transparent; border: 0; padding: 0; }
.qp-slide.playing .qp-cover { display: none; }
.qp-rank { position: absolute; top: 70px; left: 10px; z-index: 2; pointer-events: none; font-family: 'Archivo Black', sans-serif; font-size: 14px; color: #FFFFFF; background: rgba(17,17,17,0.8); padding: 4px 10px; border-radius: 999px; }
.qp-bar { display: flex; align-items: center; gap: 12px; font-size: 14px; }
.qp-bar button { width: 36px; height: 36px; border-radius: 50%; border: 1px solid rgba(127,127,127,0.4); background: transparent; color: inherit; font-size: 15px; cursor: pointer; }
.qp-bar button:disabled { opacity: 0.3; cursor: default; }
.qp-now { min-width: 120px; text-align: center; font-weight: 700; }
.qp-now small { display: block; font-weight: 500; font-size: 12px; opacity: 0.7; }
.qp-intro { display: flex; flex-direction: column; gap: 10px; padding: 40px 18px 16px; color: #111111; text-align: left; overflow-y: auto; }
.qp-intro a { color: inherit; }
.qp-next { margin-top: auto; align-self: center; font-size: 12px; font-weight: 700; color: #6B6B6B; background: none; border: 0; cursor: pointer; padding: 4px 8px; animation: qp-nudge 1.8s ease-in-out infinite; }
@keyframes qp-nudge { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(4px); } }
@media (prefers-reduced-motion: reduce) { .qp-next { animation: none; } }`;
  function css() {
    if (document.getElementById("qp-css")) return;
    const st = document.createElement("style");
    st.id = "qp-css";
    st.textContent = CSS;
    document.head.appendChild(st);
  }
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const views = (n) => n >= 1e6 ? (n / 1e6).toFixed(1).replace(/\.0$/, "") + "M"
    : n >= 1e3 ? (n / 1e3).toFixed(n >= 1e5 ? 0 : 1).replace(/\.0$/, "") + "K" : String(n);

  // Only one reel plays at a time, across every phone on the page. A website
  // can't pause Instagram's player, but reloading it stops it, so starting a
  // reel reloads whichever one was playing (and moving off a reel stops it).
  let nowPlaying = null;  // the slide whose player was started
  let live = null;        // the one slide on the page with a player loaded
  function unload(slide) {
    slide.classList.remove("playing");
    const v = slide.querySelector("video");
    if (v) { v.pause(); v.removeAttribute("src"); v.load(); v.remove(); }
    const f = slide.querySelector("iframe");
    if (f) f.remove();
    if (slide.dataset.video) slide.classList.add("muted");
    if (nowPlaying === slide) nowPlaying = null;
  }
  function stop(slide) {
    if (!slide) return;
    slide.classList.remove("playing");
    const v = slide.querySelector("video");
    if (v) { v.muted = true; slide.classList.add("muted"); }
    const f = slide.querySelector("iframe");
    if (f) f.src = f.src;  // reload = stop
    if (nowPlaying === slide) nowPlaying = null;
  }
  function start(slide) {
    if (nowPlaying && nowPlaying !== slide) stop(nowPlaying);
    slide.classList.add("playing");  // cover steps aside so taps reach the player
    nowPlaying = slide;
  }

  // Instagram's player tells the page how tall its content is (a "MEASURE"
  // message). Stretched taller than that, it lays out wrong (wide videos get
  // black bars and its "View more on Instagram" band lands on the video), so
  // size each player to the height it asks for.
  window.addEventListener("message", (e) => {
    if (!/instagram\.com$/.test(new URL(e.origin).hostname)) return;
    let d = e.data;
    try { if (typeof d === "string") d = JSON.parse(d); } catch (err) { return; }
    const h = d && d.type === "MEASURE" && d.details && d.details.height;
    if (!h) return;
    document.querySelectorAll(".qp-slide iframe").forEach((f) => {
      if (f.contentWindow === e.source) f.style.height = h + "px";
    });
  });

  function build(el, reels, intro) {
    const off = intro ? 1 : 0;  // slide index of the first reel
    el.innerHTML = `
      <div class="qp">
        <div class="qp-phone">
          <div class="qp-notch" aria-hidden="true"></div>
          <div class="qp-screen" tabindex="0" aria-label="${intro ? "About this artist, then their" : "Top"} ${reels.length} reels, scroll for the next">
            ${intro ? `<div class="qp-slide qp-intro" data-i="0">${intro}${reels.length ? `<button type="button" class="qp-next">Reels ↓</button>` : ""}</div>` : ""}
            ${reels.map((r, k) => `
              <div class="qp-slide${r.video ? " muted" : ""}" data-i="${k + off}" data-src="${esc(r.embed)}"${r.video ? ` data-video="${esc(r.video)}" data-poster="${esc(r.thumb || "")}"` : ""}>
                ${r.thumb ? `<img class="qp-thumb" src="${esc(r.thumb)}" alt="" loading="lazy" decoding="async">` : ""}
                <span class="qp-rank">#${r.rank}</span>
                ${r.video ? `<span class="qp-sound">🔊 Tap for sound</span>` : ""}
                <button class="qp-cover" type="button" aria-label="Play reel #${r.rank}"></button>
              </div>`).join("")}
          </div>
        </div>
        <div class="qp-bar">
          <button type="button" data-step="-1" aria-label="Previous">↑</button>
          <span class="qp-now"></span>
          <button type="button" data-step="1" aria-label="Next">↓</button>
        </div>
      </div>`;
    const screen = el.querySelector(".qp-screen");
    const slides = [...el.querySelectorAll(".qp-slide")];
    const now = el.querySelector(".qp-now");
    const [up, down] = el.querySelectorAll(".qp-bar button");
    let current = -1;

    function load(i) {  // create the player only when needed
      const s = slides[i];
      if (!s || s.classList.contains("qp-intro")) return;
      // Only one live reel on the page: unload the last one.
      if (live && live !== s) unload(live);
      live = s;
      if (s.dataset.video) {
        if (s.querySelector("video")) return;
        const v = document.createElement("video");
        v.muted = true; v.loop = true; v.playsInline = true; v.preload = "auto";
        v.setAttribute("playsinline", "");
        if (s.dataset.poster) v.poster = s.dataset.poster;
        v.src = s.dataset.video;
        v.addEventListener("error", () => {  // expired link: Instagram's player
          if (!v.getAttribute("src")) return;  // unloaded on purpose
          v.remove();
          delete s.dataset.video;
          s.classList.remove("muted");
          const c = s.querySelector(".qp-sound");
          if (c) c.remove();
          load(i);
        });
        s.insertBefore(v, s.firstChild);
        return;
      }
      if (!s.dataset.src || s.querySelector("iframe")) return;
      const f = document.createElement("iframe");
      f.src = s.dataset.src;
      f.title = `Reel #${i + 1}`;
      f.setAttribute("scrolling", "no");
      f.setAttribute("allowtransparency", "true");
      f.allow = "autoplay; encrypted-media; picture-in-picture; web-share";
      // Instagram's player lays out wrong below ~326px wide (its "View more
      // on Instagram" box lands on the video), so render it at 326px and
      // shrink it to the phone's screen.
      const k = Math.min(1, s.clientWidth / 326);
      f.style.width = "326px";
      f.style.height = (s.clientHeight / k) + "px";
      f.style.transform = `scale(${k})`;
      f.style.transformOrigin = "0 0";
      s.insertBefore(f, s.firstChild);
    }
    function mark(i) {
      if (i === current) return;
      current = i;
      // Only the reel on screen loads; leaving a reel unloads it.
      if (live && slides.includes(live) && live !== slides[i]) { unload(live); live = null; }
      if (onScreen) load(i);
      // The reel on screen plays (muted until clicked); the rest pause.
      slides.forEach((s, k) => {
        const v = s.querySelector("video");
        if (!v) return;
        if (k === i && onScreen) v.play().catch(() => {}); else v.pause();
      });
      const r = reels[i - off];
      now.innerHTML = r ? `#${r.rank}${r.views ? ` · ${views(r.views)} views` : ""}<small>${esc(r.posted || "")}</small>`
        : `Top ${reels.length} reels<small>scroll down</small>`;
      up.disabled = i === 0;
      down.disabled = i === slides.length - 1;
    }
    function go(i) {
      i = Math.max(0, Math.min(slides.length - 1, i));
      screen.scrollTo({ top: slides[i].offsetTop, behavior: "smooth" });
      mark(i);
    }
    screen.addEventListener("scroll", () => mark(Math.round(screen.scrollTop / screen.clientHeight)), { passive: true });
    el.querySelectorAll(".qp-cover").forEach((b) => b.addEventListener("click", () => {
      const s = b.closest(".qp-slide");
      mark(Number(s.dataset.i));
      load(Number(s.dataset.i));
      const v = s.querySelector("video");
      if (v) {
        // One click: sound on. Click again to pause / resume.
        if (v.muted) {
          if (nowPlaying && nowPlaying !== s) stop(nowPlaying);
          v.muted = false;
          s.classList.remove("muted");
          nowPlaying = s;
          v.play().catch(() => {});
          window.dispatchEvent(new CustomEvent("qd:sound-start", { detail: { from: "phone" } }));
        } else if (v.paused) v.play().catch(() => {});
        else v.pause();
        return;
      }
      start(s);
    }));
    // Only play while the phone is on screen.
    let onScreen = false;
    if ("IntersectionObserver" in window) {
      new IntersectionObserver((es) => es.forEach((e) => {
        onScreen = e.isIntersecting;
        const s = slides[current];
        if (!s) return;
        if (onScreen) {
          if (!live || !live.isConnected || live.getBoundingClientRect().bottom <= 0
            || live.getBoundingClientRect().top >= window.innerHeight) load(current);
          const v = s.querySelector("video");
          if (v) v.play().catch(() => {});
        } else if (live === s) { unload(s); live = null; }
      }), { threshold: 0.5 }).observe(el);
    } else onScreen = true;
    [up, down].forEach((b) => b.addEventListener("click", () => go(current + Number(b.dataset.step))));
    const next = el.querySelector(".qp-next");
    if (next) next.addEventListener("click", () => go(1));
    screen.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { e.preventDefault(); go(current + 1); }
      if (e.key === "ArrowUp") { e.preventDefault(); go(current - 1); }
    });
    mark(0);
  }

  // Another sound on the page stops the phone's.
  window.addEventListener("qd:sound-start", (e) => { if (!e.detail || e.detail.from !== "phone") stop(nowPlaying); });

  function mount(el, slug, opts) {
    css();
    const fallback = (opts && opts.fallback) || "";
    fetch(`/api/artist/${encodeURIComponent(slug)}/top-reels`)
      .then((r) => (r.ok ? r.json() : { reels: [] }))
      .then((d) => {
        const reels = d.reels || [];
        if (reels.length || (opts && opts.intro)) build(el, reels, opts && opts.intro);
        else el.innerHTML = fallback;
      })
      .catch(() => { if (opts && opts.intro) build(el, [], opts.intro); else el.innerHTML = fallback; });
  }

  window.QDPhone = { mount };
})();
