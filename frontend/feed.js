// The homepage artist feed, on phones and computers. One artist per
// screen, edge to edge: scroll up / down between this week's artists, and
// sideways from an artist's first screen (photo, numbers, Full profile) into
// their top 5 reels. The artist's name stays pinned at the top of their
// screen (in their font, linking to their profile) while you scroll
// sideways. Scrolling up and down is the page's own, free scroll (no
// snapping to artists: it pulled the page past "This Week's Artists").
// Phones: each reel fills the screen, and one swipe moves you a
// whole reel, like Instagram (never stops halfway). Computers: reels sit
// side by side as tall cards after the photo and scroll freely (stop
// anywhere), with arrows too.
//
// Only one reel on the page is live at a time (loaded and playing); the
// rest show a still picture. Phones: swipe to a reel to start it.
// Computers: the arrows (or a click on a reel) start the next one. Moving
// on stops and unloads the old reel. It plays muted on its own; one tap
// turns the sound on for that artist (each of their reels you move to plays with
// sound); tap the reel you're hearing to turn it off. Reels play from the
// saved video file; if that link has expired, Instagram's player is used
// instead. Reels come from /api/artist/<slug>/top-reels (saved Instagram
// data; no API calls).
//
//   QDFeed.mount(el, artists, { intro: (artist, index, count) => "<html>" })
(function () {
  const CSS = `
.fd { width: 100vw; margin: 18px calc(50% - 50vw) 0; }
.fd-artist { position: relative; height: calc(100svh - var(--fd-top, 96px)); min-height: 520px; scroll-snap-align: start; background: #0E0E0E; border-bottom: 2px solid #EFEFEF; overflow: hidden; }
.fd-head { position: absolute; top: 0; left: 0; right: 0; z-index: 4; display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; padding: 14px 16px 40px; background: linear-gradient(180deg, rgba(0,0,0,0.62) 0%, rgba(0,0,0,0) 100%); pointer-events: none; }
.fd-name { pointer-events: auto; margin: 0; line-height: 0.98; color: #FFFFFF; font-family: 'Vintage2', 'Archivo Black', sans-serif; text-decoration: none; overflow-wrap: break-word; min-width: 0; text-shadow: 0 2px 12px rgba(0,0,0,0.35); }
.fd-count { flex: 0 0 auto; font-size: 12px; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; color: #FFFFFF; background: rgba(0,0,0,0.45); padding: 6px 10px; border-radius: 999px; }
.fd-track { display: flex; height: 100%; overflow-x: auto; overflow-y: hidden; scroll-snap-type: x mandatory; overscroll-behavior-x: contain; scrollbar-width: none; }
.fd-track::-webkit-scrollbar { display: none; }
.fd-slide { position: relative; flex: 0 0 100%; height: 100%; scroll-snap-align: start; scroll-snap-stop: always; overflow: hidden; }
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
.fd-break { align-self: flex-start; font-size: 13px; font-weight: 800; color: #111111; background: #FFD23F; padding: 6px 12px; border-radius: 999px; text-decoration: none; box-shadow: 0 6px 18px rgba(255,210,63,0.3); }
.fd-scout { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 18px; max-width: 460px; }
.fd-stat { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.fd-stat b { font-family: 'Archivo Black', sans-serif; font-size: 22px; line-height: 1.05; color: #FFFFFF; }
.fd-stat.up b { color: #7BE36F; }
.fd-stat.down b { color: #FF8A80; }
.fd-stat.sp { grid-column: 1 / -1; }
.fd-stat.sp b { font-size: 34px; color: #1ED760; }
.fd-stat small { font-size: 11px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: rgba(255,255,255,0.75); }
.fd-best { align-self: flex-start; font-size: 14px; font-weight: 700; color: #FFFFFF; text-decoration: underline; text-underline-offset: 4px; }
.fd-actions { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-top: 8px; }
.fd-actions .profile-btn { color: #111111; background: #FFFFFF; text-decoration: none; padding: 12px 18px; border-radius: 999px; font-size: 15px; }
.fd-reels-btn { font: inherit; font-size: 15px; font-weight: 700; color: #FFFFFF; background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.4); padding: 11px 16px; border-radius: 999px; cursor: pointer; }
.fd-hint { font-size: 12px; color: rgba(255,255,255,0.7); margin: 2px 0 0; }
.fd-reel { background: #000000; display: flex; align-items: center; justify-content: center; }
.fd-thumb { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.fd-reel video { position: absolute; inset: 0; z-index: 1; width: 100%; height: 100%; object-fit: cover; background: #000000; opacity: 0; transition: opacity 0.25s ease; }
.fd-reel video.on { opacity: 1; }
.fd-sound { position: absolute; bottom: 14px; right: 12px; z-index: 3; pointer-events: none; font-size: 12px; font-weight: 800; color: #FFFFFF; background: rgba(0,0,0,0.6); padding: 7px 11px; border-radius: 999px; }
.fd-reel:not(.muted) .fd-sound { display: none; }
.fd-reel.audible .fd-sound { display: block; }
.fd-reel iframe { position: relative; z-index: 1; width: 100%; max-width: 540px; height: 100%; border: 0; display: block; background: #FFFFFF; }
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
    return Math.max(20, Math.min(46, Math.floor((window.innerWidth - 110) / (len * 0.92))));
  }

  // Only ONE reel on the whole page is live (its video loaded and playing):
  // the current one. Every other reel is a still picture until it becomes
  // current, and a reel that stops being current is stopped and its video
  // unloaded, so the page never plays more than one at a time. One more
  // reel gets ready (downloads, doesn't play): the next one after the
  // current reel, or an artist's first reel while you're on their photo,
  // so a swipe starts it right away. The video fades in over the still
  // picture once it's actually playing.
  // Phones: swiping to a reel makes it current. Computers: the arrows move
  // to the next / previous reel and start it, or click a reel's picture.
  // The current reel stays current while it's mostly on screen; once it
  // isn't, the reel nearest the middle of the screen takes over (or none):
  // that happens mid-swipe, as soon as the new reel is mostly on screen.
  //
  // Sound: once turned on, it stays on while you move through that artist's
  // reels (each one plays with sound); another artist's reels start muted. Tap the reel you're hearing to turn it off.
  // Instagram's player (the fallback) can't be paused from outside, so it's
  // stopped by removing it.
  let soundOn = false;
  let current = null;  // the one live reel
  let ready = null;    // the one reel downloading ahead, not playing
  function setChip(slide) {
    const c = slide.querySelector(".fd-sound");
    if (c) c.textContent = slide.classList.contains("audible") ? "🔊 Sound on · tap to mute" : "🔊 Tap for sound";
  }
  // The video players: just 2, reused for every reel (the one playing and
  // the one getting ready). Phones (iPhone Safari especially) only allow
  // sound on a player that a tap has started, so the tap that turns the
  // sound on "unlocks" both, and they stay allowed as they move from reel to
  // reel. A brand-new player per reel would come up muted now and then.
  const pool = [];
  function player() {
    let v = pool.find((p) => !p._slide || (p._slide !== current && p._slide !== ready));
    if (v) { if (v._slide) unload(v._slide); return v; }
    return makePlayer();
  }
  function makePlayer() {
    const v = document.createElement("video");
    v.loop = true; v.playsInline = true; v.preload = "auto";
    v.setAttribute("playsinline", "");
    v.addEventListener("playing", () => v.classList.add("on"));  // fade in
    v.addEventListener("error", () => {  // expired link: Instagram's player
      const slide = v._slide;
      if (!slide || !v.getAttribute("src")) return;  // unloaded on purpose
      unload(slide);
      delete slide.dataset.video;
      slide.classList.remove("muted", "audible");
      const c = slide.querySelector(".fd-sound");
      if (c) c.remove();
      if (slide === current) load(slide);
    });
    pool.push(v);
    return v;
  }
  function unlock() {  // inside the sound tap: allow sound on both players
    while (pool.length < 2) makePlayer();
    pool.forEach((v) => {
      if (v._slide && v._slide === current) return;
      const was = v.muted;
      v.muted = false;
      const p = v.play();
      v.pause();
      v.muted = was;
      if (p && p.catch) p.catch(() => {});
    });
  }
  function unload(slide) {
    slide.classList.remove("live", "playing", "audible");
    const v = slide.querySelector("video");
    if (v) {
      v._slide = null;
      v.pause(); v.removeAttribute("src"); v.load(); v.remove();
      v.classList.remove("on");
    }
    const f = slide.querySelector("iframe");
    if (f) f.remove();
    if (slide.dataset.video) slide.classList.add("muted");
    setChip(slide);
    if (slide === ready) ready = null;
  }
  function load(slide) {  // Instagram's player (when there's no saved video)
    if (!slide.dataset.src || slide.dataset.video || slide.querySelector("iframe")) return;
    const f = document.createElement("iframe");
    f.src = slide.dataset.src;
    f.title = slide.getAttribute("aria-label") || "Reel";
    f.setAttribute("scrolling", "no");
    f.setAttribute("allowtransparency", "true");
    f.allow = "autoplay; encrypted-media; picture-in-picture; web-share";
    slide.insertBefore(f, slide.firstChild);
  }
  function video(slide) {  // the saved video file, in one of the 2 players
    let v = slide.querySelector("video");
    if (v) return v;
    v = player();
    v._slide = slide;
    v.muted = true;
    v.classList.remove("on");
    v.poster = slide.dataset.poster || "";
    v.src = slide.dataset.video;
    slide.insertBefore(v, slide.firstChild);
    return v;
  }
  // Play the current reel: with sound if it's on, else muted.
  function play(slide) {
    const v = slide.querySelector("video");
    if (!v) return;
    v.muted = !soundOn;
    slide.classList.toggle("muted", !soundOn);
    slide.classList.toggle("audible", soundOn);
    setChip(slide);
    const muteIt = () => {
      v.muted = true;
      slide.classList.add("muted");
      slide.classList.remove("audible");
      setChip(slide);
      v.play().catch(() => {});
    };
    v.play().catch((err) => {
      if (v._slide !== slide || slide !== current) return;  // moved on meanwhile
      // Only a real "needs a tap first" refusal mutes it (it keeps playing
      // muted and asks for a tap); a hiccup mid-swipe just tries again.
      if (err && err.name === "NotAllowedError") muteIt();
      else v.play().catch((e2) => { if (e2 && e2.name === "NotAllowedError") muteIt(); });
    });
    if (soundOn) window.dispatchEvent(new CustomEvent("qd:sound-start", { detail: { from: "feed" } }));
  }
  // Sound stays on while you move between one artist's reels; moving to
  // another artist's reels turns it off (tap again to hear them).
  let soundSec = null;
  function setCurrent(slide) {
    if (slide === current) return;
    if (current) unload(current);
    current = slide || null;
    if (current === ready) ready = null;  // already downloaded: starts at once
    if (current) {
      const sec = current.closest(".fd-artist");
      if (soundOn && soundSec && sec !== soundSec) soundOn = false;
      if (soundOn) soundSec = sec;
      current.classList.add("live");
      if (current.dataset.video) { video(current); play(current); }
      else load(current);
    }
    document.querySelectorAll(".fd-artist").forEach((s) => s._arrows && s._arrows());
    warm();
  }
  // Get the reel you'll most likely go to next ready: the one after the
  // current reel, or the first reel of the artist on screen.
  function warm() {
    let to = null;
    if (current) {
      const list = [...current.parentElement.querySelectorAll(".fd-reel")];
      to = list[list.indexOf(current) + 1] || null;
    } else {
      let best = 0;
      document.querySelectorAll(".fd-artist").forEach((sec) => {
        const f = shown(sec);
        if (f > best) { best = f; to = sec.querySelector(".fd-reel"); }
      });
    }
    if (to && !to.dataset.video) to = null;  // never preload Instagram's player
    if (to === ready) return;
    if (ready && ready !== current) unload(ready);
    ready = to;
    if (ready) video(ready).pause();
  }
  // How much of a reel is on screen (0 to 1).
  function shown(el) {
    const b = el.getBoundingClientRect();
    if (!b.width || !b.height) return 0;
    const w = Math.min(b.right, window.innerWidth) - Math.max(b.left, 0);
    const h = Math.min(b.bottom, window.innerHeight) - Math.max(b.top, 0);
    return w > 0 && h > 0 ? (w * h) / (b.width * b.height) : 0;
  }
  let holdTil = 0;  // the arrows / a click chose a reel: let its scroll finish
  function pick() {
    if (Date.now() < holdTil) { clearTimeout(pickT); pickT = setTimeout(pick, holdTil - Date.now()); return; }
    if (current && current.isConnected && shown(current) >= 0.6) { warm(); return; }
    let best = null, bestD = Infinity;
    const mx = window.innerWidth / 2, my = window.innerHeight / 2;
    document.querySelectorAll(".fd-reel").forEach((s) => {
      if (shown(s) < 0.6) return;
      const b = s.getBoundingClientRect();
      const d = Math.hypot(b.left + b.width / 2 - mx, b.top + b.height / 2 - my);
      if (d < bestD) { bestD = d; best = s; }
    });
    setCurrent(best);
    warm();
  }
  // Switch as soon as a reel crosses 60% on screen (mid-swipe), with a
  // short after-scroll check as a backup.
  let pickT = 0;
  const pickSoon = () => { clearTimeout(pickT); pickT = setTimeout(pick, 90); };
  const seen = "IntersectionObserver" in window
    ? new IntersectionObserver(() => pick(), { threshold: [0.6] }) : null;
  const choose = (s) => { holdTil = Date.now() + 700; setCurrent(s); };
  window.addEventListener("scroll", pickSoon, { passive: true });
  window.addEventListener("resize", pickSoon);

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
            ${r.thumb ? `<img class="fd-thumb" src="${esc(r.thumb)}" alt="" loading="lazy" decoding="async">` : ""}
            <span class="fd-rank">#${r.rank}${r.views ? ` · ${short(r.views)} views` : ""}</span>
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
    const reelSlides = slides.filter((s) => s.classList.contains("fd-reel"));
    const step = () => (WIDE() ? Math.max(320, track.clientWidth * 0.6) : track.clientWidth);
    const go = (dx) => track.scrollBy({ left: dx, behavior: "smooth" });
    // Scroll a reel to the middle of the screen.
    const reveal = (s) => {
      const b = s.getBoundingClientRect(), t = track.getBoundingClientRect();
      track.scrollTo({ left: track.scrollLeft + b.left - t.left - (track.clientWidth - b.width) / 2, behavior: "smooth" });
    };
    // Arrows: the next / previous reel becomes the live one.
    const move = (d) => {
      const k = reelSlides.indexOf(current);
      const to = k < 0 ? (d > 0 ? reelSlides[0] : null) : reelSlides[k + d];
      if (to) { choose(to); reveal(to); }
      else if (d < 0) track.scrollTo({ left: 0, behavior: "smooth" });
      else go(step());
    };
    sec._arrows = () => {
      const x = track.scrollLeft;
      if (prev) prev.hidden = x <= 4;
      if (next) next.hidden = x + track.clientWidth >= track.scrollWidth - 4
        && reelSlides.indexOf(current) >= reelSlides.length - 1;
    };
    const btn = sec.querySelector(".fd-reels-btn");
    if (btn) {
      if (!reels.length) btn.remove();
      else btn.addEventListener("click", () => {
        if (WIDE()) { choose(reelSlides[0]); reveal(reelSlides[0]); }
        else go(slides[0].clientWidth);
      });
    }
    const hint = sec.querySelector(".fd-hint");
    if (hint && !reels.length) hint.remove();
    if (prev) prev.addEventListener("click", () => move(-1));
    if (next) next.addEventListener("click", () => move(1));
    track.addEventListener("scroll", () => {
      const x = track.scrollLeft;
      let k = 0;
      slides.forEach((s, j) => { if (s.offsetLeft - track.clientWidth / 2 <= x) k = j; });
      dots.forEach((d, j) => d.classList.toggle("on", j === k));
      sec.classList.toggle("on-reel", x > 4);
      sec._arrows();
      pickSoon();
    }, { passive: true });
    sec.querySelectorAll(".fd-cover").forEach((c) => c.addEventListener("click", () => {
      const s = c.closest(".fd-reel");
      if (s !== current) {
        // A still reel: it becomes the live one, with sound.
        soundOn = true;
        soundSec = sec;
        choose(s);
        reveal(s);
        unlock();
        if (!s.dataset.video) {
          s.classList.add("playing");  // taps now reach Instagram's player
          window.dispatchEvent(new CustomEvent("qd:sound-start", { detail: { from: "feed" } }));
        }
        return;
      }
      if (s.dataset.video) {
        // Tap the reel you're hearing: sound off. Tap it while muted: sound
        // on, here and on this artist's other reels as you move along.
        soundOn = !s.classList.contains("audible");
        if (soundOn) soundSec = sec;
        play(s);
        if (soundOn) unlock();
        return;
      }
      s.classList.add("playing");
      window.dispatchEvent(new CustomEvent("qd:sound-start", { detail: { from: "feed" } }));
    }));
    if (seen) reelSlides.forEach((s) => seen.observe(s));
    sec._arrows();
    pickSoon();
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
    // Another sound on the page mutes the feed (Instagram's player is
    // stopped by reloading it).
    window.addEventListener("qd:sound-start", (e) => {
      if (e.detail && e.detail.from === "feed") return;
      soundOn = false;
      if (!current) return;
      if (current.querySelector("video")) play(current);
      const f = current.querySelector("iframe");
      if (f) { f.src = f.src; current.classList.remove("playing"); }
    });
  }

  window.QDFeed = { mount };
})();
