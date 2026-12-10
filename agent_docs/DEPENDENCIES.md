# Capsa: dependency policy and inventory

A decision record, not a lockfile mirror. Every direct dependency gets one line
saying why it is here. Removed or rejected candidates go under "Removed" with
the reason, so the same discussion does not happen twice.

## Policy

- Prefer the standard library, then what is already in the tree.
- A new dependency needs a reason a reviewer can check: what it does that the
  tree cannot reasonably do itself, and what it gets access to.
- Dependabot opens update PRs weekly (`.github/dependabot.yml`).

## Current inventory

| Dependency | Kind | Why |
|---|---|---|
| OpenImageIO | runtime | Reads `.exr`, `.hdr` and the common image formats and writes thumbnails; the standard library reads none of them. Brings numpy. Opens files from library roots, writes only where it is told. |
| numpy | runtime | Draws the material spheres: the light of every pixel at once (`spheres.py`). Came with OpenImageIO before it was listed here; a direct dependency since the spheres. Reads nothing itself. |
| pywebview | runtime | The frameless window: Windows' WebView2 shows the page, and its JavaScript calls Python without a web server. Brings bottle, proxy_tools, typing_extensions, and pythonnet on Windows. |
| pytest | dev | Runs the unit tests. |
| ruff | dev | Lint and format. Pinned to 0.16.7, the version aislop 0.16.0 runs. |
| uv_build | build | Builds the `capsa` package from `src/`; uv's own backend. |
| three.js r128 (cdnjs) | prototype | The material sphere in `docs/design/prototype.html`. Loaded at runtime. |
| Google Fonts | website, prototype | Barlow and IBM Plex, loaded at runtime. |
| IBM Plex Sans and Mono | window | Three `.woff2` files in `src/capsa/web/fonts/`, from Fontsource's Latin subset, with their licence (SIL OFL 1.1) beside them. |

## Removed

| Dependency | Removed in | Why |
|---|---|---|
| three.js on the website | the scroll-motion website | The 3D box redrew every frame for as long as the page was open. The mark is now an SVG drawn with CSS. |
