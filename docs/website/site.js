// Title: the word lifts out and the next one drops in, like the lid.
// Every word sits in the same grid cell, so the line keeps the width of the longest one.
function startSwap(reduce) {
  const spans = [...document.querySelectorAll("#swap span")];
  if (reduce || spans.length < 2) return;
  let at = 0;
  setInterval(() => {
    if (document.hidden) return;
    const cur = spans[at];
    at = (at + 1) % spans.length;
    const next = spans[at];
    cur.className = "out";
    cur.setAttribute("aria-hidden", "true");
    next.className = "";
    next.removeAttribute("aria-hidden");
    setTimeout(() => { cur.className = "wait"; }, 460);
  }, 3200);
}

// Library: each row is repeated once so the drift can loop without a seam.
// The copy is hidden from screen readers; the first set already names every asset.
function loopTracks() {
  document.querySelectorAll(".track").forEach(track => {
    [...track.children].forEach(tile => {
      const copy = tile.cloneNode(true);
      copy.setAttribute("aria-hidden", "true");
      track.append(copy);
    });
  });
}

const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
startSwap(reduceMotion);
if (!reduceMotion) loopTracks();
