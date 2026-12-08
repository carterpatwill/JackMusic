// "Your Q dollars" line on each artist profile (the data-artist-q slot under
// Listen Now / Invest). Shows whether you've put Q dollars into this artist,
// whether your picks are confirmed, and what they're worth now.
// Usage: <script src="/play.js" defer></script>
//        <script src="/profile-q.js" data-slug="kid-apollo" defer></script>
(function () {
  const slug = document.currentScript && document.currentScript.dataset.slug;
  const el = document.querySelector("[data-artist-q]");
  if (!slug || !el || !window.QDPlay) return;
  const { api, esc, money, LEVELS } = QDPlay;
  const link = (href, text) =>
    `<a href="${href}" style="color:#267D1D; font-weight:700; text-decoration:underline; text-underline-offset:3px;">${text}</a>`;
  const show = (html) => { el.innerHTML = `<b style="color:#111111">Q Dollars.</b> ${html}`; el.hidden = false; };

  async function run() {
    let state;
    try { state = await api("/api/play"); } catch (e) { return; }
    const a = state.artists.find((x) => x.slug === slug);

    if (a) {  // one of this week's artists
      const invest = `/invest.html?artist=${encodeURIComponent(slug)}`;
      if (!state.user) {
        show(`Back ${esc(a.name)} with Q dollars this week. ${link(`/portfolio.html?next=${encodeURIComponent(invest)}`, "Log in or sign up →")}`);
      } else if (!a.stake) {
        show(state.locked || state.confirmed
          ? `You didn't put Q dollars into ${esc(a.name)} this week. ${link("/portfolio.html", "Your portfolio →")}`
          : `You haven't put Q dollars into ${esc(a.name)} yet. You have ${money(state.left)} left. ${link(invest, "Invest →")}`);
      } else {
        const status = state.locked
          ? `Locked. Worth ${money(a.value)} now.`
          : state.confirmed
            ? (a.change_pct != null ? `Confirmed. Worth ${money(a.value)} now.` : "Confirmed. Its first change shows with the next stats update, within about 4 hours.")
            : "Saved, not confirmed yet.";
        const next = !state.locked && !state.confirmed ? link(invest, "Change or confirm →") : link("/portfolio.html", "Your portfolio →");
        show(`You put <b style="color:#111111">${money(a.stake)}</b> into ${esc(a.name)} (${esc(LEVELS[a.stake] || "")} level). ${status} ${next}`);
      }
      return;
    }

    // A past week's artist: show what your old pick is worth now.
    if (!state.user) return;
    let pf;
    try { pf = await api("/api/portfolio"); } catch (e) { return; }
    let name = null;
    try { name = (await api(`/api/artist/${encodeURIComponent(slug)}`)).name; } catch (e) { return; }
    for (const w of pf.weeks) {
      const s = w.stakes.find((x) => x.name === name);
      if (s) {
        show(`You put <b style="color:#111111">${money(s.amount)}</b> into ${esc(name)} (week of ${esc(window.QDPlay && QDPlay.dropLabel ? QDPlay.dropLabel(w.week_of) : w.week_of)}). Worth ${money(s.value)} now. ${link("/portfolio.html", "Your portfolio →")}`);
        return;
      }
    }
  }

  run();
})();
