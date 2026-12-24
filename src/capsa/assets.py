"""Turn a list of files into a list of assets: what the catalogue shows as one tile."""

import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from capsa.scanner import FileRecord, Kind
from capsa.thumbnails import image_size, source_suffix

# Words in a texture's file name that say which map it is.
COLOR_WORDS = {"color", "basecolor", "albedo", "diffuse", "diff", "col"}
MAP_WORDS = COLOR_WORDS | {
    "roughness",
    "gloss",
    "glossy",
    "glossiness",
    "mask",
    "rough",
    "metalness",
    "metallic",
    "normal",
    "normalgl",
    "normaldx",
    "nor",
    "displacement",
    "disp",
    "height",
    "bump",
    "cavity",
    "ambientocclusion",
    "ao",
    "opacity",
    "emission",
    "specular",
    "nrm",
    "refl",
    "orm",
    "occlusion",
}

# One-letter map names, as in Unreal's T_Brick_D, T_Brick_N. Read only at the
# end of a name, and a set needs two different maps, so photo_R.png stays a photo.
SHORT_COLOR_WORDS = {"d", "bc"}
SHORT_WORDS = SHORT_COLOR_WORDS | {"r", "n", "m", "h", "e", "s"}

# A map that is a material on its own: a roughness map shows as a sphere. A
# colour map or a mask alone is a picture, as before.
LONE_WORDS = MAP_WORDS - COLOR_WORDS - {"mask", "opacity"}

# Words that belong to the map word after them: Base_Color, Ambient_Occlusion,
# Mixed_AO. They are left out of a set's key.
MAP_PARTS = {"base", "ambient", "mixed"}

# Words that say how a file was exported, not what it shows: "4K", "PNG".
EXPORT_WORD = re.compile(r"^(\d+k|png|jpe?g|exr|tiff?)$")

# A capital after a small letter starts a word: "metalPlates", "WoodColor".
CAMEL = re.compile(r"(?<=[a-z])[A-Z]")

# Folders named for what they hold, not for the asset: maps in Chair/textures
# make a material named Chair. A folder named "4K" is skipped the same way.
GENERIC_FOLDERS = {"textures", "texture", "tex", "maps", "images", "sourceimages"}

# Kinds a material never takes: a model beside its maps stays a model.
MODEL_KINDS = {Kind.OBJ, Kind.FBX, Kind.ALEMBIC, Kind.CACHE, Kind.HDA}

# A frame number: the last run of digits in a file name, as in "caustics_0001.png".
FRAME = re.compile(r"^(.*?)(\d+)$")
MIN_FRAMES = 3

# Houdini writes its own copy of a texture as "<file name>.rat" beside it.
COMPANION_SUFFIX = ".rat"


@dataclass(frozen=True)
class Asset:
    name: str
    kind: Kind
    path: Path  # a material's folder, or its first map if the folder holds more; else the file
    cover: Path | None  # the image to show for it, if one is on disk
    files: tuple[FileRecord, ...]


@dataclass(frozen=True)
class Map:
    record: FileRecord
    word: str  # which map, as "roughness" or "r"
    key: tuple[str, ...]  # the words its set shares, as ("brick", "wall")
    name: str  # the name of its set as written, as "brick_wall"; may be empty


def words(stem: str) -> list[tuple[str, int]]:
    """The lower-case words of a file name, each with where it starts.

    A word ends at anything that is no letter or digit, and before a capital
    that follows a small letter: "metalPlates_08" gives metal, plates, 08. A map
    word stays whole: "AmbientOcclusion".
    """
    found = []
    for run in re.finditer(r"[A-Za-z0-9]+", stem):
        text = run.group()
        cuts = [0] if text.lower() in MAP_WORDS else [0, *(m.start() for m in CAMEL.finditer(text))]
        for start, end in zip(cuts, [*cuts[1:], len(text)], strict=True):
            found.append((text[start:end].lower(), run.start() + start))
    return found


def read_map(record: FileRecord) -> Map | None:
    """The map a texture is, read from its name, or None if the name does not say.

    The last map word decides, as the map's name follows the material's:
    Rough_Concrete_Color is a colour map. The words before it, without "4K" or
    "PNG", are the key its set shares; a name that starts with its map word
    ("roughness_wood") takes the words after it.
    """
    if record.kind != Kind.TEXTURE or is_companion(record):
        return None
    stem = record.path.stem
    found = words(stem)
    kept = [i for i, (word, _) in enumerate(found) if not EXPORT_WORD.match(word)]
    places = [i for i, (word, _) in enumerate(found) if word in MAP_WORDS]
    if len(kept) > 1 and found[kept[-1]][0] in SHORT_WORDS:
        places.append(kept[-1])
    if not places:
        return None
    at = max(places)
    while at > 0 and found[at - 1][0] in MAP_PARTS:
        at -= 1
    key = tuple(found[i][0] for i in kept if i < at) or tuple(found[i][0] for i in kept if i > at)
    return Map(record, found[max(places)][0], key, stem[: found[at][1]].rstrip("_.- "))


def map_word(record: FileRecord) -> str | None:
    """Which map a texture is ("roughness"), or None if its name does not say."""
    found = read_map(record)
    return found.word if found else None


def is_companion(record: FileRecord) -> bool:
    return record.path.name.lower().endswith(COMPANION_SUFFIX)


def group(files: list[FileRecord]) -> list[Asset]:
    by_folder: dict[Path, list[FileRecord]] = defaultdict(list)
    for record in files:
        by_folder[record.path.parent].append(record)

    assets: list[Asset] = []
    for folder in sorted(by_folder):
        found, rest = materials(folder, by_folder[folder])
        assets.extend(found)
        found, rest = sequences(folder, rest)
        assets.extend(found)
        assets.extend(single_files(rest))
    return assets


def materials(folder: Path, records: list[FileRecord]) -> tuple[list[Asset], list[FileRecord]]:
    """The materials in one folder, and the files that belong to none.

    Maps whose names share their start (the key) are one set. A set of two or
    more different maps is a material, and so is one surface map alone. When a
    folder holds a single set, the material takes every file in it but models,
    as an ambientCG download is one folder. Otherwise each set takes its maps
    and the files named like it, and is found by its first map.
    """
    sets: dict[tuple[str, ...], list[Map]] = defaultdict(list)
    for record in records:
        found = read_map(record)
        if found:
            sets[found.key].append(found)
    # Brick_01_Base_Color and Brick_01_Mixed_AO beside Brick_01_Normal: a key
    # that only adds words to a shorter one joins it.
    for key in sorted(sets, key=len, reverse=True):
        roots = [
            other
            for other in sets
            if other and len(other) < len(key) and key[: len(other)] == other
        ]
        if roots:
            sets[max(roots, key=len)].extend(sets.pop(key))
    full = {key: maps for key, maps in sets.items() if len({m.word for m in maps}) >= 2}

    if len(sets) == 1 and full:
        own = [r for r in records if r.kind not in MODEL_KINDS]
        rest = [r for r in records if r.kind in MODEL_KINDS]
        return [material(named(folder).name, folder, own)], rest

    found: list[Asset] = []
    taken: set[Path] = set()
    for key, maps in sorted(sets.items()):
        # shortcut: frames numbered before the map word (water_0001_normal) are
        # each a lone material; revisit if such a sequence turns up.
        lone = len(maps) == 1 and maps[0].word in LONE_WORDS
        if key not in full and not lone:
            continue
        members = [m.record for m in maps]
        if key in full:
            members += [r for r in records if r.path not in taken and owner(r, full) == key]
        members += companions(members, records)
        members.sort(key=lambda r: r.path)
        taken.update(r.path for r in members)
        name = next(m.name for m in maps if m.key == key) or named(folder).name
        first = min(m.record.path for m in maps)
        found.append(material(name, first, members))
    return found, [r for r in records if r.path not in taken]


def owner(record: FileRecord, keys: dict[tuple[str, ...], list[Map]]) -> tuple[str, ...] | None:
    """The set a file that is no map belongs to: the longest key its name starts with."""
    if record.kind in MODEL_KINDS or is_companion(record) or read_map(record):
        return None
    mine = tuple(word for word, _ in words(record.path.stem) if not EXPORT_WORD.match(word))
    starts = [key for key in keys if mine[: len(key)] == key]
    return max(starts, key=len, default=None)


def companions(members: list[FileRecord], records: list[FileRecord]) -> list[FileRecord]:
    """The .rat copies of `members` among `records`."""
    names = {r.path.name for r in members}
    return [
        r for r in records if is_companion(r) and r.path.name[: -len(COMPANION_SUFFIX)] in names
    ]


def named(folder: Path) -> Path:
    """The folder an asset in `folder` is named after: the first that is no "textures" or "4K"."""
    while folder != folder.parent and (
        folder.name.lower() in GENERIC_FOLDERS or EXPORT_WORD.match(folder.name.lower())
    ):
        folder = folder.parent
    return folder


def material(name: str, path: Path, records: list[FileRecord]) -> Asset:
    # The cover shows while Capsa draws the material's sphere (spheres.py), and
    # instead of it when no map can be read. A preview picture the download came
    # with is not used: every material is drawn the same way, from its maps.
    maps = [r for r in records if map_word(r)]
    colors = [r for r in maps if map_word(r) in COLOR_WORDS | SHORT_COLOR_WORDS]
    # A set without colour, like stains as gloss and roughness, shows a map.
    candidates = colors or maps
    cover = candidates[0].path if candidates else None
    return Asset(name, Kind.MATERIAL, path, cover, tuple(records))


def sequences(folder: Path, records: list[FileRecord]) -> tuple[list[Asset], list[FileRecord]]:
    """Image sequences in one folder, and the files that belong to none.

    A sequence is at least MIN_FRAMES images whose names differ only in a frame
    number of the same width, and whose numbers have no gap.
    """
    runs: dict[tuple[str, int, str], list[tuple[int, FileRecord]]] = defaultdict(list)
    for record in records:
        if record.kind != Kind.TEXTURE or is_companion(record):
            continue
        match = FRAME.match(record.path.stem)
        if match:
            prefix, digits = match.groups()
            key = (prefix, len(digits), record.path.suffix.lower())
            runs[key].append((int(digits), record))

    found: list[Asset] = []
    taken: set[Path] = set()
    for (prefix, width, suffix), frames in runs.items():
        numbers = sorted(number for number, _ in frames)
        if len(frames) < MIN_FRAMES or numbers[-1] - numbers[0] + 1 != len(frames):
            continue
        frames.sort(key=lambda frame: frame[0])
        first = frames[0][1].path
        # Companion .rat files of the frames join the sequence.
        frame_records = [record for _, record in frames]
        members = frame_records + companions(frame_records, records)
        taken.update(r.path for r in members)
        name = prefix.rstrip("_.- ") or folder.name
        pattern = folder / f"{prefix}{'#' * width}{first.suffix}"
        found.append(Asset(name, Kind.SEQUENCE, pattern, first, tuple(members)))
    return found, [r for r in records if r.path not in taken]


def single_files(records: list[FileRecord]) -> list[Asset]:
    by_name = {record.path.name: record for record in records}
    companions: dict[str, list[FileRecord]] = defaultdict(list)
    for record in records:
        source = record.path.name[: -len(COMPANION_SUFFIX)]
        if is_companion(record) and source in by_name:
            companions[source].append(record)
            del by_name[record.path.name]

    assets = []
    for name, record in by_name.items():
        kind = Kind.HDRI if is_panorama(record) else record.kind
        shows_itself = kind in (Kind.TEXTURE, Kind.HDRI) and not is_companion(record)
        assets.append(
            Asset(
                record.path.stem,
                kind,
                record.path,
                record.path if shows_itself else None,
                (record, *companions[name]),
            )
        )
    return assets


def is_panorama(record: FileRecord) -> bool:
    """Whether an .exr on its own is an HDRI: twice as wide as it is high.

    An equirectangular HDRI is 2:1; a render saved as .exr usually is not. Inside
    a material an .exr is a map and never gets here. A header OpenImageIO cannot
    read keeps the old rule: an HDRI. A .tx made from an .exr or .hdr
    ("sky.exr.tx") follows the same rule.
    """
    if record.path.suffix.lower() == ".tx":
        if source_suffix(record.path) not in (".exr", ".hdr"):
            return False
    elif record.path.suffix.lower() != ".exr":
        return False
    size = image_size(record.path)
    return size is None or size[0] == 2 * size[1]
