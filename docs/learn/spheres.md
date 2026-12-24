# Spheres

`src/capsa/spheres.py`

## What it does

`make_sphere(files, cache)` draws a material as a lit ball from its maps and saves the picture as a JPEG in the cache folder, beside the thumbnails. It returns the path of that picture. The catalogue shows it on the material's tile and in the details.

Every material is drawn the same way, from its maps. A preview picture that came with the download, like ambientCG's `Metal053B.png`, is not used: Capsa's spheres look alike whichever site the material came from.

No renderer is involved: no Karma, no Blender, no Houdini licence. numpy works out the light of every pixel, the way a simple real-time shader in a game or in Houdini's viewport does. The result looks like the material, not like a Karma render of it.

## The steps

1. **Find the maps.** `maps_of` reads the map word in each file name (`map_word` in `assets.py`, see [assets.md](assets.md)) and gives it a role: colour, normal, roughness, gloss, metalness or ambient occlusion. Displacement, bump, mask and the others are not used. `NormalDX`, and Poly Haven's `nor_dx`, are DirectX normals, and so is Unreal's `T_Brick_N`: Unreal reads DirectX normals. Unreal's packed `ORM` map (occlusion, roughness and metalness in one picture) is not read yet. The first file of each role wins.
2. **Look in the cache.** The sphere's file name is a hash of the maps' paths, sizes and dates, like a thumbnail's. If it exists, return it.
3. **Read the maps.** Each map is shrunk to 1024 by 1024 pixels as it is read. The maps are read side by side, in threads: decoding a 4k PNG is almost all of the time, and OpenImageIO does it outside Python's lock.
4. **Shade.** For each of the 512 by 512 pixels: does it hit the ball, which way does the surface face there, and how much light comes back. Below.
5. **Save** it as a JPEG, under another name first and then renamed, as thumbnails are.

A map OpenImageIO cannot read is left out, with a line in the log. If no map can be read, `make_sphere` returns nothing and the tile keeps its cover.

## The shading

**Where each pixel is on the ball.** The picture's centre is the ball's centre. A pixel at `x`, `y` from the centre hits the ball if `x² + y² ≤ 1`, and the surface there faces `(x, y, √(1 − x² − y²))`. That direction is the pixel's **normal**.

**Where each pixel is on the maps.** Around the ball is across the map, top to bottom is down the map, like a globe and a world map. The maps wrap around twice, so a 4k rock texture keeps roughly its size on the ball.

**The normal map** tilts each pixel's normal: red along the map's width, green up its height, blue straight out. OpenGL normal maps have green pointing up, DirectX ones pointing down, so a DirectX map's green is flipped.

**Two lights and the surroundings.** A strong key light from the top left and a weak fill from the right. Each lights a pixel by how directly the surface faces it. On top comes light from all around: a bright sky above and a dark floor below, the kind of studio a material preview is usually lit in.

**Roughness** sets the size of the highlight, with the GGX formula most renderers use: smooth gives a small bright spot, rough a wide dim one. Gloss is the opposite of roughness, so a gloss map is turned round (`1 − gloss`).

**Metalness.** Paint, stone and wood reflect about 4 % of the light like a mirror and show their colour in the rest. Metal reflects all of it, tinted by its colour. That is why the rusty metal shows the studio in its surface and the rock does not.

**Ambient occlusion** darkens the light from the surroundings in the cracks.

**A missing map** takes a plain value: grey for colour, half rough, not metal, nothing tilted. Window stains, which have only gloss and roughness, come out as a grey ball with the stain pattern in its shine.

At the end the light is turned into screen colours: a soft roll-off keeps the highlights from clipping, and the sRGB curve is applied. The colour map is turned the other way first, from screen colours to light; [thumbnails.md](thumbnails.md) explains why.

## In the window

The page draws the tiles, loads the covers, then asks for one sphere after the other with `window.pywebview.api.sphere(path)`. Until a material's sphere arrives, its tile shows its colour map as a disc the size of the ball, with a small pulsing blue dot in the corner. `Api` draws one sphere at a time: each holds several 4k maps in memory while it reads them.

## Speed

On a 4-core cloud machine a material with four 4k PNG maps takes 1.3 to 1.6 seconds, almost all of it reading the PNGs. The shading takes about 0.15 seconds. Once drawn, a sphere loads like any thumbnail. Not yet timed on your machine.

## Try it

```sh
uv run python -c "from pathlib import Path; from capsa.scanner import scan; from capsa.spheres import make_sphere; print(make_sphere(scan(Path(r'D:\Work\Library\materials\rock\rock_031')).files, Path('spheres')))"
```

The sphere lands in a `spheres` folder where you ran the command. To change the look, try `KEY`, `FILL`, `SKY` and `REPEATS` at the top of the file; raise `VERSION` so the window draws every sphere again.
