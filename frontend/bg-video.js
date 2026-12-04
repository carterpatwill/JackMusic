// An artist's music video behind a section, as a still photo (the video's
// YouTube thumbnail) that starts playing, with sound, when you hover over it,
// and goes back to the photo when you leave. Browsers only allow sound once
// the visitor has clicked or tapped something on the page; until then it
// plays muted with a "Click for sound" tag, and a click turns it on. On phones (no hover) a tap on the
// section's background plays / stops it. Mark any section with
// data-bg-video; each one on a page gets a different artist from this week
// (shuffled per visit), or pin one with data-bg-video="<slug>". The video is
// credited bottom right. Videos come from the saved YouTube uploads
// (/api/bg-videos; no API calls).
(function () {
  const spots = [...document.querySelectorAll("[data-bg-video]")];
  const still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  const CSS = `
.bgv-on { position: relative; isolation: isolate; overflow: hidden; border-radius: 24px; background: #0E0E0E; padding: 36px 32px 44px !important; }
.bgv-on > .bgv-media { position: absolute; inset: 0; z-index: -2; overflow: hidden; pointer-events: none; }
.bgv-media img { width: 100%; height: 100%; object-fit: cover; display: block; transform: scale(1.02); transition: transform 6s ease; }
.bgv-on:hover .bgv-media img { transform: scale(1.06); }
.bgv-media iframe { position: absolute; top: 50%; left: 50%; border: 0; transform: translate(-50%, -50%) scale(1.2); opacity: 0; transition: opacity 0.7s ease; }
.bgv-on.bgv-moving .bgv-media iframe { opacity: 1; }
.bgv-on > .bgv-shade { position: absolute; inset: 0; z-index: -1; pointer-events: none; background: linear-gradient(90deg, rgba(8,8,8,0.74) 0%, rgba(8,8,8,0.5) 55%, rgba(8,8,8,0.22) 100%); transition: opacity 0.7s ease; }
.bgv-on.bgv-moving > .bgv-shade { opacity: 0.8; }
.bgv-on :is(h1, h2, h3, p, a, label, span, b):not(.stats-box *, .signup-box *, .bgv-credit) { color: #FFFFFF !important; }
.bgv-on > .bgv-credit { position: absolute; right: 14px; bottom: 10px; z-index: 1; max-width: calc(100% - 28px); font-size: 11px; color: rgba(255,255,255,0.72) !important; text-decoration: none; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bgv-on > .bgv-credit:hover { color: #FFFFFF !important; text-decoration: underline; }
.bgv-on > .bgv-sound { position: absolute; top: 12px; right: 14px; z-index: 1; font: 700 11px/1 inherit; color: #FFFFFF; background: rgba(0,0,0,0.45); border: 1px solid rgba(255,255,255,0.35); border-radius: 999px; padding: 6px 10px; cursor: pointer; opacity: 0; pointer-events: none; transition: opacity 0.3s ease; }
.bgv-on.bgv-moving.bgv-muted > .bgv-sound { opacity: 1; pointer-events: auto; }
@media (max-width: 640px) { .bgv-on { padding: 24px 18px 36px !important; border-radius: 18px; } }`;

  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function shuffle(a) {
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }

  // Credit line: the video's title, with the artist's name if it lacks it.
  function label(d) {
    const t = d.title || "";
    return t.toLowerCase().includes(String(d.name).toLowerCase()) ? t : `${d.name}: ${t}`;
  }

  let styled = false;
  function style() {
    if (styled) return;
    styled = true;
    const st = document.createElement("style");
    st.textContent = CSS;
    document.head.appendChild(st);
  }

  // d = {id, title, name}: one video for this section.
  function mount(el, d) {
    style();
    const media = document.createElement("div");
    media.className = "bgv-media";
    const img = document.createElement("img");
    img.alt = "";
    // Biggest thumbnail first; YouTube 404s the sizes a video doesn't have.
    // (Phones get the smaller photo, to save their data.)
    const sizes = window.innerWidth < 700 ? ["hqdefault"] : ["maxresdefault", "sddefault", "hqdefault"];
    let k = 0;
    img.src = `https://i.ytimg.com/vi/${d.id}/${sizes[k]}.jpg`;
    img.onerror = () => { if (++k < sizes.length) img.src = `https://i.ytimg.com/vi/${d.id}/${sizes[k]}.jpg`; };
    media.appendChild(img);
    const shade = document.createElement("div");
    shade.className = "bgv-shade";
    const credit = document.createElement("a");
    credit.className = "bgv-credit";
    credit.href = `https://www.youtube.com/watch?v=${d.id}`;
    credit.target = "_blank";
    credit.rel = "noopener";
    credit.innerHTML = `▶ ${esc(label(d))} on YouTube`;
    el.prepend(shade);
    el.prepend(media);
    el.appendChild(credit);
    el.classList.add("bgv-on");
    if (still) return;

    let frame = null, timer = null, on = false;
    const send = (func, args) => frame && frame.contentWindow &&
      frame.contentWindow.postMessage(JSON.stringify({ event: "command", func, args: args || [] }), "*");

    // Sound needs a click or tap somewhere on the page first (browser rule).
    const clicked = () => !!(navigator.userActivation && navigator.userActivation.hasBeenActive);
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "bgv-sound";
    btn.textContent = matchMedia("(hover: none)").matches ? "🔊 Tap for sound" : "🔊 Click for sound";
    el.appendChild(btn);
    function sound() {
      if (!on || !clicked()) { el.classList.add("bgv-muted"); return; }
      send("unMute");
      send("setVolume", [70]);
      el.classList.remove("bgv-muted");
      window.dispatchEvent(new CustomEvent("qd:sound-start", { detail: { from: "bg-video" } }));
    }
    btn.addEventListener("click", (e) => { e.stopPropagation(); sound(); });
    // Another sound on the page (record player, etc.) stops this one.
    window.addEventListener("qd:sound-start", (e) => { if (!e.detail || e.detail.from !== "bg-video") stop(); });
    window.addEventListener("qd:stop-sounds", stop);

    // Cover the section with the 16:9 video, cropping the overflow.
    function fit() {
      if (!frame) return;
      const w = el.clientWidth, h = el.clientHeight;
      frame.style.width = Math.max(w, (h * 16) / 9) + "px";
      frame.style.height = Math.max(h, (w * 9) / 16) + "px";
    }

    function start() {
      if (on) return;
      on = true;
      if (!frame) {
        frame = document.createElement("iframe");
        frame.src = `https://www.youtube-nocookie.com/embed/${d.id}?autoplay=1&mute=1&controls=0&loop=1&playlist=${d.id}&playsinline=1&rel=0&disablekb=1&iv_load_policy=3&enablejsapi=1&start=20`;
        frame.allow = "autoplay; encrypted-media";
        frame.tabIndex = -1;
        frame.setAttribute("aria-hidden", "true");
        frame.title = "";
        fit();
        media.appendChild(frame);
        // Fade in once the player has had a moment to start.
        frame.addEventListener("load", () => { timer = setTimeout(() => { if (on) { el.classList.add("bgv-moving"); sound(); } }, 900); });
      } else {
        send("playVideo");
        timer = setTimeout(() => { if (on) { el.classList.add("bgv-moving"); sound(); } }, 250);
      }
    }
    function stop() {
      if (!on) return;
      on = false;
      clearTimeout(timer);
      el.classList.remove("bgv-moving");
      send("pauseVideo");
      send("mute");
    }

    window.addEventListener("resize", fit);
    const hover = window.matchMedia && matchMedia("(hover: hover)").matches;
    if (hover) {
      el.addEventListener("mouseenter", start);
      el.addEventListener("mouseleave", stop);
      // A click on the background while it plays turns the sound on.
      el.addEventListener("click", (e) => {
        if (!e.target.closest("a, button, input, select, label, textarea")) sound();
      });
    } else {
      // Phones: tap the background (not a link, button or field) to play / stop.
      el.addEventListener("click", (e) => {
        if (e.target.closest("a, button, input, select, label, textarea")) return;
        if (on) stop(); else start();
      });
    }
  }

  // Profile tops (profile-hero.js) mount their own artist's first video.
  window.QDBgVideo = { mount };
  if (!spots.length) return;

  fetch("/api/bg-videos")
    .then((r) => (r.ok ? r.json() : {}))
    .then((d) => {
      // A random one of each artist's videos, artists shuffled.
      const all = shuffle((d.artists || []).map((a) => {
        const v = a.videos[Math.floor(Math.random() * a.videos.length)];
        return { slug: a.slug, name: a.name, id: v.id, title: v.title };
      }));
      if (!all.length) return;
      let next = 0;
      spots.forEach((el) => {
        const pin = all.find((x) => x.slug === el.dataset.bgVideo);
        mount(el, pin || all[next++ % all.length]);
      });
    })
    .catch(() => {});
})();
