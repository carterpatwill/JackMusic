// Homepage Q dollars: menu account link, the intro link, this week's board
// and the top of the leaderboard. Uses the helpers in play.js.
(function () {
  if (!window.QDPlay) return;
  const { api, esc, money, signedMoney, pct, lockDay } = QDPlay;

  function cls(x) { return x > 0.004 ? "up" : x < -0.004 ? "down" : ""; }

  function drawWeek(el, state) {
    const you = !!state.user;
    const rows = state.artists.map((a) => {
      const crowd = a.crowd_total ? `${money(a.crowd_total)} from ${a.crowd_fans}` : "none yet";
      const moved = state.locked && a.change_pct != null
        ? `<td class="num ${cls(a.change_pct)}">${esc(pct(a.change_pct))}</td>` : (state.locked ? `<td class="num pf-small">waiting</td>` : "");
      const mine = you ? `<td class="num">${a.stake ? money(a.stake) : "<span class='pf-small'>Q$0</span>"}</td>` : "";
      return `<tr><td><a href="${esc(a.invest_href || "#")}">${esc(a.name)}</a></td>${mine}<td class="num pf-small">${crowd}</td>${moved}</tr>`;
    }).join("");
    const head = `<tr><th>Artist</th>${you ? '<th class="num">You</th>' : ""}<th class="num">Everyone</th>${state.locked ? '<th class="num">Q$ change</th>' : ""}</tr>`;
    const status = state.locked
      ? "Picks are locked. New artists and a fresh Q$10 drop Monday afternoon."
      : state.confirmed
        ? `Your picks are confirmed and moving. The market never closes: new numbers come in about every 4 hours. Worth ${money(state.value)} now.`
        : `Picks are open until the end of ${esc(lockDay(state))} (Pacific).`;
    const cta = !you
      ? `<a class="textlink" href="/portfolio.html?signup=1">Sign up to make your picks →</a>`
      : state.locked || state.confirmed
        ? `<a class="textlink" href="/portfolio.html">Your portfolio →</a>`
        : `<a class="textlink" href="/portfolio.html">${state.spent ? `Change or confirm your picks (${money(state.left)} left)` : "Make your picks"} →</a>`;
    el.innerHTML = `
      <p class="play-label">This week</p>
      <table><thead>${head}</thead><tbody>${rows}</tbody></table>
      <p>${status}</p>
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
    const rows = state.artists.map((a) => `<tr><td>${esc(a.name)}</td><td class="num">Q$2 · follow</td><td class="num">Q$2</td></tr>`).join("");
    const next = encodeURIComponent(location.pathname);
    el.innerHTML = `
      <div class="q-locked">
        <div class="q-locked-mock" aria-hidden="true">
          <div class="play">
            <p class="play-label">Your portfolio</p>
            <div class="q-totals"><span>Q Dollars invested <b>Q$10</b></span><span>Worth now <b>Q$10</b></span></div>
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
      const cta = document.getElementById("q-intro-cta");
      if (cta) cta.textContent = state.locked || state.confirmed ? "See your portfolio →" : (state.spent ? "Change or confirm your picks →" : "Make your picks →");
    }
    const lockedEl = document.getElementById("q-locked");
    if (lockedEl && state && !state.user) drawLocked(lockedEl, state);
    if (weekEl) {
      if (state) drawWeek(weekEl, state);
      else weekEl.innerHTML = `<p class="pf-small">Couldn't load this week's picks.</p>`;
    }
    if (boardEl) {
      try { drawBoard(boardEl, (await api("/api/leaderboard")).leaders); }
      catch (e) { boardEl.innerHTML = `<p class="pf-small">Couldn't load the leaderboard.</p>`; }
    }
  }

  init();
})();
