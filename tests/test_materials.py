"""Which files make a material, for the layouts other sites and tools use."""

from pathlib import Path

from capsa.assets import Asset
from capsa.scanner import Kind


def kinds(found: list[Asset]) -> dict[str, Kind]:
    return {asset.name: asset.kind for asset in found}


def test_two_sets_in_one_folder_are_two_materials(tmp_path: Path, make):
    # Poly Haven's naming, several downloads saved into one folder.
    found = make(
        [
            "textures/brick_wall_diff_2k.jpg",
            "textures/brick_wall_rough_2k.jpg",
            "textures/brick_wall_nor_gl_2k.jpg",
            "textures/brick_wall_nor_gl_2k.jpg.rat",
            "textures/brick_wall.mtlx",
            "textures/wood_floor_diff_2k.jpg",
            "textures/wood_floor_rough_2k.jpg",
            "textures/notes.txt",
        ],
    )
    by_name = {asset.name: asset for asset in found}
    assert kinds(found) == {
        "brick_wall": Kind.MATERIAL,
        "wood_floor": Kind.MATERIAL,
        "notes": Kind.OTHER,
    }
    brick = by_name["brick_wall"]
    # Found by its first map: the folder is no longer one asset's.
    assert brick.path == tmp_path / "textures/brick_wall_diff_2k.jpg"
    assert len(brick.files) == 5  # three maps, the .rat and the .mtlx
    assert by_name["wood_floor"].cover.name == "wood_floor_diff_2k.jpg"


def test_sets_differing_in_number_stay_apart(make):
    names = [f"Wood_{n}_{map}.png" for n in ("01", "02") for map in ("Color", "Roughness")]
    assert kinds(make(names)) == {"Wood_01": Kind.MATERIAL, "Wood_02": Kind.MATERIAL}


def test_set_preview_joins_by_name_in_shared_folder(make):
    found = make(
        [
            "mixed/Metal053B_4K-PNG_Color.png",
            "mixed/Metal053B_4K-PNG_Roughness.png",
            "mixed/Metal053B.png",
            "mixed/rock_diff.jpg",
            "mixed/rock_nor.jpg",
        ],
    )
    metal = next(asset for asset in found if asset.name == "Metal053B_4K-PNG")
    # The preview's name leaves out "4K-PNG" and still belongs to the set.
    assert "Metal053B.png" in {record.path.name for record in metal.files}
    assert len(found) == 2


def test_lone_surface_map_is_a_material(tmp_path: Path, make):
    # Sandro wants a sphere even for a roughness map alone.
    (asset,) = make(["Scratches/scratches_roughness.png", "Scratches/scratches_roughness.png.rat"])
    assert (asset.kind, asset.name) == (Kind.MATERIAL, "scratches")
    assert asset.path == tmp_path / "Scratches/scratches_roughness.png"
    assert len(asset.files) == 2


def test_lone_map_named_only_by_its_map_takes_folder(make):
    (asset,) = make(["Fingerprints/textures/roughness.jpg"])
    assert (asset.kind, asset.name) == (Kind.MATERIAL, "Fingerprints")


def test_lone_color_or_mask_stays_a_texture(make):
    found = make(["decals/logo_color.png", "decals/logo_mask.png", "decals/logo.png"])
    # The colour and the mask share a key, so they are one set of two maps.
    assert kinds(found) == {"decals": Kind.MATERIAL}


def test_lone_color_mask_or_opacity_is_a_texture(make):
    found = make(["a/sky_color.png", "b/stencil_mask.png", "c/glass_opacity.png"])
    assert set(kinds(found).values()) == {Kind.TEXTURE}


def test_lone_map_beside_photos_takes_only_itself(make):
    found = make(["photos/wall_normal.png", "photos/wall_photo.png", "photos/IMG_1.jpg"])
    assert kinds(found) == {
        "wall": Kind.MATERIAL,
        "wall_photo": Kind.TEXTURE,
        "IMG_1": Kind.TEXTURE,
    }


def test_same_map_twice_is_no_material(make):
    # Two resolutions of one normal map: no second map, and not alone.
    found = make(["rock/rock_normal_1k.png", "rock/rock_normal_4k.png"])
    assert set(kinds(found).values()) == {Kind.TEXTURE}


def test_frames_of_one_map_stay_a_sequence(make):
    (asset,) = make([f"water/water_normal_{n:04}.png" for n in range(1, 6)])
    assert asset.kind == Kind.SEQUENCE


def test_maps_in_textures_folder_take_parent_name(tmp_path: Path, make):
    found = make(
        [
            "Chair/chair.usd",
            "Chair/textures/chair_basecolor.png",
            "Chair/textures/chair_roughness.png",
            "Crate/4K/crate_albedo.jpg",
            "Crate/4K/crate_normal.jpg",
        ],
    )
    assert kinds(found) == {"chair": Kind.USD, "Chair": Kind.MATERIAL, "Crate": Kind.MATERIAL}
    # The path stays the folder that holds the maps.
    assert next(a for a in found if a.name == "Chair").path == tmp_path / "Chair/textures"


def test_model_beside_its_maps_stays_a_model(make):
    # A Megascans 3D download: the model and its maps in one folder.
    found = make(
        [
            "rock_ufkmbdo/ufkmbdo_LOD0.fbx",
            "rock_ufkmbdo/ufkmbdo.abc",
            "rock_ufkmbdo/ufkmbdo_4K_Albedo.jpg",
            "rock_ufkmbdo/ufkmbdo_4K_Normal_LOD0.jpg",
            "rock_ufkmbdo/ufkmbdo.json",
        ],
    )
    assert kinds(found) == {
        "rock_ufkmbdo": Kind.MATERIAL,
        "ufkmbdo_LOD0": Kind.FBX,
        "ufkmbdo": Kind.ALEMBIC,
    }


def test_short_suffixes_make_a_set(make):
    # Unreal's naming: T_<name>_<map letter>.
    (asset,) = make([f"Tiles/T_Tiles_{map}.png" for map in ("D", "N", "R", "ORM")])
    assert (asset.kind, asset.name) == (Kind.MATERIAL, "Tiles")
    assert asset.cover.name == "T_Tiles_D.png"


def test_short_suffix_alone_is_no_map(make):
    # Stereo pairs and a single R: one letter alone says nothing.
    found = make(["stereo/shot_L.png", "stereo/shot_R.png", "misc/photo_N.png", "misc/D.png"])
    assert set(kinds(found).values()) == {Kind.TEXTURE}


def test_camel_case_names_are_read(make):
    (asset,) = make(["wood/WoodColor.png", "wood/WoodRoughness.png", "wood/WoodNormalMap.png"])
    assert asset.kind == Kind.MATERIAL
    assert asset.cover.name == "WoodColor.png"


def test_map_word_first_shares_the_words_after(make):
    found = make(
        ["mix/albedo_oak.png", "mix/normal_oak.png", "mix/albedo_pine.png", "mix/normal_pine.png"],
    )
    assert len(found) == 2
    assert {asset.kind for asset in found} == {Kind.MATERIAL}


def test_unknown_words_stay_textures(make):
    # German names are not read: shortcut, add words when Sandro has such files.
    found = make(["Holz/eiche_farbe.png", "Holz/eiche_rauheit.png"])
    assert set(kinds(found).values()) == {Kind.TEXTURE}


def test_material_named_with_a_map_word_is_one_set(make):
    # "Rough" is part of the name; the last map word names the map.
    names = [f"concrete/Rough_Concrete_{map}_2K.jpg" for map in ("Color", "Normal", "Displacement")]
    (asset,) = make(names)
    assert asset.kind == Kind.MATERIAL
    assert asset.cover.name == "Rough_Concrete_Color_2K.jpg"


def test_extra_words_before_a_map_join_the_set(make):
    # CGBookcase's naming puts words between the name and the map.
    names = [
        f"bricks/{name}.png"
        for name in ("Brick_01_2K_Base_Color", "Brick_01_2K_Mixed_AO", "Brick_01_2K_Normal")
    ]
    found = make([*names, "bricks/Brick_02_2K_Normal.png", "bricks/Brick_02_2K_Height.png"])
    assert kinds(found) == {"Brick_01_2K": Kind.MATERIAL, "Brick_02_2K": Kind.MATERIAL}
    assert len(next(a for a in found if a.name == "Brick_01_2K").files) == 3


def test_ambient_occlusion_written_apart_is_a_map(make):
    names = [f"stone/Stone_{map}.jpg" for map in ("Ambient_Occlusion", "Base_Color")]
    (asset,) = make(names)
    assert asset.kind == Kind.MATERIAL


def test_every_file_lands_once_in_a_mixed_folder(tmp_path: Path, make):
    names = [
        "mix/brick_diff.jpg",
        "mix/brick_nor.jpg",
        "mix/brick_nor.jpg.rat",
        "mix/brick.mtlx",
        "mix/dirt_roughness.png",
        "mix/logo_color.png",
        "mix/T_Pipe_D.png",
        "mix/T_Pipe_N.png",
        "mix/frame_0001.png",
        "mix/frame_0002.png",
        "mix/frame_0003.png",
        "mix/crate.fbx",
    ]
    found = make(names)
    paths = [record.path for asset in found for record in asset.files]
    assert sorted(paths) == sorted(tmp_path / name for name in names)
    assert len({asset.path for asset in found}) == len(found)
    assert kinds(found) == {
        "brick": Kind.MATERIAL,
        "dirt": Kind.MATERIAL,
        "T_Pipe": Kind.MATERIAL,
        "logo_color": Kind.TEXTURE,
        "frame": Kind.SEQUENCE,
        "crate": Kind.FBX,
    }
