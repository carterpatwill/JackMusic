// Play-money investing: shared helpers + the block on each Invest page.
// Q dollars have no cash value. Rules live in backend/play.py.
(function () {
  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
    ));
  }

  async function api(path, opts) {
    const o = Object.assign({ credentials: "same-origin" }, opts || {});
    if (o.json !== undefined) {
      o.headers = { "Content-Type": "application/json" };
      o.body = JSON.stringify(o.json);
      delete o.json;
    }
    const r = await fetch(path, o);
    let data = null;
    try { data = await r.json(); } catch (e) { /* empty body */ }
    if (!r.ok) {
      const d = data && data.detail;
      throw new Error(typeof d === "string" ? d : "Something went wrong. Please try again.");
    }
    return data;
  }

  function money(x) {
    const n = Number(x) || 0;
    return "$" + (Math.abs(n - Math.round(n)) < 0.005 ? String(Math.round(n)) : n.toFixed(2)) + "Q";
  }

  // Market prices and holdings always show cents: "$1.03Q", "$2.13Q".
  function cash(x) {
    return "$" + (Number(x) || 0).toFixed(2) + "Q";
  }

  function signedCash(x) {
    const n = Number(x) || 0;
    return (n >= 0.005 ? "+" : n <= -0.005 ? "-" : "") + cash(Math.abs(n));
  }

  // "up" / "down" / "" for coloring a change.
  function dir(x) { return x > 0.004 ? "up" : x < -0.004 ? "down" : ""; }

  // A small price line: [[iso, price], ...] -> inline SVG. Green when it
  // ends above where it started, red below; dotted line at the start.
  function spark(series, w = 112, h = 34) {
    const ys = (series || []).map((p) => p[1]);
    if (ys.length < 2) return `<svg class="spark" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true"><line x1="0" x2="${w}" y1="${h / 2}" y2="${h / 2}" class="spark-base"/></svg>`;
    const base = ys[0], lo = Math.min(...ys, base), hi = Math.max(...ys, base);
    const span = hi - lo || 1, pad = 3;
    const y = (v) => (pad + (hi - v) / span * (h - 2 * pad)).toFixed(1);
    const x = (i) => (i / (ys.length - 1) * w).toFixed(1);
    const pts = ys.map((v, i) => `${x(i)},${y(v)}`).join(" ");
    const d = dir(ys[ys.length - 1] - base) || "flat";
    return `<svg class="spark ${d}" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true">
      <line x1="0" x2="${w}" y1="${y(base)}" y2="${y(base)}" class="spark-base"/>
      <polyline points="${pts}" fill="none"/></svg>`;
  }

  function signedMoney(x) {
    const n = Number(x) || 0;
    return (n > 0.004 ? "+" : n < -0.004 ? "-" : "") + money(Math.abs(n));
  }

  function pct(p) {
    if (p == null) return "";
    return (p > 0 ? "+" : "") + p.toFixed(p !== 0 && Math.abs(p) < 1 ? 2 : 1) + "%";
  }

  // Chart labels like "Dec 2, 4 PM" (the market never closes, so points
  // come in through the day, about every 4 hours).
  function whenLabel(iso) {
    return new Date(iso).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", timeZone: "America/Los_Angeles" });
  }

  // "Dec 8, 2026": the Tuesday a week dropped. Weeks up to 2026-12-07 are
  // stored under their Monday, so it's the Tuesday on or after the key
  // (same as db.drop_date). Show this, never the raw week_of.
  function dropLabel(weekOf) {
    const t = new Date(String(weekOf) + "T12:00:00Z");
    if (isNaN(t)) return String(weekOf ?? "");
    t.setUTCDate(t.getUTCDate() + ((9 - t.getUTCDay()) % 7));
    return t.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
  }

  // "Monday, Dec 14": the last day picks can change.
  function lockDay(state) {
    const d = new Date(new Date(state.lock_at).getTime() - 60000);
    return d.toLocaleDateString("en-US", { weekday: "long", month: "short", day: "numeric", timeZone: "America/Los_Angeles" });
  }

  // "YouTube views +2.2%, Instagram followers +1.0%. Average +1.6%, boosted 20x = +32%."
  function growthLine(a, state) {
    const parts = [];
    if (a.listeners_pct != null) parts.push(`Spotify monthly listeners ${pct(a.listeners_pct)}`);
    if (a.streams_pct != null) parts.push(`Spotify streams ${pct(a.streams_pct)}`);
    if (a.youtube_pct != null) parts.push(`YouTube views ${pct(a.youtube_pct)}`);
    if (a.instagram_pct != null) parts.push(`Instagram followers ${pct(a.instagram_pct)}`);
    const avg = parts.length > 1 ? `Average ${pct(a.growth_pct)}, boosted` : "Boosted";
    return `${parts.join(", ")} since your picks started. ${avg} ${state.boost}x = ${pct(a.change_pct)}.`;
  }

  // "You put $2Q into Kid Apollo. Worth $2.01Q now (+0.50%)." Short on purpose.
  function stakeLine(a) {
    if (!a.stake) return `You didn't put Q dollars into ${esc(a.name)} this week.`;
    return `You put <b>${money(a.stake)}</b> into ${esc(a.name)}. ` + (a.growth_pct != null
      ? `Worth <b>${money(a.value)}</b> now (${esc(pct(a.change_pct))}).`
      : `Its first change shows within about 4 hours.`);
  }

  function crowdLine(a, locked) {
    if (!a.crowd_total) return locked ? "No one put Q dollars in this week." : "No one has put Q dollars in yet. You could be first.";
    return `${money(a.crowd_total)} from ${a.crowd_fans} ${a.crowd_fans === 1 ? "fan" : "fans"} so far this week.`;
  }

  function stakesOf(state) {
    const out = {};
    state.artists.forEach((x) => { out[x.slug] = x.stake; });
    return out;
  }

  async function indexFund(state) {
    const has = state.artists.some((x) => x.stake > 0);
    if (has && !confirm(`Replace your current picks with $${state.index_fund_each}Q in each of this week's artists?`)) return null;
    const stakes = {};
    state.artists.forEach((x) => { stakes[x.slug] = state.index_fund_each; });
    return api("/api/play", { method: "POST", json: { stakes } });
  }

  // Lock in this week's picks early. Asks first; returns the new state or null.
  async function confirmPicks(state) {
    const left = state.left ? ` You still have ${money(state.left)} left, and unspent Q dollars don't carry over.` : "";
    const ok = confirm(`Confirm your picks for this week? You won't be able to change them after this. They start growing right away, with new numbers about every 4 hours.${left}`);
    if (!ok) return null;
    return api("/api/play/confirm", { method: "POST" });
  }

  // "Q Dollars invested $7Q   Q Dollars left to invest $3Q" (or worth now, once locked).
  function qTotals(state) {
    const second = state.locked || (state.confirmed && !state.left)
      ? `<span>Worth now <b>${money(state.value)}</b></span>`
      : `<span>Q Dollars left to invest <b>${money(state.left)}</b></span>`;
    return `<div class="q-totals"><span>Q Dollars invested <b>${money(state.spent)}</b></span>${second}</div>`;
  }

  // One line listing the user's picks, e.g. "Kid Apollo $5Q, Lost Coop $3Q".
  function picksLine(state) {
    return state.artists.filter((x) => x.stake).map((x) => `${x.name} ${money(x.stake)}`).join(", ");
  }

  // Each Q$ level matches one of the five real ways to back an artist
  // (the cards on the Invest page, data-q="1" to "5").
  const LEVELS = { 1: "add their music", 2: "follow", 3: "share", 4: "buy merch", 5: "get a ticket" };

  // The Q dollars block on /invest.html?artist=<slug>, plus the "Back with
  // Q$N" links inside the five cards below it.
  async function renderInvestBlock(el, slug) {
    let state;
    try { state = await api("/api/play"); } catch (e) { el.remove(); return; }
    const cards = () => document.querySelectorAll(".option[data-q]");
    const unlocked = () => new Set(state.ig_unlocked || []);
    // A click on an artist's Instagram link (ig-click.js) unlocks them here.
    window.addEventListener("qd:ig-click", (e) => {
      if (!state || !state.user) return;
      state.ig_unlocked = e.detail && e.detail.unlocked && e.detail.unlocked.length
        ? e.detail.unlocked : [...unlocked(), e.detail.slug];
      draw();
      const m = el.querySelector("#play-msg");
      if (m) m.textContent = "Unlocked. Pick a level below.";
    });
    const draw = () => {
      const a = state.artists.find((x) => x.slug === slug);
      if (!a) { el.remove(); return; }
      const here = encodeURIComponent(location.pathname + location.search);
      const rules = `$${state.budget}Q a week to spread across this week's five artists, up to $${state.max_per_artist}Q each. Each level below matches a real way to back them, from $1Q (add their music) to $5Q (get a ticket). Confirm your picks and they start growing right away; the market never closes, with new numbers about every 4 hours. Unconfirmed picks lock at the end of ${lockDay(state)}. Each pick grows or shrinks with the artist's Spotify monthly listeners and streams, YouTube views and Instagram followers, averaged and boosted ${state.boost}x.`;
      let body;
      if (!state.user) {
        body = `
          <h3>Back ${esc(a.name)} with Q dollars</h3>
          <p>${esc(rules)}</p>
          <p>${esc(crowdLine(a))}</p>
          <div class="links">
            <a class="textlink" href="/portfolio.html?next=${here}">Log in or sign up to play →</a>
            ${numbersLink(a)}
          </div>`;
      } else if (state.locked) {
        body = `
          <h3>This week's picks are locked</h3>
          <p>${stakeLine(a)}</p>
          ${a.stake ? `<div data-pick-trend></div>` : ""}
          <p>New artists and a fresh $${state.budget}Q drop Tuesday afternoon.</p>
          <div class="links"><a class="textlink" href="/portfolio.html">Your portfolio →</a></div>`;
      } else if (state.confirmed && !(state.left > 0 && !a.stake)) {
        body = `
          <h3>Your picks are confirmed</h3>
          ${qTotals(state)}
          <p>${stakeLine(a)}</p>
          ${state.left > 0 ? `<p>You still have <b>${money(state.left)}</b> to put into artists you haven't picked yet.</p>` : ""}
          ${a.stake ? `<div data-pick-trend></div>` : ""}
          <div class="links"><a class="textlink" href="/portfolio.html">Your portfolio →</a></div>`;
      } else {
        const now = a.stake
          ? `You've put <b>${money(a.stake)}</b> into ${esc(a.name)}.`
          : `Listen first, then pick a level below to back ${esc(a.name)}.`;
        // The Instagram gate: following (clicking through to) the artist
        // unlocks their stake box; the featured artist also unlocks the index fund.
        const open = unlocked().has(slug);
        const feat = state.artists.find((x) => x.featured);
        const idxOpen = !!feat && unlocked().has(feat.slug);
        const igLink = (x, label) => `<a class="gate-btn" href="${esc(x.instagram_url)}" target="_blank" rel="noopener" data-ig-slug="${esc(x.slug)}" data-ig-from="invest">${esc(label)}</a>`;
        const gate = open ? "" : (a.instagram_url
          ? `<div class="q-gate">${igLink(a, `Follow ${a.name} on Instagram to unlock →`)}<p class="gate-note">It opens their Instagram in a new tab and unlocks your Q dollars here right away.</p></div>`
          : "");
        const indexBtn = idxOpen
          ? `<button type="button" class="textlink" id="play-index">Index fund: $${state.index_fund_each}Q in all five</button>`
          : `<span class="pf-small">Index fund ($${state.index_fund_each}Q in all five): ${feat && feat.slug !== slug && feat.instagram_url ? `follow <a class="textlink" href="${esc(feat.instagram_url)}" target="_blank" rel="noopener" data-ig-slug="${esc(feat.slug)}" data-ig-from="invest">${esc(feat.name)} on Instagram</a> to unlock it.` : feat ? `unlocks when you follow ${esc(feat.name)} on Instagram.` : "locked."}</span>`;
        body = `
          <h3>${state.confirmed ? `Put your leftover Q dollars into ${esc(a.name)}` : `Back ${esc(a.name)} with Q dollars`}</h3>
          <p>${esc(rules)}</p>
          ${state.confirmed ? `<p>Your confirmed picks stay as they are. Anything you add now starts growing right away.</p>` : ""}
          ${qTotals(state)}
          <p>${now}</p>
          ${gate}
          <div class="links">
            ${state.spent && !state.confirmed ? `<button type="button" class="textlink confirm-link" id="play-confirm">Confirm my picks</button>` : ""}
            ${state.confirmed ? "" : indexBtn}
            ${a.stake ? `<button type="button" class="textlink muted" data-amt="0">Take it out</button>` : ""}
            ${numbersLink(a)}
            <a class="textlink muted" href="/portfolio.html">Your portfolio →</a>
          </div>`;
      }
      el.innerHTML = `<p class="play-label"><span>Q Dollars</span><span class="play-note">Free game · not real money</span></p>${body}<p class="play-msg" id="play-msg"></p>`;

      // The five cards: highlight the current level, offer the others.
      const room = a.stake + state.left;
      cards().forEach((card) => {
        const n = Number(card.dataset.q);
        const slot = card.querySelector(".q-slot");
        const picked = a.stake === n;
        card.classList.toggle("q-picked", picked);
        if (!slot) return;
        const addMore = state.confirmed && !a.stake && state.left > 0;
        if (!state.user || ((state.locked || (state.confirmed && !addMore)) && !picked)) { slot.innerHTML = ""; return; }
        if (picked) slot.innerHTML = `<span class="q-on">Your pick: ${money(n)}</span>`;
        else if (!unlocked().has(slug) && !state.locked) slot.innerHTML = `<span class="pf-small">Locked: follow ${esc(a.name)} on Instagram above to unlock.</span>`;
        else if (n > room) slot.innerHTML = `<span class="pf-small">Needs ${money(n)}. You have ${money(room)} left for ${esc(a.name)}.</span>`;
        else slot.innerHTML = `<button type="button" class="textlink" data-amt="${n}">Back with ${money(n)}</button>`;
      });

      const msg = el.querySelector("#play-msg");
      const run = async (fn, ok) => {
        msg.className = "play-msg"; msg.textContent = "Saving…";
        try {
          const next = await fn();
          if (next) { state = next; draw(); el.querySelector("#play-msg").textContent = ok; } else msg.textContent = "";
        } catch (e) { msg.className = "play-msg err"; msg.textContent = e.message; }
      };
      const pick = (amt) => {
        const stakes = stakesOf(state);
        stakes[slug] = amt;
        run(() => api("/api/play", { method: "POST", json: { stakes } }),
          amt ? `Saved: ${money(amt)} in ${a.name}.` : `Took your Q dollars out of ${a.name}.`);
      };
      el.querySelectorAll("[data-amt]").forEach((b) => b.addEventListener("click", () => pick(Number(b.dataset.amt))));
      cards().forEach((card) => card.querySelectorAll(".q-slot [data-amt]").forEach((b) => b.addEventListener("click", () => {
        pick(Number(b.dataset.amt));
        el.scrollIntoView({ behavior: "smooth", block: "nearest" });
      })));
      const idx = el.querySelector("#play-index");
      if (idx) idx.addEventListener("click", () => run(() => indexFund(state), `Index fund set: $${state.index_fund_each}Q in each artist.`));
      const conf = el.querySelector("#play-confirm");
      if (conf) conf.addEventListener("click", () => run(() => confirmPicks(state), "Picks confirmed and locked for this week."));
      const trend = el.querySelector("[data-pick-trend]");
      if (trend) drawPickTrend(trend, slug, a.name);
    };
    draw();
  }

  // "See their numbers →": the artist's stats, one click away, for anyone
  // who wants data before picking. The page itself leads with the music.
  function numbersLink(a) {
    if (!a.profile_href) return "";
    return `<a class="textlink muted" href="${esc(a.profile_href)}#the-numbers">See their numbers →</a>`;
  }

  function loadChart() {
    return new Promise((resolve, reject) => {
      if (window.Chart) return resolve(window.Chart);
      const s = document.createElement("script");
      s.src = "https://cdn.jsdelivr.net/npm/chart.js@4.4.6/dist/chart.umd.min.js";
      s.onload = () => resolve(window.Chart);
      s.onerror = reject;
      document.head.appendChild(s);
    });
  }

  // "Your pick since you invested": this one pick's Q$ value, a point a day
  // from when it started (confirm or the weekly lock).
  async function drawPickTrend(el, slug, name) {
    let h;
    try { h = await api(`/api/portfolio/history?artist=${encodeURIComponent(slug)}`); } catch (e) { return; }
    const head = `<p class="play-label" style="margin-top:8px;">Your pick since you invested</p>`;
    if (!h.points || h.points.length < 2) {
      el.innerHTML = `${head}<p class="pf-small">Your ${esc(name)} line starts here. A new point comes in with every stats update, about every 4 hours, around the clock.</p>`;
      return;
    }
    el.innerHTML = `${head}<div style="position:relative; height:180px;"><canvas aria-label="Your Q dollars in ${esc(name)} since you invested"></canvas></div>`;
    let Chart;
    try { Chart = await loadChart(); } catch (e) { return; }
    const labels = h.points.map((p) => whenLabel(p.at));
    new Chart(el.querySelector("canvas"), {
      type: "line",
      data: {
        labels,
        datasets: [
          { label: "Worth", data: h.points.map((p) => p.value), borderColor: "#267D1D", backgroundColor: "#267D1D", tension: 0.25, pointRadius: 2 },
          { label: "Put in", data: h.points.map((p) => p.put_in), borderColor: "#9A9A9A", borderDash: [5, 4], pointRadius: 0 },
        ],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${money(c.parsed.y)}` } } },
        scales: { y: { ticks: { callback: (v) => money(v) } }, x: { grid: { display: false }, ticks: { maxTicksLimit: 7 } } },
      },
    });
  }

  window.QDPlay = { api, esc, money, dropLabel, signedMoney, cash, signedCash, dir, spark, pct, lockDay, crowdLine, growthLine, stakesOf, indexFund, confirmPicks, picksLine, qTotals, whenLabel, renderInvestBlock, LEVELS };
})();
