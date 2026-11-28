"""MeowDoggie composites the existing collar and the real Minecraft bone model."""
import json
import unittest
import zipfile

from test_collar_geometry import PACK

STYLES = ("red", "blue", "green", "purple", "black")


def read(pack, name):
    return json.loads(pack.read(name))


class BoneModelTest(unittest.TestCase):
    def test_every_color_combines_the_original_collar_with_the_vanilla_bone(self):
        with zipfile.ZipFile(PACK) as pack:
            for style in STYLES:
                with self.subTest(style=style):
                    collar = read(pack, f"assets/meowdoggie/items/collar_{style}.json")["model"]
                    combined = read(pack, f"assets/meowdoggie/items/collar_{style}_bone.json")["model"]
                    self.assertEqual("minecraft:composite", combined["type"])
                    self.assertEqual([collar, {"type": "minecraft:model", "model": "minecraft:item/bone"}],
                                     combined["models"])

    def test_no_custom_bone_assets_are_shipped(self):
        with zipfile.ZipFile(PACK) as pack:
            names = set(pack.namelist())
        self.assertNotIn("assets/meowdoggie/items/bone.json", names)
        self.assertNotIn("assets/meowdoggie/models/item/bone.json", names)
        self.assertNotIn("assets/meowdoggie/textures/item/bone.png", names)
        self.assertFalse(any(n.startswith("assets/meowdoggie/models/item/") and n.endswith("_bone.json")
                             for n in names))


if __name__ == "__main__":
    unittest.main()
