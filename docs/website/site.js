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

// Library: the drift moves each row by half its width, so the first half must
// span the widest screen or the row runs out before it loops. The set repeats
// until it does, then the whole row is doubled for a seamless loop.
// Copies are hidden from screen readers; the first set already names every asset.
function copyTile(tile) {
  const copy = tile.cloneNode(true);
  copy.setAttribute("aria-hidden", "true");
  return copy;
}

function loopTracks() {
  const wide = Math.max(screen.width, innerWidth);
  document.querySelectorAll(".track").forEach(track => {
    const set = [...track.children];
    if (!set.length) return;
    while (track.scrollWidth < wide) track.append(...set.map(copyTile));
    track.append(...[...track.children].map(copyTile));
  });
}

const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
startSwap(reduceMotion);
if (!reduceMotion) loopTracks();
