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
        ? `Your picks are confirmed and grow each day at midnight (Pacific). Worth ${money(state.value)} now.`
        : `Picks are open until the end of ${esc(lockDay(state))} (Pacific).`;
    const cta = !you
      ? `<a class="textlink" href="/portfolio.html">Sign up to make your picks →</a>`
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
