// The phone homepage feed (phones only; computers keep the phone cards).
// One artist per screen, edge to edge, like TikTok: swipe up / down between
// this week's artists, swipe sideways from an artist's first screen (photo,
// name, numbers, Full profile) into their top 5 reels. Screens snap into
// place. A reel starts playing on its own (muted) when it's on screen, one
// tap turns the sound on, and it stops when you move off it. Reels play from
// the saved video file; if that link has expired, Instagram's player is used
// instead. Nothing loads until it's on screen. Reels come from
// /api/artist/<slug>/top-reels (saved Instagram data; no API calls).
//
//   QDFeed.mount(el, artists, { intro: (artist, index) => "<html>" })
(function () {
  const CSS = `
html.fd-snap { scroll-snap-type: y proximity; }
.fd { width: 100vw; margin: 18px calc(50% - 50vw) 0; }
.fd-artist { position: relative; height: calc(100svh - var(--fd-top, 96px)); min-height: 520px; scroll-snap-align: start; background: #0E0E0E; border-bottom: 2px solid #EFEFEF; overflow: hidden; }
.fd-track { display: flex; height: 100%; overflow-x: auto; overflow-y: hidden; scroll-snap-type: x mandatory; overscroll-behavior-x: contain; scrollbar-width: none; }
.fd-track::-webkit-scrollbar { display: none; }
.fd-slide { position: relative; flex: 0 0 100%; height: 100%; scroll-snap-align: start; scroll-snap-stop: always; overflow: hidden; }
.fd-bg { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.fd-shade { position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,0.35) 0%, rgba(0,0,0,0) 22%, rgba(0,0,0,0.15) 45%, rgba(0,0,0,0.88) 100%); pointer-events: none; }
.fd-count { position: absolute; top: 14px; left: 16px; z-index: 2; font-size: 12px; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; color: #FFFFFF; background: rgba(0,0,0,0.45); padding: 6px 10px; border-radius: 999px; }
.fd-info { position: absolute; left: 0; right: 0; bottom: 0; z-index: 2; padding: 0 20px 44px; color: #FFFFFF; display: flex; flex-direction: column; gap: 10px; }
.fd-info a, .fd-info .genre-label { color: #FFFFFF; }
.fd-eyebrow { font-size: 12px; font-weight: 800; letter-spacing: 0.1em; text-transform: uppercase; color: #7BE36F; }
.fd-name { margin: 0; line-height: 1; color: #FFFFFF; font-family: 'Vintage2', 'Archivo Black', sans-serif; overflow-wrap: break-word; }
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
.fd-sound { position: absolute; top: 14px; right: 14px; z-index: 3; pointer-events: none; font-size: 12px; font-weight: 800; color: #FFFFFF; background: rgba(0,0,0,0.6); padding: 7px 11px; border-radius: 999px; }
.fd-reel:not(.muted) .fd-sound { display: none; }
.fd-reel iframe { width: 100%; max-width: 540px; height: 100%; border: 0; display: block; background: #FFFFFF; }
.fd-cover { position: absolute; inset: 0; z-index: 2; background: transparent; border: 0; padding: 0; cursor: pointer; }
.fd-reel.playing .fd-cover { display: none; }
.fd-rank { position: absolute; bottom: 12px; left: 12px; z-index: 3; pointer-events: none; font-size: 12px; font-weight: 800; color: #FFFFFF; background: rgba(0,0,0,0.7); padding: 6px 10px; border-radius: 999px; }
.fd-dots { position: absolute; left: 0; right: 0; bottom: 18px; z-index: 3; display: flex; justify-content: center; gap: 6px; pointer-events: none; }
.fd-dots i { width: 6px; height: 6px; border-radius: 50%; background: rgba(255,255,255,0.4); }
.fd-dots i.on { background: #FFFFFF; }
.fd-artist.on-reel .fd-dots { bottom: 20px; left: auto; right: 14px; }`;

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const short = (n) => n >= 1e6 ? (n / 1e6).toFixed(1).replace(/\.0$/, "") + "M"
    : n >= 1e3 ? (n / 1e3).toFixed(n >= 1e5 ? 0 : 1).replace(/\.0$/, "") + "K" : String(n);

  // One reel at a time: Instagram's player can't be paused from outside, so a
  // playing reel is stopped by reloading it.
  let playing = null;  // the reel with its sound on
  function stop(slide) {
    if (!slide) return;
    slide.classList.remove("playing");
    const v = slide.querySelector("video");
    if (v) { v.muted = true; slide.classList.add("muted"); }
    const f = slide.querySelector("iframe");
    if (f) f.src = f.src;
    if (playing === slide) playing = null;
  }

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
  function onScreen(slide) {
    if (slide.dataset.video) { const v = video(slide); v.play().catch(() => {}); }
    else load(slide);
  }
  function offScreen(slide) {
    const v = slide.querySelector("video");
    if (v) v.pause();
    if (slide === playing) stop(slide);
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

  // A reel loads when it's mostly on screen, and stops when it leaves.
  const seen = "IntersectionObserver" in window ? new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) onScreen(e.target);
    else offScreen(e.target);
  }), { threshold: 0.6 }) : null;

  function artist(sec, a, intro, reels) {
    sec.innerHTML = `
      <div class="fd-track">
        <div class="fd-slide fd-intro">${intro}</div>
        ${reels.map((r) => `
          <div class="fd-slide fd-reel${r.video ? " muted" : ""}" data-src="${esc(r.embed)}"${r.video ? ` data-video="${esc(r.video)}" data-poster="${esc(r.thumb || "")}"` : ""} aria-label="${esc(a.name)} reel #${r.rank}">
            <span class="fd-rank">#${r.rank} · ${short(r.views)} views</span>
            ${r.video ? `<span class="fd-sound">🔊 Tap for sound</span>` : ""}
            <button class="fd-cover" type="button" aria-label="Play ${esc(a.name)} reel #${r.rank}"></button>
          </div>`).join("")}
      </div>
      ${reels.length ? `<div class="fd-dots" aria-hidden="true">${[0, ...reels].map((_, i) => `<i${i ? "" : ' class="on"'}></i>`).join("")}</div>` : ""}`;
    const track = sec.querySelector(".fd-track");
    const dots = [...sec.querySelectorAll(".fd-dots i")];
    const btn = sec.querySelector(".fd-reels-btn");
    if (btn) {
      if (!reels.length) btn.remove();
      else btn.addEventListener("click", () => track.scrollTo({ left: track.clientWidth, behavior: "smooth" }));
    }
    const hint = sec.querySelector(".fd-hint");
    if (hint && !reels.length) hint.remove();
    track.addEventListener("scroll", () => {
      const i = Math.round(track.scrollLeft / track.clientWidth);
      dots.forEach((d, k) => d.classList.toggle("on", k === i));
      sec.classList.toggle("on-reel", i > 0);
    }, { passive: true });
    sec.querySelectorAll(".fd-cover").forEach((c) => c.addEventListener("click", () => {
      const s = c.closest(".fd-reel");
      if (s.dataset.video) {
        // One tap: sound on (and playing); tap again to pause / resume.
        const v = video(s);
        if (v.muted) {
          if (playing && playing !== s) stop(playing);
          v.muted = false;
          s.classList.remove("muted");
          playing = s;
          v.play().catch(() => {});
        } else if (v.paused) v.play().catch(() => {});
        else { v.pause(); return; }
      } else {
        load(s);
        if (playing && playing !== s) stop(playing);
        s.classList.add("playing");  // taps now reach Instagram's player
        playing = s;
      }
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
      artist(secs[i], a, intro, []);  // show the first screen right away
      fetch(`/api/artist/${encodeURIComponent(a.slug)}/top-reels`)
        .then((r) => (r.ok ? r.json() : { reels: [] }))
        .then((d) => { if ((d.reels || []).length) artist(secs[i], a, intro, d.reels); })
        .catch(() => {});
    });
    // Another sound on the page stops a playing reel.
    window.addEventListener("qd:sound-start", (e) => { if (!e.detail || e.detail.from !== "feed") stop(playing); });
  }

  window.QDFeed = { mount };
})();
