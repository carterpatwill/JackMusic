// The "← Back to artists" link at the top of each profile: when you came from
// another page of this site, it goes back there instead (Q Dollars, your
// portfolio, previous weeks, another profile...), named after that page, and
// returns you to where you were on it. Opened from outside the site or in a
// new tab, it stays "Back to artists". Needs data-back-link on the link.
(function () {
  const link = document.querySelector("[data-back-link]");
  if (!link) return;
  let from = null;
  try {
    const r = new URL(document.referrer);
    if (r.origin === location.origin && r.pathname !== location.pathname) from = r;
  } catch (e) { /* no referrer */ }
  if (!from) return;

  const NAMES = {
    "/": "artists", "/index.html": "artists",
    "/q-dollars.html": "Q Dollars",
    "/portfolio.html": "your portfolio",
    "/archive.html": "previous weeks",
    "/invest.html": "investing",
  };
  let name = NAMES[from.pathname];
  if (!name && /^\/artist-[\w-]+\.html$/.test(from.pathname)) name = "the last artist";
  if (!name) name = "the last page";

  link.href = from.pathname + from.search + from.hash;
  link.textContent = `← Back to ${name}`;
  link.addEventListener("click", (e) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
    // Back in history: same page, same spot on it.
    if (history.length > 1) { e.preventDefault(); history.back(); }
  });
})();
