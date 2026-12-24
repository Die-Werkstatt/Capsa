from pathlib import Path

import numpy as np
import OpenImageIO as oiio
import pytest

from capsa.scanner import scan
from capsa.spheres import BACKGROUND, SIZE, make_sphere, maps_of, sphere_path


def write_map(path: Path, channels: int, value) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    pixels = np.empty((16, 16, channels), dtype=np.float32)
    pixels[...] = value
    image = oiio.ImageBuf(oiio.ImageSpec(16, 16, channels, "float"))
    image.set_pixels(oiio.ROI(0, 16, 0, 16), pixels)
    assert image.write(str(path), "uint8"), image.geterror()
    return path


def read(path: Path) -> np.ndarray:
    return oiio.ImageBuf(str(path)).get_pixels(oiio.UINT8)


@pytest.fixture
def cache(tmp_path: Path) -> Path:
    return tmp_path / "data" / "thumbnails"


def test_maps_get_their_role_by_name(tmp_path: Path):
    for name in (
        "Rock_Color.png",
        "Rock_NormalGL.png",
        "Rock_NormalDX.png",
        "Rock_Gloss.jpg",
        "Rock_Displacement.png",
        "Rock_Roughness.png.rat",
        "Rock.png",
    ):
        (tmp_path / name).touch()
    maps = maps_of(scan(tmp_path).files)
    assert {role: path.name for role, path in maps.items()} == {
        "color": "Rock_Color.png",
        "normal": "Rock_NormalGL.png",
        "normal_dx": "Rock_NormalDX.png",
        "gloss": "Rock_Gloss.jpg",
    }


def test_poly_haven_nor_dx_is_a_directx_normal(tmp_path: Path):
    (tmp_path / "plates_nor_dx_4k.jpg").touch()
    assert list(maps_of(scan(tmp_path).files)) == ["normal_dx"]


def test_unreal_letters_get_their_role(tmp_path: Path):
    for letter in ("D", "N", "R", "M", "H"):
        (tmp_path / f"T_Brick_{letter}.png").touch()
    maps = maps_of(scan(tmp_path).files)
    assert {role: path.stem[-1] for role, path in maps.items()} == {
        "color": "D",
        "normal_dx": "N",
        "roughness": "R",
        "metalness": "M",
    }


def test_sphere_shows_the_colour_on_the_tile_colour(tmp_path: Path, cache: Path):
    write_map(tmp_path / "Red_Color.png", 3, (0.8, 0.1, 0.1))
    write_map(tmp_path / "Red_Roughness.png", 1, 0.6)
    sphere = make_sphere(scan(tmp_path).files, cache)
    pixels = read(sphere)
    assert pixels.shape == (SIZE, SIZE, 3)
    assert abs(int(pixels[0, 0, 0]) - round(BACKGROUND * 255)) <= 2
    red, green, _ = pixels[SIZE // 2, SIZE // 2].astype(int)
    assert red > green + 40


def test_set_without_colour_is_drawn_grey(tmp_path: Path, cache: Path):
    # Sandro's WindowStains: gloss and roughness only.
    write_map(tmp_path / "Stains_Gloss.jpg", 1, 0.7)
    write_map(tmp_path / "Stains_Roughness.jpg", 1, 0.3)
    red, green, blue = read(make_sphere(scan(tmp_path).files, cache))[SIZE // 2, SIZE // 2]
    assert red == green == blue


def test_no_readable_map_gives_none(tmp_path: Path, cache: Path):
    (tmp_path / "Broken_Color.png").write_bytes(b"not a png")
    (tmp_path / "notes.txt").touch()
    assert make_sphere(scan(tmp_path).files, cache) is None


def test_sphere_is_drawn_once_and_again_after_a_change(tmp_path: Path, cache: Path):
    color = write_map(tmp_path / "Wall_Color.png", 3, 0.5)
    first = make_sphere(scan(tmp_path).files, cache)
    assert make_sphere(scan(tmp_path).files, cache) == first
    write_map(color, 3, 0.2)
    files = scan(tmp_path).files
    assert sphere_path(maps_of(files), cache) != first
    assert make_sphere(files, cache).exists()


def test_maps_are_left_untouched(tmp_path: Path, cache: Path):
    color = write_map(tmp_path / "library" / "Wall_Color.png", 3, 0.5)
    before = color.read_bytes()
    make_sphere(scan(tmp_path / "library").files, cache)
    assert color.read_bytes() == before
    assert [p.name for p in color.parent.iterdir()] == ["Wall_Color.png"]
