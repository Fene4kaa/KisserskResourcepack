"""Client-facing stocking resources must remain usable in the combined pack."""
import json
import os
from pathlib import Path
import struct
import unittest
import zipfile
import zlib


ROOT = Path(__file__).resolve().parents[1]
STYLES = (
    "white", "black", "pink", "red", "blue", "purple", "green", "yellow", "orange", "cyan",
    "magenta", "lime", "gray", "light_gray", "brown", "light_blue", "navy", "beige", "peach",
    "lavender", "mint", "burgundy", "gold", "silver", "black_white_stripes", "pink_white_stripes",
    "blue_white_stripes", "red_white_stripes", "purple_black_stripes", "mint_pink_stripes",
    "green_white_stripes", "yellow_white_stripes", "orange_white_stripes", "cyan_white_stripes",
    "lavender_white_stripes", "navy_white_stripes", "red_black_stripes", "blue_black_stripes",
    "pink_black_stripes", "yellow_black_stripes", "cyan_purple_stripes", "orange_purple_stripes",
    "sunset_gradient", "ocean_gradient", "galaxy_gradient", "berry_gradient",
    "rainbow", "pastel_rainbow",
)
PATTERNS = (
    "sentry", "dune", "coast", "wild", "ward", "eye", "vex", "tide", "snout", "rib", "spire",
    "wayfinder", "shaper", "silence", "raiser", "host", "flow", "bolt",
)
ARMOR_MATERIALS = ("leather", "chainmail", "iron", "golden", "diamond", "netherite", "copper", "turtle")


def rgba_pixels(png):
    """Pixels of an 8-bit non-interlaced RGBA PNG (no third-party library needed)."""
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    position, data = 8, b""
    while position < len(png):
        size, kind = struct.unpack(">I4s", png[position:position + 8])
        chunk = png[position + 8:position + 8 + size]
        if kind == b"IHDR":
            width, height, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
            assert (depth, color, interlace) == (8, 6, 0), "RGBA 8-bit expected"
        elif kind == b"IDAT":
            data += chunk
        position += 12 + size
    raw, stride, rows, previous = zlib.decompress(data), width * 4, [], bytearray(width * 4)
    for y in range(height):
        kind, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            left = line[i - 4] if i >= 4 else 0
            up, corner = previous[i], previous[i - 4] if i >= 4 else 0
            if kind == 1:
                line[i] = (line[i] + left) & 255
            elif kind == 2:
                line[i] = (line[i] + up) & 255
            elif kind == 3:
                line[i] = (line[i] + (left + up) // 2) & 255
            elif kind == 4:
                guess = left + up - corner
                best = min((abs(guess - left), left), (abs(guess - up), up), (abs(guess - corner), corner))[1]
                line[i] = (line[i] + best) & 255
        rows.append(line)
        previous = line
    return width, height, [tuple(row[x * 4:x * 4 + 4]) for row in rows for x in range(width)]


def resource_path(identifier, directory, extension):
    namespace, path = identifier.split(":", 1)
    return f"assets/{namespace}/{directory}/{path}{extension}"


class StockingPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = zipfile.ZipFile(os.environ.get("KISSERSK_PACK", ROOT / "KisserskPack.zip"))

    @classmethod
    def tearDownClass(cls):
        cls.archive.close()

    def json(self, name):
        return json.loads(self.archive.read(name))

    def test_all_stocking_styles_have_equipment_and_inventory_textures(self):
        for style in STYLES:
            with self.subTest(style=style):
                equipment = self.json(f"assets/meowtights/equipment/stockings/{style}.json")["layers"]
                self.assertIn("humanoid_leggings", equipment)
                self.assertNotIn("humanoid", equipment, "Boot armor must not render stockings")
                for layer in equipment["humanoid_leggings"]:
                    self.assertIn(resource_path(layer["texture"], "textures/entity/equipment/humanoid_leggings", ".png"),
                                  self.archive.namelist())
                item = self.json(f"assets/meowtights/items/stockings/{style}.json")["model"]
                self.assertEqual("minecraft:model", item["type"])
                model = self.json(resource_path(item["model"], "models", ".json"))
                self.assertEqual("minecraft:item/generated", model["parent"])
                self.assertIn(resource_path(model["textures"]["layer0"], "textures", ".png"), self.archive.namelist())

    def test_standard_trim_patterns_resolve_without_replacing_normal_trims(self):
        atlas = self.json("assets/minecraft/atlases/armor_trims.json")
        sprites = {source["sprite"]: source for source in atlas["sources"]}
        for pattern in PATTERNS:
            sprite = f"minecraft:trims/entity/humanoid_leggings/{pattern}_meowtights_hidden"
            self.assertIn(sprite, sprites)
            self.assertIn(resource_path(sprites[sprite]["resource"], "textures", ".png"), self.archive.namelist())
        self.assertTrue(all(sprite.endswith("_meowtights_hidden") for sprite in sprites),
                        "The combined pack must not hide ordinary armor trims")

    def test_ghost_silhouette_palettes_are_distinct_and_leave_armor_faces_transparent(self):
        palettes = {}
        for material in ARMOR_MATERIALS:
            with self.subTest(material=material):
                asset = self.json(f"assets/meowtights/equipment/invisible_armor/{material}.json")["layers"]
                self.assertEqual({"humanoid", "humanoid_leggings", "horse_body"}, set(asset))
                colors = set()
                for layer_type in ("humanoid", "humanoid_leggings"):
                    path = resource_path(asset[layer_type][0]["texture"], f"textures/entity/equipment/{layer_type}", ".png")
                    width, height, pixels = rgba_pixels(self.archive.read(path))
                    self.assertEqual((64, 32), (width, height))
                    opaque = [p for p in pixels if p[3]]
                    self.assertGreaterEqual(len(opaque), 60)
                    self.assertLess(len(opaque), 300)
                    self.assertTrue(all(p[3] == 255 for p in opaque))
                    colors.update(p[:3] for p in opaque)
                palettes[material] = frozenset(colors)
        self.assertEqual(len(ARMOR_MATERIALS), len(set(palettes.values())))
        self.assertTrue(all(r > g > b for r, g, b in palettes["copper"]))
        self.assertTrue(all(max(c) < 165 for c in palettes["netherite"]))

    def test_invisible_armor_trims_stay_hidden_on_both_layers(self):
        atlas = self.json("assets/minecraft/atlases/armor_trims.json")
        sprites = {source["sprite"] for source in atlas["sources"]}
        for layer in ("humanoid", "humanoid_leggings"):
            for pattern in PATTERNS:
                self.assertIn(f"minecraft:trims/entity/{layer}/{pattern}_meowtights_hidden", sprites)

    def test_stocking_assets_do_not_depend_on_the_invisible_armor(self):
        for style in STYLES:
            self.assertEqual({"humanoid_leggings"}, set(self.json(f"assets/meowtights/equipment/stockings/{style}.json")["layers"]))

if __name__ == "__main__":
    unittest.main()
