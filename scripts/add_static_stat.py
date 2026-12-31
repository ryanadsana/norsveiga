import sys

from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import TTFont

WEIGHTS = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold",
           700: "Bold", 800: "ExtraBold", 900: "Black"}
OTF_CLASS = {100: 250, 200: 275}
ELIDABLE = 0x2


def finish(path):
    font = TTFont(path)
    if "fvar" in font:
        return False
    os2 = font["OS/2"]
    weight = {v: k for k, v in OTF_CLASS.items()}.get(os2.usWeightClass, os2.usWeightClass)
    italic = bool(os2.fsSelection & 0x1)
    if weight not in WEIGHTS:
        raise ValueError(f"{path}: weight class {os2.usWeightClass} has no registered name")
    wght = {"value": weight, "name": WEIGHTS[weight]}
    if weight == 400:
        wght.update(flags=ELIDABLE, linkedValue=700)
    ital = {"value": 1, "name": "Italic"} if italic else {"value": 0, "name": "Roman", "flags": ELIDABLE,
                                                         "linkedValue": 1}
    axes = [
        {"tag": "wght", "name": "Weight", "ordering": 0, "values": [wght]},
        {"tag": "ital", "name": "Italic", "ordering": 1, "values": [ital]},
    ]
    buildStatTable(font, axes, elidedFallbackName="Regular")
    if "CFF " in font:
        os2.usWeightClass = OTF_CLASS.get(weight, weight)
        name = font["name"]
        cff = font["CFF "].cff
        top = cff[cff.fontNames[0]]
        ps = name.getDebugName(6)
        if ps:
            cff.fontNames = [ps]
        for key, ids in (("FullName", (4,)), ("FamilyName", (16, 1))):
            value = next((name.getDebugName(i) for i in ids if name.getDebugName(i)), None)
            if value and hasattr(top, key):
                setattr(top, key, value)
    font.save(path)
    return True


def main(paths):
    done = [p for p in paths if finish(p)]
    print(f"{len(done)} static fonts finished")


if __name__ == "__main__":
    main(sys.argv[1:])
