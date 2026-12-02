// The Q dollar bill: a simple black-and-white cartoon play bill, one per
// artist each week: their name (all in the same font, Kid Apollo's Vintage2),
// a big Q in the middle, "In Independents We Trust", and Q$1 in the corner.
// The bill's outline and Q wobble a little so it looks hand drawn; the
// lettering stays clean. Play money: no cash value. (Placeholder until
// hand-made bills.)
//
//   QDBill.svg(artist, i)   -> SVG markup        artist: { slug, name }
//   QDBill.mountWeek(el)    -> this week's 5 bills in a stack that spins itself
(function () {
  const INK = "#151515", PAPER = "#FFFFFF";
  const NAME_FONT = "'Vintage2', 'Archivo Black', sans-serif";
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function svg(a, i) {
    const id = `qb-${a.slug}-${i}`;
    // Same font for every name; long names get a little smaller, not squished.
    const size = Math.min(36, Math.floor(520 / Math.max(a.name.length, 8)));
    return `
<svg class="qbill" viewBox="0 0 600 270" role="img" aria-label="Q dollar bill: ${esc(a.name)}" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <!-- hand-drawn wobble on the outline and the Q -->
    <filter id="${id}-wobble" x="-5%" y="-5%" width="110%" height="110%">
      <feTurbulence type="fractalNoise" baseFrequency="0.018" numOctaves="2" seed="${i + 3}" result="noise"/>
      <feDisplacementMap in="SourceGraphic" in2="noise" scale="7" xChannelSelector="R" yChannelSelector="G"/>
    </filter>
  </defs>
  <g filter="url(#${id}-wobble)">
    <rect x="10" y="10" width="580" height="250" rx="26" fill="${PAPER}" stroke="${INK}" stroke-width="6"/>
    <circle cx="300" cy="146" r="62" fill="${INK}"/>
  </g>
  <text x="300" y="180" text-anchor="middle" font-family="'Archivo Black', sans-serif" font-size="94" fill="${PAPER}">Q</text>
  <text x="300" y="68" text-anchor="middle" font-family="${NAME_FONT}" font-size="${size}" fill="${INK}">${esc(a.name)}</text>
  <text x="300" y="238" text-anchor="middle" font-family="'Archivo Black', sans-serif" font-size="15" letter-spacing="1" fill="${INK}">IN INDEPENDENTS WE TRUST</text>
  <text x="560" y="58" text-anchor="end" font-family="'Archivo Black', sans-serif" font-size="26" fill="${INK}">Q$1</text>
</svg>`;
  }

  // This week's 5 bills in a stack. It spins itself every few seconds, and
  // you can drive it: the arrow buttons, clicking a bill behind the front one,
  // swiping, or the arrow keys. After you move it, the auto-spin waits a bit.
  // Clicking the front bill opens that artist's Invest page.
  function mountWeek(el) {
    fetch("/api/artists")
      .then((r) => r.json())
      .then((d) => {
        const artists = d.artists || [];
        if (!artists.length) return;
        el.innerHTML = artists.map((a, i) =>
          `<a class="qbill-link" data-pos="${i}" href="${esc(a.invest_href || "#")}" aria-label="${esc(a.name)} Q dollar">${svg(a, i)}</a>`
        ).join("");
        el.classList.add("qbills-deck");
        el.tabIndex = 0;
        el.setAttribute("aria-label", "This week's Q dollar bills. Use the arrows to flip through.");
        const controls = document.createElement("div");
        controls.className = "qbills-controls";
        controls.innerHTML = `<button type="button" data-step="-1" aria-label="Previous bill">←</button><button type="button" data-step="1" aria-label="Next bill">→</button>`;
        el.after(controls);

        const links = [...el.querySelectorAll(".qbill-link")];
        const n = links.length;
        // step +1: front goes to the back, the next one comes forward.
        function step(k) {
          links.forEach((l) => { l.dataset.pos = String(((Number(l.dataset.pos) - k) % n + n) % n); });
        }
        let lastManual = 0;
        function manual(k) { lastManual = Date.now(); step(k); }

        controls.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => manual(Number(b.dataset.step))));
        links.forEach((l) => l.addEventListener("click", (e) => {
          const pos = Number(l.dataset.pos);
          if (pos === 0) return;  // the front bill opens the Invest page
          e.preventDefault();
          manual(pos <= n / 2 ? pos : pos - n);  // bring the clicked bill to the front
        }));
        el.addEventListener("keydown", (e) => {
          if (e.key === "ArrowRight") { e.preventDefault(); manual(1); }
          if (e.key === "ArrowLeft") { e.preventDefault(); manual(-1); }
        });
        let x0 = null;
        el.addEventListener("pointerdown", (e) => { x0 = e.clientX; });
        el.addEventListener("pointerup", (e) => {
          if (x0 === null) return;
          const dx = e.clientX - x0;
          x0 = null;
          if (Math.abs(dx) > 40) manual(dx < 0 ? 1 : -1);
        });

        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
        let hovering = false;
        el.addEventListener("mouseenter", () => { hovering = true; });
        el.addEventListener("mouseleave", () => { hovering = false; });
        setInterval(() => {
          if (hovering || document.hidden || Date.now() - lastManual < 6000) return;
          step(1);
        }, 3200);
      })
      .catch(() => {});
  }

  window.QDBill = { svg, mountWeek };
})();
