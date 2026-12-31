import re
import sys

from fontTools.ttLib import TTFont

NOTE = re.compile(r";\s*ttfautohint \(v[^)]*\)[^;]*")


def main(paths):
    for path in paths:
        font = TTFont(path)
        changed = False
        for record in font["name"].names:
            if record.nameID != 5:
                continue
            text = record.toUnicode()
            clean = NOTE.sub("", text).rstrip()
            if clean != text:
                record.string = clean
                changed = True
        if changed:
            font.save(path)
            print(f"{path}: {clean}")


if __name__ == "__main__":
    main(sys.argv[1:])
