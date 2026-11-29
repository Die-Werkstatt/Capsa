# Capsa: Website

One-page site with a hero, the library, features and download. Open `index.html` in a browser; there is no build step. `site.css` holds the styles and motion, `site.js` the title's word swap and the library loop, `thumbs/` the thumbnails and their sources.

The Capsa mark sketches itself in the hero: guide lines, then outlines, then the colour inks in behind each outline. The library is two rows of thumbnails drifting in opposite directions; a hovered tile lifts. In Features the Capsa window stays pinned while the features scroll past, and each feature dims the rest of the window. Scroll effects are CSS scroll-driven animations: browsers without them, and visitors who ask for reduced motion, get the finished still page.

Blue is used only where the app uses it: the lids and the selected tile.

## Hosting on Cloudflare Pages

Connect this repository as a Pages project (Git integration) with:

- Production branch: `main`
- Framework preset: None
- Build command: empty
- Root directory: `docs/website`
- Build output directory: `/`

The folder is self-contained, so nothing outside `docs/website` is published.

## Dependencies

- Barlow, IBM Plex Sans and IBM Plex Mono from Google Fonts

## Placeholders

- Download for Windows is shown as unavailable until there is a build. Run from source links to the README.
- System requirement ("Windows 11"): the only system Capsa has run on
