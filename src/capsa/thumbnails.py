"""Make a small preview image of an image file, and read an image's size.

Reads the source file and writes only into the cache folder it is given.
"""

import hashlib
import logging
import os
from pathlib import Path

import OpenImageIO as oiio

SIZE = 512  # longest side in pixels; a catalogue tile on a 4k screen is smaller
LINEAR_SUFFIXES = {".exr", ".hdr"}  # stored as light values, not as screen colours
# Raise it when thumbnails come out differently: every old cache name stops matching.
VERSION = 3
# Two greys behind a transparent image: black ink and white ink both show.
CHECKER_SQUARE = 16
CHECKER_GREYS = (0.4, 0.6)

log = logging.getLogger(__name__)


def source_suffix(path: Path) -> str:
    """The ending of the image a file holds: ".exr" for "sky.exr.tx".

    maketx and Houdini name a .tx after the file it was made from.
    """
    suffixes = [suffix.lower() for suffix in path.suffixes]
    if len(suffixes) >= 2 and suffixes[-1] == ".tx":
        return suffixes[-2]
    return suffixes[-1] if suffixes else ""


def thumbnail_path(source: Path, cache: Path) -> Path:
    """Where the thumbnail of `source` lives. A changed file gets a new name."""
    stat = source.stat()
    key = f"{VERSION}|{source}|{stat.st_size}|{stat.st_mtime_ns}"
    return cache / f"{hashlib.sha256(key.encode()).hexdigest()[:32]}.jpg"


def make_thumbnail(source: Path, cache: Path) -> Path | None:
    """Return the thumbnail of `source`, making it first if the cache lacks it.

    Returns None when the file is not an image OpenImageIO can read.
    """
    target = thumbnail_path(source, cache)
    if target.exists():
        return target

    image = oiio.ImageBuf(str(source))
    if image.has_error:
        log.warning("No thumbnail for %s: %s", source, image.geterror())
        return None

    spec = image.spec()
    scale = min(1.0, SIZE / max(spec.width, spec.height))
    width = max(1, round(spec.width * scale))
    height = max(1, round(spec.height * scale))
    if scale < 1.0:
        image = oiio.ImageBufAlgo.resize(image, roi=oiio.ROI(0, width, 0, height))
    if spec.alpha_channel >= 0:
        # A logo or signature can be all black and drawn only in its alpha.
        dark, light = CHECKER_GREYS
        backdrop = oiio.ImageBufAlgo.checker(
            CHECKER_SQUARE,
            CHECKER_SQUARE,
            1,
            (dark,) * spec.nchannels,
            (light,) * spec.nchannels,
            roi=image.roi,
        )
        image = oiio.ImageBufAlgo.over(image, backdrop)

    # One channel is a grey map: repeat it. Otherwise the first three are the colour.
    order = (0, 1, 2) if spec.nchannels >= 3 else (0, 0, 0)
    small = oiio.ImageBufAlgo.channels(image, order)
    if source_suffix(source) in LINEAR_SUFFIXES:
        small = oiio.ImageBufAlgo.colorconvert(small, "linear", "sRGB")

    if small.has_error or not save_jpeg(small, target):
        log.warning("No thumbnail for %s: %s", source, small.geterror())
        return None
    return target


def save_jpeg(image: oiio.ImageBuf, target: Path) -> bool:
    """Write `image` as `target`, a JPEG. False when it could not be written."""
    # Write under another name first: a crash must not leave half a file that
    # the next call would take for a finished one.
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part.jpg")
    if not image.write(str(part), "uint8"):
        part.unlink(missing_ok=True)
        return False
    os.replace(part, target)
    return True


def image_size(source: Path) -> tuple[int, int] | None:
    """Width and height in pixels, from the file's header alone.

    Returns None when OpenImageIO cannot read the file.
    """
    image = oiio.ImageInput.open(str(source))
    if image is None:
        log.warning("No size for %s: %s", source, oiio.geterror())
        return None
    spec = image.spec()
    image.close()
    return spec.width, spec.height
