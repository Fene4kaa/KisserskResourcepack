"""Update managed resources without recompressing unrelated assets.

Run with Python 3: python -B scripts/update_pack.py
The local assets/ tree supplies badges, MeowTights, MeowDoggie composites
and MeowChristmas. The Farmer Evolution namespace is taken from that plugin's
resource pack, ../FarmerEvolution/resourcepack in the MeowSystemPlugin monorepo
(or --farmer-evolution DIR); it is not duplicated here. Repeated runs with
identical sources produce identical ZIP bytes. This handles the repository's
single-disk, non-ZIP64 archive; managed assets remain an appended suffix.
"""
import argparse
import hashlib
import io
from itertools import chain
from pathlib import Path
import struct
import zipfile


ROOT = Path(__file__).resolve().parents[1]
MANAGED_PATHS = (
    "assets/kissersk/font/badges.json",
    "assets/kissersk/textures/font/badges/miner.png",
    "assets/kissersk/textures/font/badges/farmer.png",
    "assets/kissersk/textures/font/badges/blacksmith.png",
    "assets/kissersk/textures/font/badges/mage.png",
)
MANAGED_PATHS += ("assets/minecraft/atlases/armor_trims.json",) + tuple(
    path.relative_to(ROOT).as_posix()
    for path in sorted((ROOT / "assets/meowtights").rglob("*"))
    if path.is_file()
)

# These composite item definitions reference the original collar and vanilla bone.
MANAGED_PATHS += tuple(
    path.relative_to(ROOT).as_posix()
    for path in sorted((ROOT / "assets/meowdoggie").rglob("*"))
    if path.is_file()
)
RETIRED_BONE_ASSETS = frozenset((
    "assets/meowdoggie/items/bone.json",
    "assets/meowdoggie/models/item/bone.json",
    "assets/meowdoggie/textures/item/bone.png",
    "assets/meowdoggie/models/item/collar_bone.json",
    *(f"assets/meowdoggie/models/item/collar_{style}_bone.json"
      for style in ("red", "blue", "green", "purple", "black")),
))

FARMER_PREFIX = "assets/farmer_evolution/"
FARMER_DEFAULT = ROOT.parent / "FarmerEvolution" / "resourcepack"

# Append after Farmer Evolution to preserve the offsets of all earlier entries.
CHRISTMAS_PATHS = tuple(
    path.relative_to(ROOT).as_posix()
    for path in sorted((ROOT / "assets/meowchristmas").rglob("*"))
    if path.is_file()
)


def farmer_paths(farmer_source):
    """Pack-relative names of every Farmer Evolution asset, in a stable order."""
    if farmer_source is None:
        return ()
    base = Path(farmer_source)
    return tuple(path.relative_to(base).as_posix()
                 for path in sorted((base / "assets" / "farmer_evolution").rglob("*")) if path.is_file())


def is_managed(name, farmer=False):
    return (name in MANAGED_PATHS or name in RETIRED_BONE_ASSETS
            or name.startswith(("assets/meowtights/", "assets/meowchristmas/"))
            or (farmer and name.startswith(FARMER_PREFIX)))


def directory_records(raw, archive):
    """Read central-directory records verbatim, including all extra metadata."""
    cursor = archive.start_dir
    records = []
    for info in archive.infolist():
        if raw[cursor:cursor + 4] != b"PK\x01\x02":
            raise ValueError("Unsupported ZIP central directory")
        name_size, extra_size, comment_size = struct.unpack_from("<HHH", raw, cursor + 28)
        end = cursor + 46 + name_size + extra_size + comment_size
        records.append((info, raw[cursor:end]))
        cursor = end
    return records, cursor


def update_archive(archive_path, source_root, farmer_source=None):
    """Preserve original local/central records and replace the managed suffix."""
    archive_path = Path(archive_path)
    source_root = Path(source_root)
    farmer_files = farmer_paths(farmer_source)
    farmer = bool(farmer_files)
    raw = archive_path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as original:
        records, end = directory_records(raw, original)
        trailer = bytearray(raw[end:])
        if len(trailer) < 22 or trailer[:4] != b"PK\x05\x06":
            raise ValueError("Only a standard non-ZIP64 archive is supported")
        disk, directory_disk, disk_count, count, size, offset, comment_size = struct.unpack_from(
            "<4H2IH", trailer, 4
        )
        if (disk or directory_disk or disk_count != count or count != len(records)
                or offset != original.start_dir or size != end - original.start_dir
                or len(trailer) != 22 + comment_size):
            raise ValueError("Unsupported multi-disk, ZIP64 or prefixed archive")
        if not farmer and any(info.filename.startswith(FARMER_PREFIX) for info, _ in records):
            raise ValueError("The archive holds Farmer Evolution assets: pass --farmer-evolution DIR")
        managed = [(info, record) for info, record in records if is_managed(info.filename, farmer)]
        kept = [(info, record) for info, record in records if not is_managed(info.filename, farmer)]
        suffix_start = min((info.header_offset for info, _ in managed), default=original.start_dir)
        if any(info.header_offset >= suffix_start for info, _ in kept):
            raise ValueError("Managed entries must follow all original archive entries")
        prefix = raw[:suffix_start]

    generated = io.BytesIO()
    with zipfile.ZipFile(generated, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as badges:
        for name in chain(MANAGED_PATHS, farmer_files, CHRISTMAS_PATHS):
            info = zipfile.ZipInfo(name, (2026, 10, 27, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            source = Path(farmer_source) if name.startswith(FARMER_PREFIX) else source_root
            badges.writestr(info, (source / name).read_bytes(), compresslevel=9)
    badge_raw = generated.getvalue()
    with zipfile.ZipFile(generated) as badges:
        badge_records, _ = directory_records(badge_raw, badges)
        local_badges = badge_raw[:badges.start_dir]
    directory = bytearray(b"".join(record for _, record in kept))
    for info, record in badge_records:
        adjusted = bytearray(record)
        struct.pack_into("<I", adjusted, 42, len(prefix) + info.header_offset)
        directory.extend(adjusted)
    total = len(kept) + len(badge_records)
    directory_offset = len(prefix) + len(local_badges)
    if total >= 65535 or directory_offset >= 0xFFFFFFFF:
        raise ValueError("ZIP64 is not supported")
    struct.pack_into("<HHII", trailer, 8, total, total, len(directory), directory_offset)
    updated = prefix + local_badges + directory + trailer
    if updated != raw:
        temporary = archive_path.with_name(archive_path.name + ".tmp")
        temporary.write_bytes(updated)
        temporary.replace(archive_path)
    return hashlib.sha1(updated).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, default=ROOT / "KisserskPack.zip")
    parser.add_argument("--farmer-evolution", type=Path, default=FARMER_DEFAULT if FARMER_DEFAULT.is_dir() else None,
                        help="resource pack directory of Farmer Evolution (default: ../FarmerEvolution/resourcepack)")
    args = parser.parse_args()
    print(f"{update_archive(args.archive, ROOT, args.farmer_evolution)}  {args.archive.name}")


if __name__ == "__main__":
    main()
