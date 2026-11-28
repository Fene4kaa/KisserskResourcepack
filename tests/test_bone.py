"""The MeowDoggie bone sits in front of the mouth, clear of the head, and never replaces the collar."""
import json
from pathlib import Path
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_collar_geometry import PACK, intersects, player_vertices  # noqa: E402

STYLES = ("red", "blue", "green", "purple", "black")


def read(pack, name):
    return json.loads(pack.read(name))


class BoneModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with zipfile.ZipFile(PACK) as pack:
            cls.names = set(pack.namelist())
            cls.bone = read(pack, "assets/meowdoggie/models/item/bone.json")
            cls.collar = read(pack, "assets/meowdoggie/models/item/collar.json")
            cls.combined = read(pack, "assets/meowdoggie/models/item/collar_bone.json")
            cls.children = {style: read(pack, f"assets/meowdoggie/models/item/collar_{style}_bone.json")
                            for style in STYLES}
            cls.items = {style: read(pack, f"assets/meowdoggie/items/collar_{style}_bone.json") for style in STYLES}
            cls.bone_item = read(pack, "assets/meowdoggie/items/bone.json")

    def bone_parts(self, model):
        return [(e["name"], player_vertices(e, model["display"]["head"]))
                for e in model["elements"] if e.get("name", "").startswith("bone ")]

    def test_every_item_points_at_an_existing_model_and_texture(self):
        self.assertEqual("meowdoggie:item/bone", self.bone_item["model"]["model"])
        for style in STYLES:
            self.assertEqual(f"meowdoggie:item/collar_{style}_bone", self.items[style]["model"]["model"])
            self.assertEqual("meowdoggie:item/collar_bone", self.children[style]["parent"])
            self.assertIn("assets/meowdoggie/textures/item/collar_%s.png" % style, self.names)
        self.assertIn("assets/meowdoggie/textures/item/bone.png", self.names)
        self.assertEqual("meowdoggie:item/bone", self.bone["textures"]["bone"])

    def test_bone_never_penetrates_the_head(self):
        for model in (self.bone, self.combined):
            collisions = [name for name, vertices in self.bone_parts(model)
                          if intersects(vertices, (-4, 0, -4), (4, 8, 4))]
            self.assertEqual([], collisions)

    def test_bone_lies_across_the_mouth_in_front_of_the_face(self):
        for model in (self.bone, self.combined):
            parts = dict(self.bone_parts(model))
            shaft = parts["bone shaft"]
            for axis, low, high in ((0, -4.5, 4.5), (1, 0.8, 2.2), (2, -5.2, -4.0)):
                values = [p[axis] for p in shaft]
                self.assertGreaterEqual(min(values), low - 1e-3, axis)
                self.assertLessEqual(max(values), high + 1e-3, axis)
            for name, vertices in parts.items():
                self.assertLess(min(p[2] for p in vertices), -3.8, name)  # in front of, or beside, the face
                self.assertGreaterEqual(min(p[1] for p in vertices), 0.0, name)  # not below the chin
                self.assertLessEqual(max(p[1] for p in vertices), 3.0, name)  # below the nose and eyes
            knuckles = [v for name, v in parts.items() if "knuckle" in name]
            self.assertEqual(4, len(knuckles))
            self.assertLess(min(p[0] for v in knuckles for p in v), -5.2)
            self.assertGreater(max(p[0] for v in knuckles for p in v), 5.2)

    def test_combined_model_keeps_the_whole_collar(self):
        self.assertEqual(self.collar["display"], self.combined["display"])
        self.assertEqual(self.collar["elements"], self.combined["elements"][:len(self.collar["elements"])])
        self.assertEqual(len(self.collar["elements"]) + 5, len(self.combined["elements"]))
        for key, value in self.collar["textures"].items():
            self.assertEqual(value, self.combined["textures"][key])
        for style in STYLES:
            with zipfile.ZipFile(PACK) as pack:
                collar_child = read(pack, f"assets/meowdoggie/models/item/collar_{style}.json")
            self.assertEqual(collar_child["textures"], self.children[style]["textures"])

    def test_coordinates_stay_inside_the_vanilla_model_limit(self):
        for model in (self.bone, self.combined):
            for element in model["elements"]:
                for point in (element["from"], element["to"]):
                    self.assertTrue(all(-16 <= value <= 32 for value in point), element["name"])


if __name__ == "__main__":
    unittest.main()
