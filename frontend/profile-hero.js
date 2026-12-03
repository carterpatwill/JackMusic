// A video behind the profile's top section (tag, name, bio, links). First
// choice: the artist's YouTube music video (seed.py BG_VIDEOS, else a recent
// one), shown by bg-video.js as a still photo that plays, with sound, on
// hover. Without one: their Instagram reel playing silently, from the saved
// Instagram profile (/api/artist/<slug>/hero-reel). No API calls either way.
// If neither loads, the top section keeps its normal look.
(function () {
  const hero = document.querySelector("[data-hero]");
  if (!hero) return;
  const CSS = `
[data-hero].has-video { position: relative; isolation: isolate; padding: 32px; border-radius: 24px; overflow: hidden; background: #0E0E0E; margin-left: -32px; margin-right: -32px; }
[data-hero] .hero-video { position: absolute; inset: 0; z-index: -2; width: 100%; height: 100%; object-fit: cover; opacity: 0; transition: opacity 1s ease; }
[data-hero].playing .hero-video { opacity: 1; }
[data-hero] .hero-shade { position: absolute; inset: 0; z-index: -1; background: linear-gradient(90deg, rgba(8,8,8,0.86) 0%, rgba(8,8,8,0.62) 55%, rgba(8,8,8,0.35) 100%); pointer-events: none; }
[data-hero].has-video h1, [data-hero].has-video h1 a,
[data-hero].has-video p, [data-hero].has-video p b,
[data-hero].has-video a { color: #FFFFFF !important; }
[data-hero].has-video [data-artist-q] a { color: #7BE36F !important; }
[data-hero].has-video span[style*="text-transform: uppercase"] { color: #FFFFFF !important; background: rgba(255,255,255,0.18) !important; }
[data-hero] .hero-credit { position: absolute; right: 14px; bottom: 10px; z-index: 1; font-size: 11px; color: rgba(255,255,255,0.7) !important; text-decoration: none !important; }
@media (max-width: 640px) { [data-hero].has-video { padding: 22px 18px; margin-left: -12px; margin-right: -12px; border-radius: 18px; } }
@media (prefers-reduced-motion: reduce) { [data-hero] .hero-video { display: none; } }`;

  const slug = hero.dataset.slug;
  fetch(`/api/bg-videos?artist=${encodeURIComponent(slug)}`)
    .then((r) => (r.ok ? r.json() : {}))
    .then((d) => {
      const a = (d.artists || [])[0];
      if (a && a.videos.length && window.QDBgVideo) {
        const st = document.createElement("style");
        st.textContent = CSS;
        document.head.appendChild(st);
        hero.classList.add("has-video");
        QDBgVideo.mount(hero, { name: a.name, id: a.videos[0].id, title: a.videos[0].title });
      } else instagram();
    })
    .catch(instagram);

  function instagram() {
  const code = (hero.dataset.reelSrc || "").match(/\/(?:p|reel)\/([^/]+)/);
  fetch(`/api/artist/${encodeURIComponent(hero.dataset.slug)}/hero-reel${code ? `?code=${encodeURIComponent(code[1])}` : ""}`)
    .then((r) => (r.ok ? r.json() : {}))
    .then((d) => {
      if (!d.video) return;
      const st = document.createElement("style");
      st.textContent = CSS;
      document.head.appendChild(st);
      const v = document.createElement("video");
      v.className = "hero-video";
      v.src = d.video;
      if (d.thumb) v.poster = d.thumb;
      v.muted = true; v.loop = true; v.autoplay = true; v.playsInline = true;
      v.setAttribute("aria-hidden", "true");
      const shade = document.createElement("div");
      shade.className = "hero-shade";
      hero.prepend(shade);
      hero.prepend(v);
      hero.classList.add("has-video");
      if (d.url) {
        const credit = document.createElement("a");
        credit.className = "hero-credit";
        credit.href = d.url;
        credit.target = "_blank";
        credit.rel = "noopener";
        credit.textContent = d.username ? `▶ @${d.username} on Instagram` : "▶ on Instagram";
        hero.appendChild(credit);
      }
      v.addEventListener("playing", () => hero.classList.add("playing"));
      // Expired or blocked link: back to the normal look.
      v.addEventListener("error", () => { v.remove(); shade.remove(); hero.classList.remove("has-video"); });
      v.play().catch(() => {});
    })
    .catch(() => {});
  }
})();
