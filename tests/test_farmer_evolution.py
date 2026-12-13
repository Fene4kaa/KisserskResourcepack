"""Farmer Evolution resources inside the combined pack: namespace, bytes, references, untouched neighbours."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("update_pack", ROOT / "scripts" / "update_pack.py")
UPDATER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(UPDATER)
SOURCE = UPDATER.FARMER_DEFAULT


requires_source = unittest.skipUnless(SOURCE.is_dir(), "Farmer Evolution sources are not next to this repository")


class FarmerEvolutionPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = zipfile.ZipFile(ROOT / "KisserskPack.zip")
        cls.names = set(cls.archive.namelist())
        cls.farmer = {n for n in cls.names if n.startswith(UPDATER.FARMER_PREFIX)}

    @classmethod
    def tearDownClass(cls):
        cls.archive.close()

    @requires_source
    def test_every_farmer_source_file_is_in_the_pack_with_identical_bytes(self):
        expected = UPDATER.farmer_paths(SOURCE)
        self.assertGreater(len(expected), 5000)
        self.assertEqual(set(expected), self.farmer)
        for name in expected:
            if hashlib.sha1(self.archive.read(name)).digest() != hashlib.sha1((SOURCE / name).read_bytes()).digest():
                self.fail(f"{name} differs from the Farmer Evolution source")

    def test_farmer_evolution_adds_only_its_own_namespace(self):
        outside = [n for n in self.names if n.startswith("assets/") and not n.split("/")[1] in
                   {"minecraft", "meowguild", "meowdoggie", "kissersk", "judgmentnight", "meowtights",
                    "farmer_evolution", "meowchristmas"}]
        self.assertEqual([], outside)
        for name in self.farmer:
            self.assertTrue(name.startswith("assets/farmer_evolution/"))

    def test_item_definitions_resolve_to_models_and_textures(self):
        items = [n for n in self.farmer if n.startswith("assets/farmer_evolution/items/")]
        self.assertGreater(len(items), 2000)
        for name in items:
            model = json.loads(self.archive.read(name))["model"]["model"]
            namespace, path = model.split(":", 1)
            self.assertEqual("farmer_evolution", namespace, name)
            model_name = f"assets/farmer_evolution/models/{path}.json"
            self.assertIn(model_name, self.names, name)
            for texture in json.loads(self.archive.read(model_name)).get("textures", {}).values():
                if texture.startswith("farmer_evolution:"):
                    self.assertIn(f"assets/farmer_evolution/textures/{texture.split(':', 1)[1]}.png", self.names, model_name)

    def test_station_and_achievement_tab_backgrounds_are_present(self):
        self.assertIn("assets/farmer_evolution/items/breeding_station.json", self.names)
        self.assertTrue(any(n.startswith("assets/farmer_evolution/textures/gui/advancements/backgrounds/") for n in self.names))

    def test_neighbouring_namespaces_and_mcmeta_are_untouched(self):
        mcmeta = json.loads(self.archive.read("pack.mcmeta"))["pack"]
        self.assertEqual([88, 0], mcmeta["min_format"])
        self.assertEqual([88, 0], mcmeta["max_format"])
        for required in ("assets/meowtights/equipment/invisible_armor.json", "assets/minecraft/atlases/armor_trims.json",
                         "assets/kissersk/font/badges.json", "assets/minecraft/font/default.json"):
            self.assertIn(required, self.names)
        self.assertTrue(any(n.startswith("assets/meowguild/") for n in self.names))
        self.assertTrue(any(n.startswith("assets/meowdoggie/") for n in self.names))
        self.assertTrue(any(n.startswith("assets/judgmentnight/") for n in self.names))

    @requires_source
    def test_rebuilding_is_reproducible(self):
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / "KisserskPack.zip"
            copy.write_bytes((ROOT / "KisserskPack.zip").read_bytes())
            first = UPDATER.update_archive(copy, ROOT, SOURCE)
            self.assertEqual(hashlib.sha1((ROOT / "KisserskPack.zip").read_bytes()).hexdigest(), first)
            self.assertEqual((ROOT / "KisserskPack.zip").read_bytes(), copy.read_bytes())

    def test_an_archive_with_farmer_assets_is_not_updated_blindly(self):
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / "KisserskPack.zip"
            copy.write_bytes((ROOT / "KisserskPack.zip").read_bytes())
            for source in (None, Path(directory)):
                with self.subTest(source=source), self.assertRaises(ValueError):
                    UPDATER.update_archive(copy, ROOT, source)


if __name__ == "__main__":
    unittest.main()
