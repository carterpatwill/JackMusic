// The record player on artist profiles (in place of the flat Spotify box).
// Drag a song onto the turntable (or tap it): its cover lands on the vinyl,
// the record spins, the tonearm drops and the 30-second preview plays. Tap
// the record to pause. Songs come from /api/artist/<slug>/tracks (saved
// iTunes data; no API calls). Artists with fewer than 3 songs keep the
// Spotify box.
// Usage: <div data-spotify-flat ...>(Spotify iframe)</div>
//        <script src="/record.js" data-slug="kid-apollo" defer></script>
(function () {
  const slug = document.currentScript && document.currentScript.dataset.slug;
  const box = document.querySelector("[data-spotify-flat]");
  if (!slug || !box) return;
  // Phones and tablets (no mouse): tapping is the way, so say that.
  const TOUCH = !!(window.matchMedia && matchMedia("(hover: none), (pointer: coarse)").matches);

  const CSS = `
.rp { display: flex; gap: 18px; align-items: center; padding: 16px; background: #141414; border-radius: 14px; color: #FFFFFF; }
.rp-deck { position: relative; flex: 0 0 auto; width: 190px; height: 170px; border-radius: 14px; background: linear-gradient(160deg, #2B2B2B, #1C1C1C); box-shadow: inset 0 0 0 1px #333, 0 10px 24px rgba(0,0,0,0.35); }
.rp-deck.over { box-shadow: inset 0 0 0 3px #2EB91F, 0 10px 24px rgba(0,0,0,0.35); }
.rp-platter { position: absolute; left: 12px; top: 12px; width: 146px; height: 146px; border-radius: 50%; background: #0D0D0D; box-shadow: 0 0 0 3px #3A3A3A; }
.rp-vinyl { position: absolute; inset: 4px; border-radius: 50%; cursor: pointer;
  background: repeating-radial-gradient(circle, #111 0 2px, #1A1A1A 2px 4px); }
.rp-vinyl.spin { animation: rp-spinup 0.9s cubic-bezier(.5,0,1,1), rp-spin 1.8s linear 0.9s infinite; animation-play-state: paused; }
.rp.playing .rp-vinyl.spin { animation-play-state: running; }
.rp-platter.drop { animation: rp-drop 0.55s cubic-bezier(.2,.9,.3,1.25); }
.rp.playing .rp-platter { box-shadow: 0 0 0 3px #3A3A3A, 0 0 22px 2px rgba(46,185,31,0.45); animation: rp-glow 1.8s ease-in-out infinite; }
.rp.playing .rp-platter.drop { animation: rp-drop 0.55s cubic-bezier(.2,.9,.3,1.25), rp-glow 1.8s ease-in-out 0.55s infinite; }
.rp-label { position: absolute; left: 50%; top: 50%; width: 46%; height: 46%; transform: translate(-50%, -50%); border-radius: 50%; background: #2EB91F center / cover no-repeat; box-shadow: 0 0 0 2px #0D0D0D; }
.rp-label::after { content: ""; position: absolute; left: 50%; top: 50%; width: 9px; height: 9px; transform: translate(-50%, -50%); border-radius: 50%; background: #CFCFCF; box-shadow: 0 0 0 2px #0D0D0D; }
.rp-shine { position: absolute; inset: 0; border-radius: 50%; pointer-events: none; background: conic-gradient(from 30deg, transparent 0 12%, rgba(255,255,255,0.08) 18%, transparent 26% 62%, rgba(255,255,255,0.06) 68%, transparent 76%); }
.rp-arm { position: absolute; right: 14px; top: 14px; width: 12px; height: 12px; border-radius: 50%; background: #BDBDBD; transform-origin: 6px 6px; transform: rotate(-18deg); transition: transform 0.7s ease; z-index: 2; }
.rp-arm::after { content: ""; position: absolute; left: 4px; top: 6px; width: 4px; height: 96px; border-radius: 2px; background: #BDBDBD; }
.rp-arm::before { content: ""; position: absolute; left: -1px; top: 98px; width: 14px; height: 18px; border-radius: 3px; background: #E0E0E0; transform: rotate(10deg); }
.rp.playing .rp-arm { transform: rotate(16deg); }
.rp-side { flex: 1 1 auto; min-width: 0; }
.rp-now { font-size: 12px; color: #B8B8B8; margin: 0 0 8px; min-height: 1.3em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rp-now b { color: #FFFFFF; }
.rp-list { list-style: none; margin: 0; padding: 0 4px 0 0; max-height: 150px; overflow-y: auto; scrollbar-width: thin; }
.rp-song { display: flex; align-items: center; gap: 8px; padding: 4px 6px; border-radius: 8px; cursor: grab; font-size: 13px; color: #E6E6E6; user-select: none; }
.rp-song:hover { background: rgba(255,255,255,0.08); }
.rp-song.on { color: #2EB91F; font-weight: 700; }
.rp-song img { width: 30px; height: 30px; border-radius: 4px; flex: 0 0 auto; object-fit: cover; }
.rp-song span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rp-foot { margin-top: 8px; font-size: 11px; color: #8A8A8A; }
.rp-foot a { color: #CFCFCF; text-decoration: underline; }
@keyframes rp-spinup { from { transform: rotate(0deg); } to { transform: rotate(160deg); } }
@keyframes rp-spin { from { transform: rotate(160deg); } to { transform: rotate(520deg); } }
@keyframes rp-drop { 0% { transform: translateY(-26px) scale(1.12); opacity: 0.4; } 70% { transform: translateY(2px) scale(0.98); opacity: 1; } 100% { transform: none; } }
@keyframes rp-glow { 0%, 100% { box-shadow: 0 0 0 3px #3A3A3A, 0 0 14px 0 rgba(46,185,31,0.3); } 50% { box-shadow: 0 0 0 3px #3A3A3A, 0 0 26px 4px rgba(46,185,31,0.55); } }
@media (max-width: 560px) { .rp { flex-direction: column; align-items: stretch; } .rp-deck { align-self: center; } }
@media (prefers-reduced-motion: reduce) { .rp-vinyl.spin, .rp-platter.drop, .rp.playing .rp-platter { animation: none; } }`;

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  fetch(`/api/artist/${encodeURIComponent(slug)}/tracks`)
    .then((r) => (r.ok ? r.json() : { tracks: [] }))
    .then((d) => {
      const tracks = d.tracks || [];
      if (tracks.length < 3) return;  // keep the Spotify box
      const st = document.createElement("style");
      st.textContent = CSS;
      document.head.appendChild(st);
      const spotify = (box.querySelector("iframe") || {}).src || "";
      const spotifyArtist = spotify.replace("/embed/artist/", "/artist/").split("?")[0];
      box.style.background = "transparent";
      box.style.boxShadow = "none";
      if (parseFloat(getComputedStyle(box).marginBottom) < 28) box.style.marginBottom = "32px";
      box.innerHTML = `
        <div class="rp">
          <div class="rp-deck" aria-label="Record player: drop a song here">
            <div class="rp-platter"><div class="rp-vinyl" role="button" tabindex="0" aria-label="Play or pause"><div class="rp-shine"></div><div class="rp-label"></div></div></div>
            <div class="rp-arm" aria-hidden="true"></div>
          </div>
          <div class="rp-side">
            <p class="rp-now">${TOUCH ? "Tap a song." : "Drag a song onto the record, or tap it."}</p>
            <ol class="rp-list">
              ${tracks.map((t, i) => `<li class="rp-song" draggable="true" data-i="${i}" title="${esc(t.title)}"><img src="${esc(t.art)}" alt="" loading="lazy"><span>${esc(t.title)}</span></li>`).join("")}
            </ol>
            <div class="rp-foot">30-second previews${spotifyArtist ? ` · <a href="${esc(spotifyArtist)}" target="_blank" rel="noopener">Full songs on Spotify →</a>` : ""}</div>
          </div>
        </div>`;

      const rp = box.querySelector(".rp");
      const deck = box.querySelector(".rp-deck");
      const label = box.querySelector(".rp-label");
      const vinyl = box.querySelector(".rp-vinyl");
      const now = box.querySelector(".rp-now");
      const songs = [...box.querySelectorAll(".rp-song")];
      const audio = new Audio();
      audio.preload = "none";
      let current = -1;

      const platter = box.querySelector(".rp-platter");
      let ctx = null, startTimer = null;
      const AC = window.AudioContext || window.webkitAudioContext;
      const decoded = {};  // song index -> Promise of { fwd, rev } (start of the song, both ways)

      // Load the start of a song for the scratch (Apple's preview files allow this).
      function load(i) {
        if (!AC) return Promise.resolve(null);
        ctx = ctx || new AC();
        if (!decoded[i]) {
          decoded[i] = fetch(tracks[i].preview)
            .then((r) => r.arrayBuffer())
            .then((ab) => new Promise((ok, no) => ctx.decodeAudioData(ab, ok, no)))
            .then((buf) => {
              const sr = buf.sampleRate, n = Math.floor(sr * 0.5), first = buf.getChannelData(0);
              // Start where the music kicks in (some songs open with silence).
              let from = Math.floor(sr * 0.4);
              const limit = Math.min(first.length - n - 1, sr * 4);
              while (from < limit && Math.abs(first[from]) < 0.12) from++;
              const fwd = ctx.createBuffer(1, n, sr), rev = ctx.createBuffer(1, n, sr);
              const f = fwd.getChannelData(0), r = rev.getChannelData(0);
              for (let c = 0; c < buf.numberOfChannels; c++) {
                const d = buf.getChannelData(c);
                for (let k = 0; k < n; k++) f[k] += d[from + k] / buf.numberOfChannels;
              }
              for (let k = 0; k < n; k++) r[k] = f[n - 1 - k];
              return { fwd, rev };
            })
            .catch(() => null);
        }
        return decoded[i];
      }

      // Needle crackle: sparse pops and a little surface hiss.
      function crackle(t, len) {
        const sr = ctx.sampleRate, buf = ctx.createBuffer(1, Math.floor(sr * len), sr), d = buf.getChannelData(0);
        for (let k = 0; k < d.length; k++) {
          d[k] = (Math.random() * 2 - 1) * 0.015;
          if (Math.random() < 0.0009) d[k] = (Math.random() < 0.5 ? -1 : 1) * (0.3 + Math.random() * 0.5);
        }
        const src = ctx.createBufferSource(), g = ctx.createGain();
        src.buffer = buf;
        g.gain.value = 0.35;
        src.connect(g).connect(ctx.destination);
        src.start(t);
      }

      // A real scratch: the start of the song itself, nudged forward, pulled
      // back and let go under the needle, speed rising and
      // falling on each stroke like a hand on the record. Returns its length.
      function scratch(clip) {
        try {
          if (ctx.state === "suspended") ctx.resume();
          const t0 = ctx.currentTime + 0.02;
          const strokes = [  // [direction, seconds, peak speed]
            ["fwd", 0.14, 1.5], ["rev", 0.11, 1.6], ["fwd", 0.16, 1.3],
          ];
          let t = t0;
          crackle(t0, 0.6);
          if (clip) {
            for (const [dir, dur, peak] of strokes) {
              const src = ctx.createBufferSource(), g = ctx.createGain();
              src.buffer = clip[dir];
              src.playbackRate.setValueAtTime(0.25, t);
              src.playbackRate.linearRampToValueAtTime(peak, t + dur * 0.45);
              src.playbackRate.linearRampToValueAtTime(0.2, t + dur);
              g.gain.setValueAtTime(0.0001, t);
              g.gain.exponentialRampToValueAtTime(0.45, t + 0.025);
              g.gain.setValueAtTime(0.45, t + dur - 0.03);
              g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
              src.connect(g).connect(ctx.destination);
              // back strokes start where the forward one left the needle
              src.start(t, dir === "rev" ? clip.rev.duration * 0.6 : 0.05);
              src.stop(t + dur + 0.01);
              t += dur;
            }
          } else {
            t += 0.3;
          }
          return (t - t0) * 1000 + 40;
        } catch (e) {
          return 0;
        }
      }
      function show(i) {
        songs.forEach((s, k) => s.classList.toggle("on", k === i));
        label.style.backgroundImage = `url("${tracks[i].art}")`;
        now.innerHTML = `Now playing: <b>${esc(tracks[i].title)}</b>`;
      }
      function play(i) {
        clearTimeout(startTimer);
        rp.classList.add("playing");
        if (i !== current) {
          // New record: it drops onto the platter, scratches, spins up, plays.
          current = i;
          audio.pause();
          audio.src = tracks[i].preview;
          show(i);
          vinyl.classList.remove("spin");
          platter.classList.remove("drop");
          void platter.offsetWidth;  // restart the animations
          platter.classList.add("drop");
          vinyl.classList.add("spin");
          const startSong = () => audio.play().catch(() => rp.classList.remove("playing"));
          if (!AC) { startSong(); return; }
          // Wait briefly for the clip; if it's slow, scratch with crackle only.
          const mine = i;
          Promise.race([load(i), new Promise((ok) => setTimeout(() => ok(null), 700))]).then((clip) => {
            if (current !== mine || !rp.classList.contains("playing")) return;
            startTimer = setTimeout(startSong, scratch(clip));
          });
          return;
        }
        vinyl.classList.add("spin");
        audio.play().catch(() => rp.classList.remove("playing"));
      }
      function pause() { clearTimeout(startTimer); audio.pause(); rp.classList.remove("playing"); }

      audio.addEventListener("ended", () => rp.classList.remove("playing"));
      audio.addEventListener("pause", () => { if (!audio.ended && audio.currentTime > 0) rp.classList.remove("playing"); });
      // Only one sound on the page: stop if a video or another player starts
      // (one-player.js also stops the embedded reel / YouTube when this plays).
      document.addEventListener("play", (e) => { if (e.target !== audio && !e.target.muted) pause(); }, true);
      window.addEventListener("qd:stop-sounds", pause);
      audio.addEventListener("play", () => window.dispatchEvent(new Event("qd:sound-start")));

      songs.forEach((s) => {
        s.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", s.dataset.i); e.dataTransfer.effectAllowed = "copy"; });
        s.addEventListener("click", () => play(Number(s.dataset.i)));
        // Start loading the scratch clip as soon as a song is reached for.
        ["pointerenter", "pointerdown", "dragstart"].forEach((ev) => s.addEventListener(ev, () => load(Number(s.dataset.i)), { passive: true }));
      });
      deck.addEventListener("dragover", (e) => { e.preventDefault(); deck.classList.add("over"); });
      deck.addEventListener("dragleave", () => deck.classList.remove("over"));
      deck.addEventListener("drop", (e) => {
        e.preventDefault();
        deck.classList.remove("over");
        const i = Number(e.dataTransfer.getData("text/plain"));
        if (!Number.isNaN(i) && tracks[i]) play(i);
      });
      const toggle = () => (rp.classList.contains("playing") ? pause() : play(current < 0 ? 0 : current));
      vinyl.addEventListener("click", toggle);
      vinyl.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
    })
    .catch(() => {});
})();
