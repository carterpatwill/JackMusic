// Q Dollars page: menu account link, the market board
// and the top of the leaderboard. Uses the helpers in play.js.
(function () {
  if (!window.QDPlay) return;
  const { api, esc, money, signedMoney, pct, lockDay } = QDPlay;

  function cls(x) { return x > 0.004 ? "up" : x < -0.004 ? "down" : ""; }

  function ago(iso) {
    if (!iso) return "";
    const h = Math.round((Date.now() - new Date(iso).getTime()) / 3600000);
    return h < 1 ? "less than an hour ago" : h === 1 ? "1 hour ago" : h < 48 ? `${h} hours ago` : `${Math.round(h / 24)} days ago`;
  }

  // The market board: each artist as a stock that opened at $1.00Q on Tuesday
  // (ticker, price line, price, today's and the week's change), the QD Index
  // on top, and the signed-in user's own stake in each.
  function drawMarket(el, market, state) {
    const you = !!(state && state.user);
    const stakes = {};
    ((state && state.artists) || []).forEach((x) => { stakes[x.slug] = x.stake; });
    const open = !market.locked;
    const canPick = open && !(state && state.confirmed && !(state.left > 0));
    const chg = (p) => (p == null ? `<span class="mkt-chg">n/a</span>` : `<span class="mkt-chg ${QDPlay.dir(p)}">${esc(pct(p))}</span>`);
    const row = (a, isIndex) => `
      <${isIndex ? "div" : `a href="${esc(a.invest_href || "#")}"`} class="mkt-row${isIndex ? " mkt-index" : ""}${a.hot ? " is-hot" : ""}">
        <span class="mkt-sym"><b>${esc(a.name)}</b><small>${esc(a.ticker)}</small>${a.hot ? `<span class="mkt-hot" title="This week's biggest gainer">🔥 Hot</span>` : ""}</span>
        <span class="mkt-spark">${QDPlay.spark(a.series)}</span>
        <span class="mkt-price">${QDPlay.cash(a.price)}</span>
        <span class="mkt-col"><small>Today</small>${chg(a.day_pct)}</span>
        <span class="mkt-col mkt-wk"><small>Week</small>${chg(a.week_pct)}</span>
        ${isIndex ? `<span class="mkt-act"></span>` : `<span class="mkt-act">${you && stakes[a.slug] ? `<span class="mkt-mine">You ${money(stakes[a.slug])}</span>` : ""}<span class="mkt-btn">${canPick ? "Invest" : "View"}</span></span>`}
      </${isIndex ? "div" : "a"}>`;
    const status = !state ? "" : market.locked
      ? "Picks are locked. New artists and a fresh $10Q drop Tuesday afternoon."
      : state.confirmed
        ? `Your picks are confirmed and moving. Worth ${QDPlay.cash(state.value)} now.`
        : you && state.spent
          ? `Picks are open until the end of ${esc(lockDay(state))} (Pacific). Confirm yours to start growing now.`
          : `Picks are open until the end of ${esc(lockDay(state))} (Pacific).`;
    const cta = !you
      ? `<a class="textlink" href="/portfolio.html?signup=1">Sign up to make your picks →</a>`
      : market.locked || state.confirmed
        ? `<a class="textlink" href="/portfolio.html">Your portfolio →</a>`
        : `<a class="textlink" href="/portfolio.html">${state.spent ? `Change or confirm your picks (${money(state.left)} left)` : "Make your picks"} →</a>`;
    el.innerHTML = `
      <div class="mkt-head">
        <p class="play-label"><span>Artist Market</span><span class="mkt-state ${open ? "open" : ""}">${open ? "Open" : "Locked"}</span></p>
        <p class="mkt-note">Every artist opened at $1.00Q on Tuesday and moves with their real Spotify monthly listeners and streams, YouTube views and Instagram followers, boosted ${market.boost}x.${market.updated_at ? ` Updated ${ago(market.updated_at)}.` : ""}${market.backers >= 5 ? ` ${market.backers} players this week.` : ""}</p>
      </div>
      <div class="mkt">
        ${row(market.index, true)}
        ${market.artists.map((a) => row(a, false)).join("")}
      </div>
      ${status ? `<p>${status}</p>` : ""}
      <div class="links">${cta}</div>`;
  }

  function drawBoard(el, leaders) {
    const top = leaders.slice(0, 5);
    const rows = top.map((p, i) => `<tr><td>${i + 1}</td><td>${esc(p.name)}</td>
      <td class="num">${money(p.value)}</td><td class="num ${cls(p.gain)}">${signedMoney(p.gain)}</td></tr>`).join("");
    el.innerHTML = `
      <p class="play-label">Leaderboard · all time</p>
      ${top.length
        ? `<table><thead><tr><th>#</th><th>Name</th><th class="num">Worth</th><th class="num">Gain</th></tr></thead><tbody>${rows}</tbody></table>`
        : `<p>No one on the board yet. Picks this week put you on it.</p>`}
      <div class="links"><a class="textlink muted" href="/portfolio.html">Full leaderboard →</a></div>`;
  }

  // Logged out on the Q Dollars page: a blurred look at a portfolio with a
  // card on top that sends you to make an account. Decorative only.
  function drawLocked(el, state) {
    const rows = state.artists.map((a) => `<tr><td>${esc(a.name)}</td><td class="num">$2Q · follow</td><td class="num">$2Q</td></tr>`).join("");
    const next = encodeURIComponent(location.pathname);
    el.innerHTML = `
      <div class="q-locked">
        <div class="q-locked-mock" aria-hidden="true">
          <div class="play">
            <p class="play-label">Your portfolio</p>
            <div class="q-totals"><span>Q Dollars invested <b>$10Q</b></span><span>Worth now <b>$10Q</b></span></div>
            <table><thead><tr><th>Artist</th><th class="num">Your pick</th><th class="num">Worth now</th></tr></thead><tbody>${rows}</tbody></table>
            <svg viewBox="0 0 300 70" width="100%" height="70" preserveAspectRatio="none"><polyline fill="none" stroke="#267D1D" stroke-width="3" points="0,60 40,58 80,50 120,54 160,40 200,34 240,22 300,12"/></svg>
          </div>
        </div>
        <div class="q-locked-over">
          <div class="q-locked-card">
            <h3>See your portfolio</h3>
            <p>Make an account to back this week's artists and watch your picks grow.</p>
            <a class="q-locked-btn" href="/portfolio.html?signup=1&next=${next}">Create an account</a>
            <p class="pf-small">Already have one? <a class="textlink" href="/portfolio.html?next=${next}">Log in</a></p>
          </div>
        </div>
      </div>`;
  }

  async function init() {
    const weekEl = document.getElementById("q-week");
    const boardEl = document.getElementById("q-board");
    let state = null;
    try { state = await api("/api/play"); } catch (e) { /* leave defaults */ }
    if (state && state.user) {
      const nav = document.getElementById("nav-account");
      if (nav) nav.textContent = "Your portfolio";
    }
    const lockedEl = document.getElementById("q-locked");
    if (lockedEl && state && !state.user) drawLocked(lockedEl, state);
    if (weekEl) {
      try { drawMarket(weekEl, await api("/api/market"), state); }
      catch (e) { weekEl.innerHTML = `<p class="pf-small">Couldn't load the market.</p>`; }
    }
    if (boardEl) {
      try { drawBoard(boardEl, (await api("/api/leaderboard")).leaders); }
      catch (e) { boardEl.innerHTML = `<p class="pf-small">Couldn't load the leaderboard.</p>`; }
    }
  }

  init();
})();
