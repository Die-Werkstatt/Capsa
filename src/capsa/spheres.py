"""Draw a material as a lit sphere from its maps: colour, normal, roughness, metal.

No renderer: numpy works out the light of every pixel at once, the way a simple
real-time shader does. Reads the maps and writes only into the cache folder it
is given.
"""

import hashlib
import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import OpenImageIO as oiio

from capsa.assets import COLOR_WORDS, SHORT_COLOR_WORDS, map_word
from capsa.scanner import FileRecord
from capsa.thumbnails import LINEAR_SUFFIXES, save_jpeg, source_suffix

SIZE = 512  # the picture, in pixels; the same as a thumbnail
MAP_SIZE = 1024  # maps are shrunk to this first: enough detail for a 512 px sphere
RADIUS = 0.88  # of half the picture: a margin, as in the previews downloads ship
REPEATS = 2  # times the maps wrap around the sphere, so a 4k texture keeps its scale
# Raise it when spheres come out differently: every old cache name stops matching.
VERSION = 1
BACKGROUND = 0.0784  # the tile colour, #141416, so the square disappears into the tile

# Map words (assets.MAP_WORDS, SHORT_WORDS) grouped by what the sphere uses them for.
ROLES = {word: "color" for word in COLOR_WORDS | SHORT_COLOR_WORDS} | {
    "normal": "normal",
    "normalgl": "normal",
    "nor": "normal",
    "nrm": "normal",
    "normaldx": "normal_dx",
    "n": "normal_dx",  # Unreal's T_Brick_N: Unreal reads DirectX normals
    "roughness": "roughness",
    "rough": "roughness",
    "r": "roughness",
    "gloss": "gloss",
    "glossy": "gloss",
    "glossiness": "gloss",
    "metalness": "metalness",
    "metallic": "metalness",
    "m": "metalness",
    "ambientocclusion": "ao",
    "occlusion": "ao",
    "ao": "ao",
}

# Light, as directions towards it from the sphere and a strength. The viewer
# looks along -z; +x is right and +y is up.
KEY = (np.array([-0.45, 0.55, 0.70]), 4.0)
FILL = (np.array([0.75, -0.15, 0.45]), 0.7)
SKY, GROUND = 0.35, 0.02  # the brightness above and below, reflected by shiny surfaces

log = logging.getLogger(__name__)


def maps_of(files: list[FileRecord]) -> dict[str, Path]:
    """The maps a sphere uses, by role ("color", "normal" ...). The first of each wins."""
    maps: dict[str, Path] = {}
    for record in files:
        role = ROLES.get(map_word(record))
        if role == "normal" and "dx" in record.path.stem.lower().replace("-", "_").split("_"):
            role = "normal_dx"  # Poly Haven writes "nor_dx"
        if role:
            maps.setdefault(role, record.path)
    return maps


def sphere_path(maps: dict[str, Path], cache: Path) -> Path:
    """Where the sphere of these maps lives. A changed map gives a new name."""
    parts = [str(VERSION)]
    for role, path in sorted(maps.items()):
        stat = path.stat()
        parts.append(f"{role}|{path}|{stat.st_size}|{stat.st_mtime_ns}")
    return cache / f"{hashlib.sha256('|'.join(parts).encode()).hexdigest()[:32]}.jpg"


def make_sphere(files: list[FileRecord], cache: Path) -> Path | None:
    """Return the sphere of a material's files, drawing it first if the cache lacks it.

    Returns None when no map of the material can be read.
    """
    maps = maps_of(files)
    if not maps:
        return None
    target = sphere_path(maps, cache)
    if target.exists():
        return target

    # Most of the time goes into decoding the big files; OpenImageIO does that
    # outside Python's lock, so the maps decode side by side.
    with ThreadPoolExecutor() as pool:
        pixels = dict(zip(maps, pool.map(read_map, maps.values())))
    pixels = {role: array for role, array in pixels.items() if array is not None}
    if not pixels:
        return None
    if "color" in pixels and source_suffix(maps["color"]) not in LINEAR_SUFFIXES:
        pixels["color"] = to_linear(pixels["color"])

    picture = shade(pixels)
    image = oiio.ImageBuf(oiio.ImageSpec(SIZE, SIZE, 3, "float"))
    image.set_pixels(oiio.ROI(0, SIZE, 0, SIZE), picture)
    return target if save_jpeg(image, target) else None


def read_map(path: Path) -> np.ndarray | None:
    """The map shrunk to MAP_SIZE square, as floats from 0 to 1, three channels."""
    image = oiio.ImageBuf(str(path))
    if image.has_error:
        log.warning("Map left out of the sphere: %s: %s", path, image.geterror())
        return None
    channels = image.spec().nchannels
    # resample, not resize: it picks pixels instead of filtering all 16 million,
    # 4 to 7 times faster on a 4k map, and a texture at 1024 px hides the difference.
    roi = oiio.ROI(0, MAP_SIZE, 0, MAP_SIZE, 0, 1, 0, channels)
    small = oiio.ImageBufAlgo.resample(image, roi=roi)
    if small.has_error:
        log.warning("Map left out of the sphere: %s: %s", path, small.geterror())
        return None
    pixels = small.get_pixels(oiio.FLOAT)
    # One channel is a grey map: repeat it. Otherwise the first three are the colour.
    return pixels[..., [0, 1, 2] if channels >= 3 else [0, 0, 0]]


def to_linear(srgb: np.ndarray) -> np.ndarray:
    """Screen colours to amounts of light, the sRGB curve undone."""
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)


def to_srgb(linear: np.ndarray) -> np.ndarray:
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)


def normalize(vectors: np.ndarray) -> np.ndarray:
    return vectors / (np.linalg.norm(vectors, axis=-1, keepdims=True) + 1e-8)


def shade(maps: dict[str, np.ndarray]) -> np.ndarray:
    """The sphere as SIZE x SIZE x 3 screen colours. A missing map takes a plain value."""
    # Every pixel's position on the picture, from -1 to 1, and whether it hits the sphere.
    rows, columns = np.mgrid[0:SIZE, 0:SIZE]
    x = ((columns + 0.5) / SIZE * 2 - 1) / RADIUS
    y = (1 - (rows + 0.5) / SIZE * 2) / RADIUS
    inside = x * x + y * y <= 1
    z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1))
    normal = np.stack([x, y, z], axis=-1)

    # Where each pixel lands on the maps: around the sphere and from top to bottom.
    u = (np.arctan2(x, z) / (2 * np.pi) + 0.5) * REPEATS % 1
    v = np.arccos(np.clip(y, -1, 1)) / np.pi
    column = (u * (MAP_SIZE - 1)).astype(int)
    row = (v * (MAP_SIZE - 1)).astype(int)

    def sample(role: str) -> np.ndarray | None:
        return maps[role][row, column] if role in maps else None

    base = sample("color")
    base = np.full((SIZE, SIZE, 3), 0.5) if base is None else base

    detail = sample("normal")
    if detail is None and "normal_dx" in maps:
        detail = sample("normal_dx") * [1, -1, 1] + [0, 1, 0]  # DirectX's green points down
    if detail is not None:
        # The map tilts the surface: red along the texture's width, green up its height.
        along = normalize(np.stack([z, np.zeros_like(z), -x], axis=-1))
        up = np.cross(normal, along)
        d = detail * 2 - 1
        normal = normalize(d[..., :1] * along + d[..., 1:2] * up + d[..., 2:3] * normal)

    rough = sample("roughness")
    if rough is None and "gloss" in maps:
        rough = 1 - sample("gloss")
    rough = np.full((SIZE, SIZE), 0.5) if rough is None else rough[..., 0]
    metal = sample("metalness")
    metal = np.zeros((SIZE, SIZE)) if metal is None else metal[..., 0]
    occlusion = sample("ao")
    occlusion = np.ones((SIZE, SIZE)) if occlusion is None else occlusion[..., 0]

    metal = metal[..., None]
    # How much light a surface mirrors head-on: 4 % for paint and stone, its colour for metal.
    mirror = 0.04 * (1 - metal) + base * metal
    diffuse = base * (1 - metal)
    view = np.array([0.0, 0.0, 1.0])

    light = np.zeros((SIZE, SIZE, 3))
    for direction, strength in (KEY, FILL):
        towards = direction / np.linalg.norm(direction)
        half = normalize(towards + view)
        facing = np.clip(normal @ towards, 0, 1)
        # GGX, the highlight shape most renderers use: rough spreads it, smooth sharpens it.
        a2 = np.maximum(rough * rough, 0.02) ** 2
        n_h = np.clip(normal @ half, 0, 1)
        highlight = a2 / (np.pi * (n_h * n_h * (a2 - 1) + 1) ** 2)
        light += (diffuse / np.pi + mirror * (highlight / 4)[..., None]) * (facing * strength)[
            ..., None
        ]

    # Light from all around: a bright sky above, a dark floor below.
    surround = GROUND + (SKY - GROUND) * (normal[..., 1:2] * 0.5 + 0.5)
    reflected = normalize(2 * normal[..., 2:3] * normal - view)
    mirrored = GROUND + (SKY - GROUND) * np.clip(reflected[..., 1:2] * 0.5 + 0.5, 0, 1)
    # A rough surface blurs the reflection towards the average of the surroundings.
    mirrored = mirrored + (0.3 - mirrored) * rough[..., None]
    light += (diffuse * surround + mirror * mirrored) * occlusion[..., None]

    picture = to_srgb(light / (1 + light))  # soft roll-off instead of clipping highlights
    picture[~inside] = BACKGROUND
    return np.clip(picture, 0, 1).astype(np.float32)
