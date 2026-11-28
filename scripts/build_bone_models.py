"""Generate the MeowDoggie bone-in-the-mouth item models under assets/meowdoggie/.

Run with Python 3: python -B scripts/build_bone_models.py  (then scripts/update_pack.py)

The bone is a cosmetic head-slot model, the same mechanism as the collar: the plugin sends a
paper item with model meowdoggie:bone, or meowdoggie:collar_<style>_bone when a collar is worn too.
The combined models copy the collar elements of KisserskPack.zip, so the collar is never hidden.

The bone is designed in player pixels (head cube x -4..4, y 0..8, z -4..4, front is -z) and then
converted into model coordinates with the same transform tests/test_collar_geometry.py uses.
"""
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "KisserskPack.zip"
OUT = ROOT / "assets" / "meowdoggie"
STYLES = ("red", "blue", "green", "purple", "black")
SCALE = 0.625

# (name, low, high) in player pixels. The shaft lies on the mouth (y 1..2, just in front of the face at
# z = -4); each end carries two round knuckles that stick out sideways past the cheeks.
BONE = [
    ("bone shaft", (-4.3, 1.0, -5.0), (4.3, 2.0, -4.05)),
    ("bone knuckle left low", (-5.6, 0.3, -5.3), (-4.2, 1.5, -3.9)),
    ("bone knuckle left high", (-5.6, 1.5, -5.3), (-4.2, 2.7, -3.9)),
    ("bone knuckle right low", (4.2, 0.3, -5.3), (5.6, 1.5, -3.9)),
    ("bone knuckle right high", (4.2, 1.5, -5.3), (5.6, 2.7, -3.9)),
]
BONE_DISPLAY = {
    "gui": {"rotation": [25, 205, 0], "translation": [0, 0, 0], "scale": [0.6, 0.6, 0.6]},
    "head": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
    "ground": {"translation": [0, 2, 0], "scale": [0.5, 0.5, 0.5]},
    "thirdperson_righthand": {"rotation": [70, 0, 0], "translation": [0, 2, 0], "scale": [0.6, 0.6, 0.6]},
    "firstperson_righthand": {"rotation": [0, -30, 0], "translation": [1, 1, 0], "scale": [0.6, 0.6, 0.6]},
}


def to_model(point, display):
    """Inverse of the CustomHeadLayer transform for a head display with rotation y 180."""
    scale, translation = display["scale"], display["translation"]
    return [round(8 + point[0] / (SCALE * scale[0]), 4),
            round(8 + ((point[1] - 4) / SCALE - translation[1]) / scale[1], 4),
            round(8 + point[2] / (SCALE * scale[2]), 4)]


def elements(display):
    result = []
    for name, low, high in BONE:
        faces = {side: {"uv": [0, 0, 16, 16], "texture": "#bone"}
                 for side in ("north", "south", "east", "west", "up", "down")}
        result.append({"name": name, "from": to_model(low, display), "to": to_model(high, display), "faces": faces})
    return result


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def texture():
    """Bone-coloured 16x16: light top, shaded underside, so a stretched face still reads as round."""
    from PIL import Image
    image = Image.new("RGBA", (16, 16))
    for y in range(16):
        shade = 1 - 0.18 * y / 15
        colour = tuple(round(channel * shade) for channel in (247, 241, 222))
        for x in range(16):
            image.putpixel((x, y), colour + (255,))
    (OUT / "textures" / "item").mkdir(parents=True, exist_ok=True)
    image.save(OUT / "textures" / "item" / "bone.png", optimize=True)


def main():
    with zipfile.ZipFile(PACK) as pack:
        collar = json.loads(pack.read("assets/meowdoggie/models/item/collar.json"))
        children = {style: json.loads(pack.read(f"assets/meowdoggie/models/item/collar_{style}.json"))
                    for style in STYLES}
    texture()
    write(OUT / "models/item/bone.json", {
        "credit": "MeowDoggie / Fenika", "ambientocclusion": False,
        "textures": {"bone": "meowdoggie:item/bone", "particle": "meowdoggie:item/bone"},
        "elements": elements(BONE_DISPLAY["head"]), "display": BONE_DISPLAY})
    write(OUT / "items/bone.json", {"model": {"type": "minecraft:model", "model": "meowdoggie:item/bone"}})

    combined = dict(collar)
    combined["textures"] = dict(collar["textures"], bone="meowdoggie:item/bone")
    combined["elements"] = list(collar["elements"]) + elements(collar["display"]["head"])
    write(OUT / "models/item/collar_bone.json", combined)
    for style, child in children.items():
        write(OUT / f"models/item/collar_{style}_bone.json",
              dict(child, parent="meowdoggie:item/collar_bone"))
        write(OUT / f"items/collar_{style}_bone.json",
              {"model": {"type": "minecraft:model", "model": f"meowdoggie:item/collar_{style}_bone"}})


if __name__ == "__main__":
    main()
