// Counts clicks on an artist's Instagram link from the site, and unlocks the
// Q dollars stake box for logged-in players who click it (see play.js).
// Any link marked data-ig-slug="<artist slug>" counts (data-ig-from says
// where: "invest" or "profile"). On profile pages the artist's own Instagram
// links are marked automatically. A random visitor id kept in the browser
// tells repeat clicks apart. Saved by POST /api/ig-click; no Instagram call.
// Usage: <script src="/ig-click.js" defer></script>
(function () {
  let vid = "";
  try {
    vid = localStorage.getItem("qd_visitor") || "";
    if (!vid) { vid = Math.random().toString(36).slice(2) + Date.now().toString(36); localStorage.setItem("qd_visitor", vid); }
  } catch (e) { /* private mode: counted without an id */ }

  function tagProfile() {
    const hero = document.querySelector("[data-hero][data-slug]");
    if (!hero) return;
    document.querySelectorAll('a[href*="instagram.com/"]').forEach((a) => {
      if (a.dataset.igSlug || /instagram\.com\/(p|reel)\//.test(a.href)) return;
      a.dataset.igSlug = hero.dataset.slug;
      a.dataset.igFrom = "profile";
    });
  }
  tagProfile();
  window.addEventListener("load", tagProfile);

  document.addEventListener("click", (e) => {
    const a = e.target.closest && e.target.closest("a[data-ig-slug]");
    if (!a) return;
    const slug = a.dataset.igSlug;
    fetch("/api/ig-click", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slug, visitor: vid, source: a.dataset.igFrom || "" }),
      keepalive: true,
    })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (d) window.dispatchEvent(new CustomEvent("qd:ig-click", { detail: { slug, unlocked: d.unlocked || [] } })); })
      .catch(() => {});
  }, true);
})();
