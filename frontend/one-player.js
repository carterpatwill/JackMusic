// One sound at a time on a page: when any player starts (the Instagram reel,
// the Spotify box, the YouTube video, or the record player), the others stop.
//
// Embedded players (iframes) don't tell the page when they play, so a click
// into one counts as starting it: the page notices focus moving into the
// iframe. YouTube is paused (it keeps its place); Instagram and Spotify have no
// pause command, so they're reset by reloading them. Sounds made by the page
// itself (<audio>, unmuted <video>) are paused. Muted background videos are
// left alone. Players the page builds without putting them in the page (the
// record player) take part through two window events: "qd:sound-start" (I
// started; stop the rest) and "qd:stop-sounds" (stop now).
// Usage: <script src="/one-player.js" defer></script>
(function () {
  const KIND = [
    [/youtube(-nocookie)?\.com\/embed/, "youtube"],
    [/instagram\.com\//, "instagram"],
    [/open\.spotify\.com\/embed/, "spotify"],
  ];
  const kindOf = (f) => {
    const src = f.getAttribute("src") || "";
    for (const [re, k] of KIND) if (re.test(src)) return k;
    return null;
  };

  // YouTube only takes a pause command with enablejsapi=1 in its address.
  function prepare(f) {
    if (f.dataset.onePlayer) return;
    f.dataset.onePlayer = "1";
    if (kindOf(f) === "youtube" && !/enablejsapi=1/.test(f.src)) {
      f.src += (f.src.includes("?") ? "&" : "?") + "enablejsapi=1";
    }
  }
  const players = () => [...document.querySelectorAll("iframe")].filter((f) => kindOf(f) && (prepare(f), true));

  const touched = new Set();  // iframes clicked into since they were last stopped
  function stopFrame(f) {
    if (!touched.has(f)) return;
    touched.delete(f);
    if (kindOf(f) === "youtube") {
      f.contentWindow && f.contentWindow.postMessage(JSON.stringify({ event: "command", func: "pauseVideo", args: [] }), "*");
    } else {
      const src = f.src;
      f.src = "about:blank";
      setTimeout(() => { f.src = src; }, 30);  // reload = stop and reset
    }
  }
  function stopPageMedia() {
    document.querySelectorAll("audio, video").forEach((m) => { if (!m.muted && !m.paused) m.pause(); });
    window.dispatchEvent(new Event("qd:stop-sounds"));
  }

  // A player embedded in the page started: stop everything else.
  function frameStarted(f) {
    players().forEach((o) => { if (o !== f) stopFrame(o); });
    stopPageMedia();
    touched.add(f);
  }

  // Watch where focus goes: a click into an iframe moves focus into it.
  let last = null;
  function check() {
    const el = document.activeElement;
    if (el === last) return;
    last = el;
    if (el && el.tagName === "IFRAME" && kindOf(el)) frameStarted(el);
  }
  window.addEventListener("blur", () => setTimeout(check, 0));
  setInterval(check, 400);  // catches moving straight from one iframe to another

  // A sound from the page itself started: stop the embedded players.
  function pageSoundStarted() {
    players().forEach(stopFrame);
    // Let go of an iframe still holding focus from an earlier click, so it
    // isn't taken as starting again; clicking into it later still counts.
    const el = document.activeElement;
    if (el && el.tagName === "IFRAME") el.blur();
    last = null;
  }
  document.addEventListener("play", (e) => { if (!e.target.muted) pageSoundStarted(); }, true);
  window.addEventListener("qd:sound-start", pageSoundStarted);

  players();
  new MutationObserver(() => players()).observe(document.documentElement, { childList: true, subtree: true });
})();
