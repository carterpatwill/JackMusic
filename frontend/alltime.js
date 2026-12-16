// Q Dollars page: the all-time market. Every artist ever featured, each as a
// stock that opened at $1.00Q on their own drop day, ranked by price now
// (/api/market/all-time, saved snapshots only). One chart of every line over
// time (the top 5 in color, the rest grey) and the ranked list under it,
// which is also the chart's key: hover or tap a row to pick out its line.
(function () {
  const root = document.getElementById("alltime");
  if (!root || !window.QDPlay) return;
  const { esc, cash, pct, dir } = QDPlay;
  const canvas = root.querySelector("canvas");
  const list = root.querySelector(".at-list");
  const note = root.querySelector(".at-note");
  const COLORS = ["#2F5D3A", "#D98E04", "#B0187F", "#2B6CB0", "#C2410C"];
  const GREY = "rgba(20,20,20,0.18)";
  const day = (ms) => new Date(ms).toLocaleDateString("en-US", { month: "short", day: "numeric" });
  const color = (i) => (i < COLORS.length ? COLORS[i] : GREY);

  const chartLib = new Promise((resolve, reject) => {
    if (window.Chart) return resolve(window.Chart);
    const s = document.createElement("script");
    s.src = "https://cdn.jsdelivr.net/npm/chart.js@4.4.6/dist/chart.umd.min.js";
    s.onload = () => resolve(window.Chart);
    s.onerror = reject;
    document.head.appendChild(s);
  });

  let chart = null;
  let picked = null;  // the row/line picked out, by index

  function pick(i) {
    picked = i;
    if (chart) {
      chart.data.datasets.forEach((ds, k) => {
        const on = i == null ? true : k === i;
        ds.borderColor = i == null ? color(k) : on ? (k < COLORS.length ? color(k) : "#141414") : "rgba(20,20,20,0.08)";
        ds.borderWidth = i == null ? (k < COLORS.length ? 3 : 1.5) : on ? 3.5 : 1.5;
        ds.order = on && i != null ? -1 : k;
      });
      chart.update("none");
    }
    list.querySelectorAll(".at-row").forEach((r, k) => r.classList.toggle("is-picked", k === i));
  }

  function drawList(artists) {
    list.innerHTML = artists.map((a, i) => `
      <li><a class="at-row" href="${esc(a.profile_href || "#")}" data-i="${i}">
        <span class="at-rank">${i + 1}</span>
        <span class="at-dot" style="background:${i < COLORS.length ? color(i) : "rgba(20,20,20,0.3)"}"></span>
        <span class="at-name"><b>${esc(a.name)}</b><small>Dropped ${esc(day(Date.parse(a.drop + "T12:00:00")))}${a.current ? " · this week" : ""}</small></span>
        <span class="at-price">${cash(a.price)}</span>
        <span class="at-col"><small>All time</small><span class="mkt-chg ${dir(a.pct)}">${esc(pct(a.pct))}</span></span>
        <span class="at-col at-wk"><small>Last 7 days</small><span class="mkt-chg ${dir(a.week_pct)}">${a.week_pct == null ? "n/a" : esc(pct(a.week_pct))}</span></span>
      </a></li>`).join("");
    list.querySelectorAll(".at-row").forEach((r) => {
      const i = Number(r.dataset.i);
      r.addEventListener("mouseenter", () => pick(i));
      r.addEventListener("mouseleave", () => pick(null));
      r.addEventListener("focus", () => pick(i));
      r.addEventListener("blur", () => pick(null));
    });
  }

  function drawChart(Chart, artists) {
    // The top lines are drawn last so they sit on top of the grey ones.
    chart = new Chart(canvas, {
      type: "line",
      data: {
        datasets: artists.map((a, i) => ({
          label: a.name,
          data: a.series.map(([t, p]) => ({ x: Date.parse(t), y: p })),
          borderColor: color(i),
          backgroundColor: color(i),
          borderWidth: i < COLORS.length ? 3 : 1.5,
          pointRadius: 0,
          pointHoverRadius: 5,
          order: i,
          cubicInterpolationMode: "monotone",
        })),
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "nearest", intersect: false },
        onHover: (_, els) => { if (matchMedia("(hover: hover)").matches) pick(els.length ? els[0].datasetIndex : null); },
        scales: {
          x: {
            type: "linear",
            afterBuildTicks: (axis) => {
              const ticks = [];
              const d = new Date(axis.min); d.setHours(0, 0, 0, 0);
              if (d.getTime() < axis.min) d.setDate(d.getDate() + 1);
              for (; d.getTime() <= axis.max; d.setDate(d.getDate() + 1)) ticks.push({ value: d.getTime() });
              const fit = Math.max(2, Math.floor(axis.width / 64));
              const step = Math.ceil(ticks.length / fit);
              axis.ticks = ticks.filter((_, k) => k % step === 0);
            },
            ticks: { callback: (v) => day(v), color: "#6B6B6B", maxRotation: 0 },
            grid: { display: false },
          },
          y: {
            ticks: { callback: (v) => "$" + Number(v).toFixed(2) + "Q", color: "#6B6B6B" },
            grid: { color: "rgba(20,20,20,0.08)" },
          },
        },
        plugins: {
          legend: { display: false },  // the ranked list is the key
          tooltip: {
            callbacks: {
              title: (items) => (items.length ? day(items[0].parsed.x) : ""),
              label: (c) => ` ${c.dataset.label}: ${cash(c.raw.y)} (${pct((c.raw.y - 1) * 100)})`,
            },
          },
        },
      },
    });
    if (picked != null) pick(picked);
  }

  Promise.all([fetch("/api/market/all-time").then((r) => r.json()), chartLib.catch(() => null)])
    .then(([d, Chart]) => {
      const artists = (d.artists || []).filter((a) => a.series && a.series.length);
      if (!artists.length) { root.hidden = true; return; }
      note.textContent = `All ${artists.length} artists we've featured. Each one opened at $1.00Q on their drop day and has moved with their real growth since (Spotify listeners and streams from the week of Dec 15 on, plus YouTube views and Instagram followers), boosted ${d.boost}x.`;
      drawList(artists);
      if (Chart) drawChart(Chart, artists);
      else canvas.parentElement.hidden = true;
    })
    .catch(() => { root.hidden = true; });
})();
