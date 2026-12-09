// Shows the artist's homepage blurb (from seed.py via /api/artist/{slug})
// on their full profile, in the element marked data-artist-blurb, and the
// percent change in Q dollars (their market price since the week opened, as on
// the Q Dollars board) in data-artist-trend.
// Usage: <script src="/profile-blurb.js" data-slug="arze" defer></script>
(function () {
  const slug = document.currentScript && document.currentScript.dataset.slug;
  const el = document.querySelector("[data-artist-blurb]");
  const trend = document.querySelector("[data-artist-trend]");
  if (!slug || (!el && !trend)) return;
  fetch(`/api/artist/${encodeURIComponent(slug)}`)
    .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
    .then((a) => {
      if (el && a.bio) { el.textContent = a.bio; el.hidden = false; }
      const pct = a.q_pct;
      if (trend && pct !== null && pct !== undefined) {
        const arrow = pct > 0 ? "↑" : pct < 0 ? "↓" : "→";
        trend.textContent = `${arrow} ${pct > 0 ? "+" : ""}${pct.toFixed(2)}% in Q dollars`;
        trend.title = "How much this artist's Q dollar price has moved since their week opened";
        trend.style.display = "inline-flex";
      }
    })
    .catch(() => {});
})();
