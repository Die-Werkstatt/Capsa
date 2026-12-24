# Assets

`src/capsa/assets.py`

## What it does

The scanner returns files. You do not think in files: `metal_053B` is one material to you, not twelve PNGs. `group(files)` takes the scanner's list and returns **assets**, the things the catalogue shows as one tile.

It is like the difference between a folder of frames and one image sequence: same files, counted the way you would count them.

## The rules

Capsa looks at one folder at a time.

**1. Maps that belong together are one material.**
A **map** is a texture whose file name says which map it is: `Color`, `Roughness`, `NormalGL`, `Displacement`, `Gloss`, `Mask`, `Bump`, `diff`, `rough`, `nor` and so on. The full list is `MAP_WORDS` at the top of the file. Capsa splits a name into words at `_`, `-`, `.` and spaces, and between a small and a capital letter, so `WoodColor` is read as `wood color`. When a name holds two map words, the last one counts: `Rough_Concrete_Color` is a colour map of a concrete called Rough Concrete.

The words before the map word are the map's **key**, its family name: `brick_wall_diff_2k` and `brick_wall_rough_2k` both have the key `brick wall`. Words that say how the file was exported (`4K`, `PNG`) are left out, and so are `Base`, `Ambient` and `Mixed` just before a map word (`Base_Color`, `Ambient_Occlusion`). A key that only adds words to a shorter key in the same folder joins it: `Brick_01_Glossy_Roughness` stays with `Brick_01_Normal`. A name that starts with its map word, like `roughness_oak`, takes the words after it.

Maps with the same key are a **texture set**. Like render passes of one shot: they only make sense together.

- A set of two or more different maps is a material.
- One map alone is a material too when it describes a surface: roughness, gloss, normal, height, bump and so on. A colour map, a mask or an opacity map alone is a picture and stays a texture.
- Two copies of the same map (`rock_normal_1k`, `rock_normal_4k`) are no set: there is no second map, and it is not one file alone.

Unreal names maps with one letter at the end: `T_Brick_D`, `T_Brick_N`, `T_Brick_R`. Capsa reads `D` and `BC` (colour), `R`, `N`, `M`, `H`, `E` and `S` only as the last word of a name, and a set still needs two different maps. So `T_Brick_D` with `T_Brick_N` is a material, and `shot_R.png` beside `shot_L.png` (a stereo pair) stays two pictures.

**One set in a folder** (an ambientCG or Megascans download): the material takes everything directly in that folder, the maps, the `.usdc`, the `.mtlx`, the `.rat` copies and the preview, except models (`.fbx`, `.obj`, `.abc`, caches, HDAs), which stay their own assets. Its path is the folder.

**Several sets in a folder** (Poly Haven downloads saved side by side): each set is its own material. It takes its maps, their `.rat` copies, and the other files whose name starts with its key, like `brick_wall.mtlx` or a `brick_wall_preview.jpg`. Its path is its first map, because the folder is not one asset's. A lone surface map's path is the map itself.

**The name.** A material alone in its folder is named after the folder; in a shared folder after its key as written (`brick_wall`). A folder called `textures`, `texture`, `tex`, `maps`, `images` or `sourceimages`, or one named like `4K` or `PNG`, says nothing about the asset, so Capsa takes the folder above it: maps in `Chair/textures` make a material called `Chair`.

**2. Numbered frames are one sequence.**
Three or more images whose names differ only in the number at the end, with no number missing, are one **image sequence**: `caustics_1001.png` to `caustics_1240.png`. It is named after the part before the number (`caustics`), or after the folder if there is none. Its path is written the way Houdini and Nuke show a sequence, `caustics_####.png`, one `#` per digit. Its cover is the first frame.

`IMG_4512.jpg`, `IMG_4519.jpg` have gaps: photos, not frames. They stay single files. So do two files, like `v1.png` and `v2.png`.

**3. Any other file is its own asset.**
An HDRI, a model, a logo. It is named after the file.

**4. A `.rat` copy joins its source.**
Houdini writes `goegap_4k.exr.rat` beside `goegap_4k.exr`. That is the same picture twice, so both are one asset. A `.rat` whose source is gone stands alone.

## The cover

Every asset can have a **cover**, the picture shown on its tile.

- Material: the colour map. A set without colour, like window stains made of gloss and roughness, shows its first map. The window shows this cover only until it has drawn the material as a sphere ([spheres.md](spheres.md)); a preview picture that came with the download is not used.
- A texture or HDRI: the file itself.
- A model, or a lone `.rat`: none yet.

## HDRI or not: the shape

An `.exr` on its own can be an HDRI or a render. Its name does not say which, its shape does: an HDRI in the usual **equirectangular** layout is exactly twice as wide as it is high, like 4096 by 2048. `is_panorama` reads the width and height from the file's header with `image_size` (in `thumbnails.py`), which takes about 0.01 s and leaves the pixels unread. At 2:1 the file is an HDRI, at any other shape a texture.

A header OpenImageIO cannot read keeps the old rule: HDRI.

A `.tx` is a copy made for renderers (by `maketx` or Houdini), named after its source: `spreeBank.exr.tx`. One made from an `.exr` or `.hdr` follows the same 2:1 rule. Any other `.tx` stays a texture.

This is the one place grouping reads a file. The scanner only looks at names and sizes; grouping is where the shape decides.

## What it does not do yet

- `metalPlates_08_4K` and `metalPlates_08_2K` folders are two materials, not two resolutions of one.
- Maps named in another language (`eiche_farbe`, `eiche_rauheit`) are not read.
- Two sets whose keys start the same, `wood_diff` and `wood_floor_diff` in one folder, become one material.
- Maps in `Chair/textures` are named after the chair, but Capsa does not yet link the material to the `chair.usd` model.
- Frames numbered before the map word (`water_0001_normal.png`) are each read as a lone normal map.

## Try it

```sh
uv run python -c "from pathlib import Path; from collections import Counter; from capsa.scanner import scan; from capsa.assets import group; assets = group(scan(Path(r'D:\Work\Library')).files); print(len(assets), 'assets'); print(Counter(a.kind.value for a in assets))"
```
